package com.ssafy.scope.matching;
import java.util.*;
import com.ssafy.scope.auth.*;import com.ssafy.scope.profile.*;import com.ssafy.scope.posting.*;import com.ssafy.scope.common.*;import com.ssafy.scope.consultation.*;import com.ssafy.scope.draft.ConsultationInputBuilder;
import com.ssafy.scope.notification.NotificationService;
import org.springframework.beans.factory.annotation.Value;import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.*;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.consultation.ConsultationDtos.*;
@Service @Profile("db")
public class RecommendationService {
    public record Claimed(long id,byte[] body,String hash,JsonNode request) {}
    private record Locked(Member owner,MatchingMapper.Posting posting,RecommendationMapper.Run run,ConsultationMapper.Snapshot snapshot) {}
    private final MatchingAccess access;private final MatchingMapper matching;private final MemberMapper members;private final ProfileMapper profiles;private final PostingService postings;private final RecommendationMapper runs;private final ConsultationMapper common;private final RecommendationInputBuilder inputs;private final RecommendResponseValidator validator;private final AiSnapshotStore store;private final IdempotentCommands commands;private final RecommendationPolicy policy;private final JsonMapper json;private final int dailyLimit;
    private final AiWorkerAvailability availability;
    private final NotificationService notifications;
    public RecommendationService(MatchingAccess access,MatchingMapper matching,MemberMapper members,ProfileMapper profiles,PostingService postings,RecommendationMapper runs,ConsultationMapper common,RecommendationInputBuilder inputs,RecommendResponseValidator validator,AiSnapshotStore store,IdempotentCommands commands,RecommendationPolicy policy,JsonMapper json,NotificationService notifications,@Value("${app.ai.daily-recommendation-limit:20}")int dailyLimit,AiWorkerAvailability availability){this.access=access;this.matching=matching;this.members=members;this.profiles=profiles;this.postings=postings;this.runs=runs;this.common=common;this.inputs=inputs;this.validator=validator;this.store=store;this.commands=commands;this.policy=policy;this.json=json;this.notifications=notifications;this.dailyLimit=dailyLimit;this.availability=availability;if(dailyLimit<1)throw new IllegalArgumentException("Recommendation daily limit required");}
    @Transactional(isolation=Isolation.READ_COMMITTED) public Job start(long postingId,MatchingDtos.RecommendationStart input,String key){
        var owner=access.actor(true);if(!RecommendationPolicy.VERSION.equals(input.consentVersion()))throw new ApiException(409,"POLICY_CHANGED","추천 사용 안내를 다시 확인해 주세요.");
        return commands.run(owner.id(),"RECOMMEND_START",key,List.of(postingId,input),Job.class,()->{
            var p=access.posting(postingId,owner.id(),true);VersionGuard.matches(p.rowVersion(),input.expectedVersion());
            if(runs.active(owner.id(),p.revisionId())>0)throw new ApiException(409,"AI_ALREADY_RUNNING","진행 중인 추천 결과를 먼저 확인해 주세요.");
            availability.requireEnabled(AiWorkerAvailability.Task.RECOMMEND);
            runs.ensureQuota(owner.id());if(runs.quota(owner.id())>=dailyLimit)throw new ApiException(429,"RATE_LIMITED","오늘의 추천 요청 한도에 도달했습니다.");
            var rotation = new RecommendationRotation(runs.rounds(owner.id(), p.revisionId()), json);
            String request = UUID.randomUUID().toString();
            var prepared = inputs.prepare(p, request, rotation);
            String context = json.writeValueAsString(prepared.request().context());
            var profileOrder = RecommendationRanking.profiles(json.readTree(prepared.bytes()))
                    .stream().map(RecommendationRanking.Match::id).toList();
            runs.insertRun(owner.id(),p.revisionId(),prepared.hash(),request,context);long id=runs.lastId();String object=store.write(request,prepared.bytes(),"RECOMMEND");
            var manifest=Map.of("postingId",postingId,"postingVersion",p.rowVersion(),"ownerAuthVersion",owner.authVersion(),"consentVersion",RecommendationPolicy.VERSION,"consentHash",policy.hash(),"candidates",prepared.candidates(),"eligibleCount",prepared.eligibleCount(),"consideredCount",prepared.candidates().size(),"coverageLimited",prepared.coverageLimited(),"profileOrder",profileOrder);
            runs.insertSnapshot(id,request,prepared.hash(),context,json.writeValueAsString(manifest),object);common.appendConsent(owner.id(),purpose(id),RecommendationPolicy.VERSION,true,policy.hash());runs.useQuota(owner.id());
            return new Job(Long.toString(id),"RECOMMEND","PENDING",ConsultationInputBuilder.VERSION);
        });
    }
    @Transactional(isolation=Isolation.READ_COMMITTED) public Result get(long id){var owner=access.actor(false);return result(lock(id,owner));}
    @Transactional(isolation=Isolation.READ_COMMITTED)
    public MatchingDtos.Recommendations recommendations(long postingId) {
        var owner = access.actor(false);
        var posting = access.posting(postingId, owner.id(), false);
        var run = runs.latest(owner.id(), posting.revisionId());
        if (run == null)
            return new MatchingDtos.Recommendations(null, List.of(), inputs.eligibleCount(postingId, owner.id()), 0, false);
        var locked = lock(run.id(), owner);
        var job = result(locked);
        var manifest = locked.snapshot() == null ? json.createObjectNode() : json.readTree(locked.snapshot().evidenceManifest());
        var developers = new ArrayList<MatchingDtos.Developer>();
        boolean unavailable = "FAILED".equals(job.status()) && job.error() != null &&
                Set.of("MODEL_TIMEOUT", "MODEL_NOT_CONFIGURED", "MODEL_UNAVAILABLE", "AI_SERVICE_NOT_CONFIGURED",
                        "AI_EXECUTION_INTERRUPTED").contains(job.error().code());
        if (job.result() != null || (unavailable && guard(locked) == null)) {
            var request = verifiedRequest(locked);
            var candidates = unavailable ? RecommendationRanking.profiles(request) : RecommendationRanking.shortlist(request, job.result());
            var memberIds = candidates.stream().map(c -> MatchingAccess.id(c.id())).toList();
            var activities = new HashMap<Long, MatchingMapper.CandidateActivity>();
            if (!memberIds.isEmpty())
                matching.candidateActivity(postingId, owner.id(), memberIds)
                        .forEach(activity -> activities.put(activity.memberId(), activity));
            for (var match : candidates) {
                var candidate = match.fromAi() ? match.ai() : json.createObjectNode();
                long memberId = MatchingAccess.id(match.id());
                var member = members.findPublic(memberId);
                var profile = profiles.find(memberId);
                var activity = activities.get(memberId);
                var support = activity == null || activity.invitationId() == null ? null
                        : new MatchingDtos.CandidateRequest(activity.invitationId().toString(), activity.invitationStatus());
                var application = activity == null || activity.applicationId() == null ? null
                        : new MatchingDtos.CandidateApplication(activity.applicationId().toString(), activity.applicationStatus());
                var history = profiles.experiences(profile.id());
                var cited = citedExperience(request, candidate);
                developers.add(new MatchingDtos.Developer(Long.toString(memberId), member.nickname(), profile.headline(),
                        profiles.skills(profile.id()).stream().map(ProfileMapper.SkillRow::name).toList(),
                        history.stream().map(ProfileMapper.ExperienceRow::title).toList(),
                        strings(candidate.path("reasons")), strings(candidate.path("matched_item_ids")),
                        strings(candidate.path("unverified_item_ids")), support, application,
                        match.fromAi() ? "AI" : "PROFILE", match.percent(), match.hits(), match.total(),
                        cited, match.fromAi() ? RecommendationRanking.relatedCount(RecommendationRanking.criteria(request), history, cited) : null));
            }
        }
        return new MatchingDtos.Recommendations(job, List.copyOf(developers), manifest.path("eligibleCount").asInt(),
                manifest.path("consideredCount").asInt(), manifest.path("coverageLimited").asBoolean());
    }
    static List<MatchingDtos.ExperienceEvidence> citedExperience(JsonNode request, JsonNode candidate) {
        var cited = new HashSet<String>();
        candidate.path("source_ids").forEach(id -> cited.add(id.asText()));
        var evidence = new ArrayList<MatchingDtos.ExperienceEvidence>();
        for (var profile : request.path("payload").path("candidates")) {
            if (!profile.path("member_id").equals(candidate.path("member_id"))) continue;
            for (var experience : profile.path("experiences")) {
                String source = experience.path("source_id").asText();
                if (cited.contains(source)) evidence.add(new MatchingDtos.ExperienceEvidence(source,
                        experience.path("title").asText(), experience.path("implemented_features")
                            .valueStream().map(v -> v.asText()).toList()));
            }
        }
        return List.copyOf(evidence);
    }
    @Transactional(isolation=Isolation.READ_COMMITTED) public Revoked revoke(long id,String key){var owner=access.actor(false);return commands.run(owner.id(),"RECOMMEND_REVOKE",key,id,Revoked.class,()->{lock(id,owner);common.appendConsent(owner.id(),purpose(id),RecommendationPolicy.VERSION,false,policy.hash());common.terminal(id,"STALE","AI_ACCESS_REVOKED");return new Revoked(Long.toString(id),true,runs.find(id).status());});}
    @Transactional(propagation=Propagation.MANDATORY) public void requireCandidate(long id,long postingId,long recipient){
        var owner=access.actor(true);var l=lock(id,owner);if(l.posting().id()!=postingId)throw ApiException.hidden();String invalid=guard(l);if(invalid!=null||l.run().status().equals("STALE"))throw new ApiException(409,"STALE_REVISION","추천 기준 또는 개발자 참여 상태가 바뀌었습니다.");
        if(!l.run().status().equals("SUCCEEDED"))throw new ApiException(409,"AI_NOT_READY","사용할 수 있는 추천 결과가 없습니다.");
        var result=checked(l);if(result.path("candidates").valueStream().limit(RecommendationRanking.SIZE).noneMatch(c->c.path("member_id").asText().equals(Long.toString(recipient))))throw MatchingAccess.invalid("이 추천 결과에 실제 포함된 개발자를 선택해 주세요.");
    }
    @Transactional(isolation=Isolation.READ_COMMITTED) public Claimed claim(long id){var l=workerLock(id);if(l==null||!l.run().status().equals("PENDING"))return null;String invalid=guard(l);if(invalid!=null){common.terminal(id,"STALE",invalid);return null;}try{byte[] bytes=store.read(l.snapshot().requestObjectKey(),l.snapshot().requestHash());var request=json.readTree(bytes);verify(l,request);if(runs.claim(id)!=1)return null;return new Claimed(id,bytes,l.run().inputHash(),request);}catch(RuntimeException ex){common.terminal(id,"FAILED","AI_REQUEST_UNAVAILABLE");return null;}}
    @Transactional(isolation=Isolation.READ_COMMITTED) public void finish(long id,RecommendResponseValidator.Validated response,String error,String modelName){
        var l=workerLock(id);if(l==null||!l.run().status().equals("RUNNING"))return;String invalid=guard(l);if(invalid!=null){common.terminal(id,"STALE",invalid);return;}if(error!=null){common.terminal(id,"FAILED",error);return;}
        RecommendResponseValidator.Validated validated;
        try{var request=json.readTree(store.read(l.snapshot().requestObjectKey(),l.snapshot().requestHash()));verify(l,request);validated=validator.validate(json.writeValueAsBytes(response.envelope()),request);}catch(RuntimeException ex){common.terminal(id,"FAILED","AI_OUTPUT_INVALID");return;}
        if(validated.failureCode()!=null){common.terminal(id,"FAILED",validated.failureCode());return;}
        if (common.succeed(id, json.writeValueAsString(validated.envelope()),modelName) != 1) return;
        int rank = 1;
        for (var candidate : validated.envelope().path("result").path("candidates")) {
            long memberId = MatchingAccess.id(candidate.path("member_id").asText());
            if (rank > RecommendationRanking.SIZE) break;
            runs.insertCandidate(id, memberId, rank++, json.writeValueAsString(candidate));
            notifications.developerRecommended(memberId, l.posting().id());
        }
    }
    @Transactional(isolation=Isolation.READ_COMMITTED) public void failStorage(long id){var l=workerLock(id);if(l!=null&&l.run().status().equals("RUNNING"))common.terminal(id,"FAILED","AI_STORAGE_FAILED");}
    @Transactional(isolation=Isolation.READ_COMMITTED) public void recover(){runs.recover();}
    private Locked lock(long id,Member owner){var r=runs.find(id);if(r==null||r.requestedBy()!=owner.id())throw ApiException.hidden();Long posting=matching.postingForRevision(r.postingRevisionId());if(posting==null)throw ApiException.hidden();var p=access.posting(posting,owner.id(),false);r=runs.lock(id);return new Locked(owner,p,r,common.snapshot(id));}
    private Locked workerLock(long id){var r=runs.find(id);if(r==null)return null;var owner=members.lock(r.requestedBy());Long posting=matching.postingForRevision(r.postingRevisionId());if(owner==null||posting==null)return null;var p=matching.lockPosting(posting);r=runs.lock(id);return p==null||r==null?null:new Locked(owner,p,r,common.snapshot(id));}
    private String guard(Locked l){
        if(l.snapshot()==null||!l.snapshot().task().equals("RECOMMEND"))return "AI_REQUEST_UNAVAILABLE";
        var manifest=json.readTree(l.snapshot().evidenceManifest());var owner=l.owner();var p=l.posting();var consent=common.latestConsent(owner.id(),purpose(l.run().id()));
        if(!owner.status().equals("ACTIVE")||!owner.accountType().equals("USER")||owner.authVersion()!=manifest.path("ownerAuthVersion").asLong(-1)||consent==null||!consent.granted()||!consent.policyVersion().equals(RecommendationPolicy.VERSION)||!consent.contentHash().equals(policy.hash())||!manifest.path("consentHash").asText().equals(policy.hash()))return "AI_ACCESS_REVOKED";
        if(p.ownerId()!=owner.id()||p.id()!=manifest.path("postingId").asLong()||p.rowVersion()!=manifest.path("postingVersion").asLong(-1)||p.revisionId()!=l.run().postingRevisionId()||p.isRestricted()||!p.status().equals("OPEN")||!p.recruitDeadline().isAfter(p.dbNow()))return "POSTING_CHANGED";
        for(var c:manifest.path("candidates")){long member=c.path("memberId").asLong();if(!inputs.eligible(member,c.path("profileVersion").asLong(),c.path("authVersion").asLong())||profiles.find(member).id()!=c.path("profileId").asLong())return "CANDIDATE_CHANGED";}
        return null;
    }
    private Result result(Locked l){String status=l.run().status(),error=l.run().errorCode();JsonNode result=null;if(Set.of("PENDING","RUNNING","SUCCEEDED").contains(status)){String invalid=guard(l);if(invalid!=null){common.terminal(l.run().id(),"STALE",invalid);status="STALE";error=invalid;}}
        if(status.equals("SUCCEEDED"))try{result=checked(l);}catch(RuntimeException ex){common.terminal(l.run().id(),"FAILED","AI_OUTPUT_INVALID");status="FAILED";error="AI_OUTPUT_INVALID";}
        return new Result(Long.toString(l.run().id()),"RECOMMEND",status,ConsultationInputBuilder.VERSION,result,error==null?null:failure(error));
    }
    private JsonNode verifiedRequest(Locked l) {
        var q=json.readTree(store.read(l.snapshot().requestObjectKey(),l.snapshot().requestHash()));
        verify(l,q);
        return q;
    }
    private JsonNode checked(Locked l){var q=verifiedRequest(l);var v=validator.validate(l.run().resultJson().getBytes(java.nio.charset.StandardCharsets.UTF_8),q);if(v.failureCode()!=null)throw new IllegalStateException("Failed recommendation");return RecommendationRanking.visibleResult(v.envelope().get("result"));}
    private void verify(Locked l,JsonNode q){var r=l.run();var s=l.snapshot();if(!s.task().equals("RECOMMEND")||!s.schemaVersion().equals(ConsultationInputBuilder.VERSION)||!s.requestId().equals(r.requestId())||!s.requestHash().equals(r.inputHash())||!q.path("schema_version").asText().equals(ConsultationInputBuilder.VERSION)||!q.path("task").asText().equals("RECOMMEND")||!q.path("request_id").asText().equals(r.requestId())||!q.path("context").equals(json.readTree(r.contextJson()))||!q.path("context").equals(json.readTree(s.contextJson()))||!q.path("context").path("posting_revision_id").asText().equals(Long.toString(r.postingRevisionId()))||!q.path("context").path("scope_hash").asText().equals(postings.get(l.posting().id()).snapshotHash()))throw new IllegalStateException("Recommendation snapshot mismatch");}
    private Failure failure(String code){String message=switch(code){case "POSTING_CHANGED"->"공고 상태가 바뀌어 이전 추천을 사용할 수 없습니다.";case "CANDIDATE_CHANGED"->"개발자의 프로필 또는 참여 상태가 바뀌었습니다. 다시 추천해 주세요.";case "AI_ACCESS_REVOKED"->"추천 사용 동의 또는 계정 권한이 변경되었습니다.";case "MODEL_NOT_CONFIGURED","AI_SERVICE_NOT_CONFIGURED"->"AI 추천 서비스 연결 준비가 필요합니다.";case "MODEL_TIMEOUT"->"추천 응답 시간이 초과되었습니다.";default->"추천을 완료하지 못했습니다. 현재 상태를 다시 확인해 주세요.";};return new Failure(code,message,Set.of("MODEL_TIMEOUT","MODEL_UNAVAILABLE","AI_EXECUTION_INTERRUPTED","AI_STORAGE_FAILED").contains(code));}
    private String purpose(long id){return "AI_RECOMMEND:"+id;}private List<String> strings(JsonNode array){return array.valueStream().map(JsonNode::asText).toList();}
}
