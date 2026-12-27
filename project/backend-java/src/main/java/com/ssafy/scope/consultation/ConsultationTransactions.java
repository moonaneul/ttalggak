package com.ssafy.scope.consultation;
import com.ssafy.scope.auth.*;
import com.ssafy.scope.common.*;
import com.ssafy.scope.draft.*;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.consultation.ConsultationDtos.*;
@Service @Profile("db")
public class ConsultationTransactions {
    public record Claimed(long runId,byte[] body,String hash,JsonNode request) {}
    private record Locked(Member member,DraftMapper.Row draft,ConsultationMapper.Run run,ConsultationMapper.Snapshot snapshot) {}
    private final MemberMapper members;private final DraftMapper draftRows;private final DraftService drafts;
    private final ConsultationMapper runs;private final ConsultationInputBuilder inputs;private final IdempotentCommands commands;
    private final AiSnapshotStore store;private final ConsultationPolicy policy;private final JsonMapper json;private final ConsultResponseValidator validator;private final int dailyLimit;
    private final AiWorkerAvailability availability;
    public ConsultationTransactions(MemberMapper members,DraftMapper draftRows,DraftService drafts,ConsultationMapper runs,ConsultationInputBuilder inputs,IdempotentCommands commands,AiSnapshotStore store,ConsultationPolicy policy,JsonMapper json,ConsultResponseValidator validator,@Value("${app.ai.daily-consultation-limit:20}")int dailyLimit,AiWorkerAvailability availability){
        this.members=members;this.draftRows=draftRows;this.drafts=drafts;this.runs=runs;this.inputs=inputs;this.commands=commands;this.store=store;this.policy=policy;this.json=json;this.validator=validator;this.dailyLimit=dailyLimit;this.availability=availability;if(dailyLimit<1)throw new IllegalArgumentException("Daily AI limit required");
    }
    Member actor(){
        var session=SessionActor.current();var m=members.lock(session.memberId());
        if(m==null||m.authVersion()!=session.authVersion()||!m.accountType().equals(session.accountType())||!Set.of("ACTIVE","RESTRICTED").contains(m.status()))throw ApiException.unauthorized();
        if(!m.accountType().equals("USER"))throw ApiException.hidden();return m;
    }
    @Transactional public Job start(long draftId,Start input,String key){
        var m=actor();if(!m.status().equals("ACTIVE"))throw new ApiException(403,"NEW_TRADE_NOT_ALLOWED","현재 계정은 새 상담을 시작할 수 없습니다.");
        if(!ConsultationPolicy.VERSION.equals(input.consentVersion()))throw new ApiException(409,"POLICY_CHANGED","상담 사용 안내를 다시 확인해 주세요.");
        return commands.run(m.id(),"CONSULT_START",key,List.of(draftId,input),Job.class,()->{
            var basis=drafts.consultationBasis(draftId,input.expectedVersion());
            drafts.lockCurrentForConsultation(draftId,input.expectedVersion(),basis.scopeHash());
            if(runs.active(m.id(),draftId)>0)throw new ApiException(409,"AI_ALREADY_RUNNING","진행 중인 상담 결과를 먼저 확인해 주세요.");
            availability.requireEnabled(AiWorkerAvailability.Task.CONSULT);
            runs.ensureQuota(m.id());if(runs.quota(m.id())>=dailyLimit)throw new ApiException(429,"RATE_LIMITED","오늘의 상담 요청 한도에 도달했습니다.");
            String requestId=UUID.randomUUID().toString();var prepared=inputs.prepare(draftId,input.expectedVersion(),requestId);String context=json.writeValueAsString(prepared.request().context());
            runs.insert(m.id(),draftId,prepared.requestSha256(),ConsultationInputBuilder.VERSION,requestId,context);long id=runs.lastInsertId();
            String objectKey=store.write(requestId,prepared.requestBody());
            var manifest=Map.of("ownerAuthVersion",m.authVersion(),"consentVersion",ConsultationPolicy.VERSION,"consentHash",policy.hash(),"sources",prepared.request().sources().stream().map(s->Map.of("source_id",s.source_id(),"content_hash",s.content_hash(),"version",s.version(),"role",s.role())).toList());
            runs.insertSnapshot(id,requestId,ConsultationInputBuilder.VERSION,prepared.requestSha256(),context,json.writeValueAsString(manifest),objectKey);
            runs.appendConsent(m.id(),purpose(id),ConsultationPolicy.VERSION,true,policy.hash());
            runs.turn(draftId,id,m.id(),"OWNER_INPUT",json.writeValueAsString(Map.of("requestId",requestId,"inputHash",prepared.requestSha256(),"allowAiUse",true,"consentVersion",ConsultationPolicy.VERSION)),input.expectedVersion());
            runs.useQuota(m.id());return new Job(Long.toString(id),"CONSULT","PENDING",ConsultationInputBuilder.VERSION);
        });
    }
    @Transactional public Result get(long id){var m=actor();return result(lock(id,m));}
    @Transactional public Page list(long draftId,Long cursor,int limit){
        var m=actor();if(limit<1||limit>50||(cursor!=null&&cursor<=0))throw new ApiException(400,"VALIDATION_FAILED","조회 수와 커서를 확인해 주세요.");
        if(draftRows.lock(draftId,m.id())==null)throw ApiException.hidden();var rows=runs.list(m.id(),draftId,cursor,limit+1);boolean more=rows.size()>limit;var items=new ArrayList<Job>();
        for(var row:rows.stream().limit(limit).toList()){var r=result(lock(row.id(),m));items.add(new Job(r.aiRunId(),r.task(),r.status(),r.schemaVersion()));}
        return new Page(List.copyOf(items),more?items.getLast().aiRunId():null);
    }
    @Transactional public Revoked revoke(long id,String key){
        var m=actor();return commands.run(m.id(),"CONSULT_REVOKE",key,id,Revoked.class,()->{
            var l=lock(id,m);runs.appendConsent(m.id(),purpose(id),ConsultationPolicy.VERSION,false,policy.hash());runs.terminal(id,"STALE","AI_ACCESS_REVOKED");
            return new Revoked(Long.toString(id),true,runs.find(id).status());
        });
    }
    // Every application rechecks the persisted request inside its write transaction.
    @Transactional(propagation=Propagation.MANDATORY) public JsonNode requireApplicable(long id,long expectedDraftVersion){
        var m=actor();var l=lock(id,m);String invalid=guard(l);
        if(invalid!=null||l.run().status().equals("STALE"))throw new ApiException(409,"STALE_REVISION","초안 또는 상담 사용 권한이 변경되었습니다.");
        VersionGuard.matches(l.draft().rowVersion(),expectedDraftVersion);
        if(!l.run().status().equals("SUCCEEDED"))throw new ApiException(409,"AI_NOT_READY","사용 가능한 상담 결과가 없습니다.");
        try{return checkedResult(l);}catch(RuntimeException ex){throw new ApiException(409,"AI_OUTPUT_INVALID","상담 결과를 확인할 수 없습니다.");}
    }
    @Transactional(propagation=Propagation.MANDATORY)
    public JsonNode requireForDraft(long id,long draftId,long version){
        var m=actor();var l=lock(id,m);if(l.run().draftId()!=draftId)throw ApiException.hidden();
        return requireApplicable(id,version);
    }
    @Transactional public Claimed claim(long id){
        var l=workerLock(id);if(l==null||!l.run().status().equals("PENDING"))return null;
        String invalid=guard(l);if(invalid!=null){runs.terminal(id,"STALE",invalid);return null;}
        try{
            byte[] body=store.read(l.snapshot().requestObjectKey(),l.snapshot().requestHash());var request=json.readTree(body);verifySnapshot(l,request);
            if(runs.claim(id)!=1)return null;return new Claimed(id,body,l.run().inputHash(),request);
        }catch(RuntimeException ex){runs.terminal(id,"FAILED","AI_REQUEST_UNAVAILABLE");return null;}
    }
    @Transactional public void finish(long id,ConsultResponseValidator.Validated response,String failure,String modelName){
        var l=workerLock(id);if(l==null||!l.run().status().equals("RUNNING"))return;
        String invalid=guard(l);if(invalid!=null){runs.terminal(id,"STALE",invalid);return;}
        if(failure!=null){runs.terminal(id,"FAILED",failure);return;}
        try{
            var request=json.readTree(store.read(l.snapshot().requestObjectKey(),l.snapshot().requestHash()));verifySnapshot(l,request);
            var validated=validator.validate(json.writeValueAsBytes(response.envelope()),request);
            if(validated.failureCode()!=null){runs.terminal(id,"FAILED",validated.failureCode());return;}
            String envelope=json.writeValueAsString(validated.envelope());
            if(runs.succeed(id,envelope,modelName)==1)runs.turn(l.run().draftId(),id,l.member().id(),"AI_SUGGESTION",envelope,request.path("context").path("draft_version").asLong());
        }catch(RuntimeException ex){runs.terminal(id,"FAILED","AI_OUTPUT_INVALID");}
    }
    @Transactional public void recoverInterrupted(){runs.recoverInterrupted();}
    private Locked lock(long id,Member actor){
        var peek=runs.find(id);if(peek==null||peek.requestedBy()!=actor.id())throw ApiException.hidden();
        var draft=draftRows.lock(peek.draftId(),actor.id());var run=runs.lock(id);if(draft==null||run==null||run.requestedBy()!=actor.id()||run.draftId()!=peek.draftId())throw ApiException.hidden();
        return new Locked(actor,draft,run,runs.snapshot(id));
    }
    private Locked workerLock(long id){
        var peek=runs.find(id);if(peek==null)return null;var m=members.lock(peek.requestedBy());if(m==null)return null;
        var draft=draftRows.lock(peek.draftId(),m.id());var run=runs.lock(id);if(run==null||run.requestedBy()!=m.id()||run.draftId()!=peek.draftId())return null;
        return new Locked(m,draft,run,runs.snapshot(id));
    }
    private String guard(Locked l){
        if(l.snapshot()==null||!ConsultationInputBuilder.VERSION.equals(l.run().schemaVersion()))return "AI_REQUEST_UNAVAILABLE";
        var manifest=json.readTree(l.snapshot().evidenceManifest());var consent=runs.latestConsent(l.member().id(),purpose(l.run().id()));
        if(!l.member().accountType().equals("USER")||!l.member().status().equals("ACTIVE")||l.member().authVersion()!=manifest.path("ownerAuthVersion").asLong(-1)||consent==null||!consent.granted()||!consent.policyVersion().equals(ConsultationPolicy.VERSION)||!consent.contentHash().equals(policy.hash())||!manifest.path("consentHash").asText().equals(policy.hash()))return "AI_ACCESS_REVOKED";
        var context=json.readTree(l.run().contextJson());
        try{if(!drafts.matchesConsultationBasis(l.draft(),context.path("draft_version").asLong(-1),context.path("scope_hash").asText()))return "DRAFT_CHANGED";}catch(RuntimeException ex){return "DRAFT_CHANGED";}
        return null;
    }
    private Result result(Locked l){
        var run=l.run();String status=run.status(),error=run.errorCode();JsonNode result=null;
        if(Set.of("PENDING","RUNNING","SUCCEEDED").contains(status)){
            String invalid=guard(l);if(invalid!=null){runs.terminal(run.id(),"STALE",invalid);status="STALE";error=invalid;}
        }
        if(status.equals("SUCCEEDED"))try{result=checkedResult(l);}catch(RuntimeException ex){runs.terminal(run.id(),"FAILED","AI_OUTPUT_INVALID");status="FAILED";error="AI_OUTPUT_INVALID";}
        return new Result(Long.toString(run.id()),"CONSULT",status,ConsultationInputBuilder.VERSION,result,error==null?null:failure(error));
    }
    private JsonNode checkedResult(Locked l){
        var request=json.readTree(store.read(l.snapshot().requestObjectKey(),l.snapshot().requestHash()));verifySnapshot(l,request);
        var checked=validator.validate(l.run().resultJson().getBytes(java.nio.charset.StandardCharsets.UTF_8),request);
        if(checked.failureCode()!=null)throw new IllegalStateException("Failed result");return checked.envelope().get("result").deepCopy();
    }
    private void verifySnapshot(Locked l,JsonNode request){
        var run=l.run();var snap=l.snapshot();
        if(!snap.task().equals("CONSULT")||!snap.schemaVersion().equals(ConsultationInputBuilder.VERSION)||!snap.requestId().equals(run.requestId())||!snap.requestHash().equals(run.inputHash())||!request.path("schema_version").asText().equals(ConsultationInputBuilder.VERSION)||!request.path("request_id").asText().equals(run.requestId())||!request.path("task").asText().equals("CONSULT")||!request.path("context").equals(json.readTree(run.contextJson()))||!request.path("context").equals(json.readTree(snap.contextJson()))||!request.path("context").path("draft_id").asText().equals(Long.toString(run.draftId())))throw new IllegalStateException("Snapshot metadata mismatch");
    }
    private String purpose(long id){return "AI_CONSULT:"+id;}
    private Failure failure(String code){
        String message=switch(code){case "DRAFT_CHANGED"->"초안이 바뀌어 이전 상담 결과를 사용할 수 없습니다.";case "AI_ACCESS_REVOKED"->"상담 사용 동의 또는 계정 권한이 변경되었습니다.";case "MODEL_NOT_CONFIGURED","AI_SERVICE_NOT_CONFIGURED"->"AI 상담 서비스 연결 준비가 필요합니다.";case "MODEL_TIMEOUT"->"상담 응답 시간이 초과되었습니다.";case "AI_EXECUTION_INTERRUPTED"->"서버가 중단되어 상담을 완료하지 못했습니다.";case "AI_OUTPUT_INVALID"->"AI 응답이 연동 규격에 맞지 않습니다.";default->"상담을 완료하지 못했습니다. 최신 상태를 확인해 주세요.";};
        return new Failure(code,message,Set.of("MODEL_TIMEOUT","MODEL_UNAVAILABLE","AI_EXECUTION_INTERRUPTED").contains(code));
    }
}
