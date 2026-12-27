package com.ssafy.scope.matching;
import java.time.*;import java.util.*;
import com.ssafy.scope.common.*;import com.ssafy.scope.draft.DraftHash;import com.ssafy.scope.profile.*;import com.ssafy.scope.posting.*;
import com.ssafy.scope.notification.NotificationService;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.Transactional;import org.springframework.transaction.annotation.Isolation;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.matching.MatchingDtos.*;
@Service @Profile("db")
public class MatchingService {
    public record Scope(String postingRevisionId,String workPlan,String additionalCosts,List<Answer> answers) {}
    public record FrozenProposal(String postingRevisionId,String applicantId,String invitationId,String route,long quoteAmountWon,int durationDays,LocalDate availableStartDate,Scope scope,JsonNode profileSnapshot) {}
    private final MatchingAccess access;private final MatchingMapper rows;private final PostingService postings;private final PostingMapper postingRows;private final RecommendationInputBuilder candidates;private final RecommendationService recommendations;private final ProfileMapper profiles;private final ProfileService profileService;private final IdempotentCommands commands;private final DraftHash hashes;private final JsonMapper json;
    private final NotificationService notifications;
    public MatchingService(MatchingAccess access,MatchingMapper rows,PostingService postings,PostingMapper postingRows,RecommendationInputBuilder candidates,RecommendationService recommendations,ProfileMapper profiles,ProfileService profileService,IdempotentCommands commands,DraftHash hashes,JsonMapper json,NotificationService notifications){this.access=access;this.rows=rows;this.postings=postings;this.postingRows=postingRows;this.candidates=candidates;this.recommendations=recommendations;this.profiles=profiles;this.profileService=profileService;this.commands=commands;this.hashes=hashes;this.json=json;this.notifications=notifications;}
    @Transactional(isolation=Isolation.READ_COMMITTED) public Invitation invite(long postingId,Invite input,String key){
        var owner=access.actor(true);return commands.run(owner.id(),"SUPPORT_INVITE",key,List.of(postingId,input),Invitation.class,()->{
            var p=access.posting(postingId,owner.id(),true);revision(p,input.postingRevisionId());long recipient=MatchingAccess.id(input.recipientId());if(recipient==owner.id())throw MatchingAccess.invalid("다른 개발자를 선택해 주세요.");
            postings.get(postingId); // An invitation must point to an actionable, verified revision.
            if(!candidates.eligible(recipient,null,null))throw new ApiException(409,"DEVELOPER_UNAVAILABLE","현재 지원 요청을 받을 수 없는 개발자입니다.");
            Long run=input.aiRunId()==null?null:MatchingAccess.id(input.aiRunId());if(run!=null)recommendations.requireCandidate(run,postingId,recipient);
            if(rows.applicationExists(postingId,recipient)>0)throw new ApiException(409,"APPLICATION_EXISTS","이 개발자가 제출한 지원서를 확인해 주세요.");
            rows.expirePosting(postingId);var pending=rows.pending(postingId,recipient);if(pending!=null){rows.expireOne(pending.id());if(rows.invitation(pending.id()).status().equals("PENDING"))throw new ApiException(409,"INVITATION_ALREADY_PENDING","이 개발자에게 보낸 지원 요청이 대기 중입니다.");}
            p=access.posting(postingId,owner.id(),true);
            int hours=input.responseHours()==null?48:input.responseHours();
            rows.insertInvitation(owner.id(),recipient,postingId,p.revisionId(),run,expires(p,hours),input.message(),hours);
            long invitationId = rows.lastId();
            notifications.supportRequested(recipient, invitationId, postingId);
            return invitation(rows.invitation(invitationId));
        });
    }
    @Transactional(isolation=Isolation.READ_COMMITTED) public Invitation adjust(long id,Adjust input,String key){var actor=access.actor(true);return commands.run(actor.id(),"INVITATION_ADJUST",key,List.of(id,input),Invitation.class,()->{var i=party(id,actor.id());if(i.senderId()!=actor.id())throw new ApiException(403,"ACTION_NOT_ALLOWED","요청을 보낸 사장님만 기한을 바꿀 수 있습니다.");var p=access.posting(i.postingId(),actor.id(),true);i=rows.lockInvitation(id);pending(i,p);VersionGuard.matches(i.rowVersion(),input.expectedVersion());if(rows.adjust(id,input.expectedVersion(),expires(p,input.responseHours()),input.responseHours())!=1)throw staleInvitation();return invitation(rows.invitation(id));});}
    @Transactional(isolation=Isolation.READ_COMMITTED)
    public Invitation decide(long id, Decision input, String key, boolean cancel) {
        var actor = access.actor(false);
        String operation = cancel ? "INVITATION_CANCEL" : "INVITATION_DECLINE";
        return commands.run(actor.id(), operation, key, List.of(id, input), Invitation.class, () -> {
            var request = party(id, actor.id());
            long responder = cancel ? request.senderId() : request.recipientId();
            if (responder != actor.id())
                throw new ApiException(403, "ACTION_NOT_ALLOWED", "이 요청의 역할에 맞는 작업만 할 수 있습니다.");
            var posting = access.posting(request.postingId(), null, false);
            request = rows.lockInvitation(id);
            pending(request, posting);
            VersionGuard.matches(request.rowVersion(), input.expectedVersion());
            String status = cancel ? "CANCELED" : "DECLINED";
            if (rows.respond(id, input.expectedVersion(), status) != 1) throw staleInvitation();
            if (cancel) notifications.supportRequestCanceled(request.recipientId(), id, request.postingId());
            else notifications.supportRequestDeclined(request.senderId(), id, request.postingId());
            return invitation(rows.invitation(id));
        });
    }
    // Internal projection only. The public invitation body stays identical on all routes.
    record InvitationDetail(Invitation invitation, Instant createdAt) {}
    @Transactional(isolation=Isolation.READ_COMMITTED)
    public InvitationDetail getInvitation(long id) {
        var actor = access.actor(false);
        var request = party(id, actor.id());
        if ("PENDING".equals(request.status())) {
            access.posting(request.postingId(), null, false);
            rows.expireOne(id);
            request = party(id, actor.id());
        }
        return new InvitationDetail(invitation(request), request.createdAt().toInstant(ZoneOffset.UTC));
    }
    @Transactional(isolation=Isolation.READ_COMMITTED)
    public InvitationPage invitations(String box, Long postingId, Long cursor, int limit) {
        var actor = access.actor(false);
        MatchingAccess.page(cursor, limit);
        if (!Set.of("SENT", "RECEIVED").contains(box))
            throw MatchingAccess.invalid("SENT 또는 RECEIVED를 선택해 주세요.");
        if (postingId != null && postingId <= 0) throw MatchingAccess.invalid("공고 번호를 확인해 주세요.");
        for (long posting : rows.actorPostingIds(actor.id(), box, postingId)) {
            access.posting(posting, null, false);
            rows.expirePosting(posting);
        }
        var found = rows.invitations(actor.id(), box, postingId, cursor, limit + 1);
        var items = found.stream().limit(limit).map(this::invitation).toList();
        return new InvitationPage(items, found.size() > limit ? items.getLast().invitationId() : null);
    }
    @Transactional(isolation=Isolation.READ_COMMITTED) public Application submit(long postingId,ApplicationSubmit input,String key){
        var developer=access.actor(true);return commands.run(developer.id(),"APPLICATION_SUBMIT",key,List.of(postingId,input),Application.class,()->{
            var p=access.posting(postingId,null,true);revision(p,input.postingRevisionId());if(p.ownerId()==developer.id())throw MatchingAccess.invalid("본인의 공고에는 지원할 수 없습니다.");
            if(rows.applicationExists(postingId,developer.id())>0)throw new ApiException(409,"APPLICATION_EXISTS","이미 제출한 지원서를 확인해 주세요.");
            var profile=profiles.lock(developer.id());if(profile==null||profile.isRestricted())throw new ApiException(409,"PROFILE_REQUIRED","지원할 개발자 프로필을 먼저 준비해 주세요.");
            if(input.availableStartDate()!=null&&(input.availableStartDate().getYear()<1000||input.availableStartDate().getYear()>9999))throw MatchingAccess.invalid("착수 가능일의 연도를 확인해 주세요.");
            MatchingMapper.InvitationRow invitation=null;
            if(input.invitationId()!=null){invitation=rows.lockInvitation(MatchingAccess.id(input.invitationId()));if(invitation==null||invitation.postingId()!=postingId||invitation.recipientId()!=developer.id())throw ApiException.hidden();pending(invitation,p);}
            else {rows.expirePosting(postingId);var previous=rows.pending(postingId,developer.id());if(previous!=null){rows.expireOne(previous.id());previous=rows.lockInvitation(previous.id());if(previous.status().equals("PENDING")){pending(previous,p);invitation=previous;}}}
            String route=invitation==null?"DIRECT_APPLICATION":invitation.aiRunId()==null?"DIRECT_INVITE":"AI_RECOMMENDATION_INVITE";
            var answers=normalizeAnswers(postings.get(postingId),input.answers());
            var scope=new Scope(input.postingRevisionId(),input.workPlan(),input.additionalCosts(),answers);var profileSnapshot=json.valueToTree(profileService.mine());String invitationId=invitation==null?null:Long.toString(invitation.id());
            var frozen=new FrozenProposal(input.postingRevisionId(),Long.toString(developer.id()),invitationId,route,input.quoteAmountWon(),input.durationDays(),input.availableStartDate(),scope,profileSnapshot);
            rows.insertApplication(postingId,developer.id(),invitation==null?null:invitation.id(),route);long application=rows.lastId();
            rows.insertApplicationRevision(postingId,application,p.revisionId(),input.quoteAmountWon(),input.durationDays(),input.availableStartDate(),json.writeValueAsString(scope),json.writeValueAsString(profileSnapshot),hashes.canonical(frozen));long revision=rows.lastId();
            for(var answer:answers)rows.insertAnswer(postingId,p.revisionId(),revision,MatchingAccess.id(answer.itemId()),answer.state().name(),answer.text());
            if(rows.submitApplication(application,revision)!=1)throw new ApiException(409,"POSTING_NOT_OPEN","현재 모집 중인 공고가 아닙니다.");
            if(invitation!=null&&rows.respond(invitation.id(),invitation.rowVersion(),"APPLIED")!=1)throw staleInvitation();
            notifications.applicationReceived(p.ownerId(), postingId, application);
            return application(rows.application(application));
        });
    }
    List<Answer> normalizeAnswers(PostingDtos.Detail posting,List<Answer> inputAnswers){
        var byId=new HashMap<String,PostingDtos.Item>();posting.items().forEach(i->byId.put(i.itemId(),i));var supplied=new HashMap<String,Answer>();
            for(var answer:inputAnswers){
                if(!byId.containsKey(answer.itemId())||supplied.putIfAbsent(answer.itemId(),answer)!=null)throw MatchingAccess.invalid("현재 공고의 서로 다른 항목에 답변해 주세요.");
                if(answer.state()==AnswerState.INCLUDED&&(answer.text()==null||answer.text().isBlank()))throw MatchingAccess.invalid("포함할 항목은 구현 내용을 적어 주세요.");
                if(answer.state()==AnswerState.UNANSWERED&&answer.text()!=null)throw MatchingAccess.invalid("미답변 항목의 내용은 비워 주세요.");
                if(answer.text()!=null&&answer.text().isBlank())throw MatchingAccess.invalid("답변을 작성하거나 null로 보내 주세요.");
                if(byId.get(answer.itemId()).state()==com.ssafy.scope.draft.DraftDtos.State.EXCLUDED&&answer.state()==AnswerState.INCLUDED)throw MatchingAccess.invalid("공고에서 제외한 기능을 포함한다고 답변할 수 없습니다.");
            }
            return posting.items().stream().map(i->supplied.getOrDefault(i.itemId(),new Answer(i.itemId(),AnswerState.UNANSWERED,null))).toList();
    }
    @Transactional(isolation=Isolation.READ_COMMITTED) public Application getApplication(long id){var actor=access.actor(false);var r=rows.application(id);if(r==null)throw ApiException.hidden();var p=access.posting(r.postingId(),null,false);if(actor.id()!=r.applicantId()&&actor.id()!=p.ownerId())throw ApiException.hidden();return application(r);}
    @Transactional(isolation=Isolation.READ_COMMITTED) public ApplicationPage received(long postingId,Long cursor,int limit){var actor=access.actor(false);access.posting(postingId,actor.id(),false);MatchingAccess.page(cursor,limit);return applicationPage(rows.receivedApplications(postingId,cursor,limit+1),limit);}
    @Transactional(isolation=Isolation.READ_COMMITTED) public ApplicationPage mine(Long cursor,int limit){var actor=access.actor(false);MatchingAccess.page(cursor,limit);return applicationPage(rows.myApplications(actor.id(),cursor,limit+1),limit);}
    private ApplicationPage applicationPage(List<MatchingMapper.ApplicationListRow> rows, int limit) {
        var items = rows.stream().limit(limit).map(row -> new ApplicationSummary(
                Long.toString(row.id()), Long.toString(row.revisionId()), Long.toString(row.postingId()),
                Long.toString(row.postingRevisionId()), Long.toString(row.applicantId()), row.entryRoute(),
                row.status(), row.rowVersion(), row.quoteAmount(), row.durationDays(), row.availableStart(),
                row.submittedAt().atOffset(ZoneOffset.UTC), row.applicantNickname(), row.closeReason(),
                row.offerId() == null ? null : new PendingSelection(row.offerId().toString(),
                        row.offerExpiresAt().atOffset(ZoneOffset.UTC)))).toList();
        return new ApplicationPage(items, rows.size() > limit ? items.getLast().applicationId() : null);
    }
    public Application decodeSnapshot(MatchingMapper.ApplicationRow row){return application(row);}
    private Application application(MatchingMapper.ApplicationRow row) {
        Scope scope;
        JsonNode profile;
        try {
            scope = json.readValue(row.scopeJson(), Scope.class);
            profile = json.readTree(row.profileSnapshotJson());
        } catch (JacksonException ex) {
            throw unsupportedApplication();
        }
        if (scope == null || scope.answers() == null || !Long.toString(row.postingRevisionId()).equals(scope.postingRevisionId())
                || profile == null || !profile.isObject()) throw unsupportedApplication();
        String invitation = row.sourceInvitationId() == null ? null : row.sourceInvitationId().toString();
        var frozen = new FrozenProposal(Long.toString(row.postingRevisionId()), Long.toString(row.applicantId()),
                invitation, row.entryRoute(), row.quoteAmount(), row.durationDays(), row.availableStart(), scope, profile);
        if (!hashes.canonical(frozen).equals(row.snapshotHash()))
            throw unsupportedApplication();
        var itemTitles = new HashMap<String, String>();
        for (var item : postingRows.items(row.postingRevisionId())) itemTitles.put(Long.toString(item.id()), item.title());
        return new Application(Long.toString(row.id()), Long.toString(row.revisionId()), Long.toString(row.postingId()),
                Long.toString(row.postingRevisionId()), Long.toString(row.applicantId()), invitation, row.entryRoute(),
                row.status(), row.rowVersion(), row.quoteAmount(), row.durationDays(), row.availableStart(), scope.answers(),
                scope.workPlan(), scope.additionalCosts(), row.snapshotHash(), row.submittedAt().atOffset(ZoneOffset.UTC),
                profile, Map.copyOf(itemTitles), row.closeReason());
    }
    private ApiException unsupportedApplication() {
        return new ApiException(409,"APPLICATION_CONTENT_UNSUPPORTED","저장된 지원서의 내용을 확인할 수 없어 요청을 진행할 수 없습니다.");
    }
    private MatchingMapper.InvitationRow party(long id,long actor){var i=rows.invitation(id);if(i==null||(i.senderId()!=actor&&i.recipientId()!=actor))throw ApiException.hidden();return i;}
    private Invitation invitation(MatchingMapper.InvitationRow i){return new Invitation(Long.toString(i.id()),Long.toString(i.postingId()),i.postingRevisionId()==null?null:Long.toString(i.postingRevisionId()),Long.toString(i.senderId()),Long.toString(i.recipientId()),i.aiRunId()==null?null:Long.toString(i.aiRunId()),i.aiRunId()==null?"DIRECT_INVITE":"AI_RECOMMENDATION_INVITE",i.message(),i.responseHours(),i.expiresAt().atOffset(ZoneOffset.UTC),i.status(),i.rowVersion(),i.recipientNickname());}
    private void revision(MatchingMapper.Posting p,String revision){if(p.revisionId()!=MatchingAccess.id(revision))throw new ApiException(409,"STALE_REVISION","공고 조건이 바뀌었습니다. 최신 공고를 확인해 주세요.");}
    private void pending(MatchingMapper.InvitationRow i,MatchingMapper.Posting p){if(!i.status().equals("PENDING")||!i.expiresAt().isAfter(p.dbNow())||!p.recruitDeadline().isAfter(p.dbNow())||!p.status().equals("OPEN")||p.isRestricted()||i.postingRevisionId()==null||i.postingRevisionId()!=p.revisionId())throw staleInvitation();}
    private LocalDateTime expires(MatchingMapper.Posting p,int hours){var result=p.dbNow().plusHours(hours);return result.isAfter(p.recruitDeadline())?p.recruitDeadline():result;}
    private ApiException staleInvitation(){return new ApiException(409,"INVITATION_NOT_PENDING","현재 대기 중인 요청이 아닙니다. 상태와 기한을 다시 확인해 주세요.");}
}
