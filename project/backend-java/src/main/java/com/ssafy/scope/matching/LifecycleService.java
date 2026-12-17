package com.ssafy.scope.matching;
import java.time.*;import java.util.*;
import com.ssafy.scope.common.*;import com.ssafy.scope.draft.*;import com.ssafy.scope.posting.*;import com.ssafy.scope.profile.*;import com.ssafy.scope.review.*;
import com.ssafy.scope.notification.NotificationService;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.*;
import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.matching.LifecycleDtos.*;

@Service @Profile("db") @Transactional(isolation=Isolation.READ_COMMITTED)
public class LifecycleService {
 private final NotificationService notifications;private final MatchingAccess access;private final MatchingMapper matching;private final LifecycleMapper rows;private final PostingMapper postings;private final PostingService postingService;private final MatchingService applications;private final ReviewMapper review;private final ProfileMapper profiles;private final ProfileService profileService;private final IdempotentCommands commands;private final DraftHash hashes;private final JsonMapper json;
 public LifecycleService(NotificationService notifications,MatchingAccess access,MatchingMapper matching,LifecycleMapper rows,PostingMapper postings,PostingService postingService,MatchingService applications,ReviewMapper review,ProfileMapper profiles,ProfileService profileService,IdempotentCommands commands,DraftHash hashes,JsonMapper json){this.notifications=notifications;this.access=access;this.matching=matching;this.rows=rows;this.postings=postings;this.postingService=postingService;this.applications=applications;this.review=review;this.profiles=profiles;this.profileService=profileService;this.commands=commands;this.hashes=hashes;this.json=json;}

 public PostingDtos.Detail revisePosting(long id,RevisePosting in,String key){var actor=access.actor(true);return commands.run(actor.id(),"POSTING_REVISE",key,List.of(id,in),PostingDtos.Detail.class,()->{
  var p=access.posting(id,actor.id(),false);postingProof(p,in.expectedPostingVersion(),in.basePostingRevisionId());mutablePosting(p);if(p.isRestricted())throw conflict("운영 제한 중인 공고는 수정할 수 없습니다.");
  var old=verifiedSnapshot(id,p.revisionId());var oldItems=new HashMap<String,DraftDtos.ItemView>();old.items().forEach(i->oldItems.put(i.itemKey(),i));var keys=new HashSet<String>();var items=new ArrayList<DraftDtos.ItemView>();
  for(var item:in.items()){if(!keys.add(item.itemKey()))throw invalid("서로 다른 기능·조건 키를 입력해 주세요.");var previous=oldItems.get(item.itemKey());items.add(new DraftDtos.ItemView(previous==null?UUID.randomUUID().toString():previous.itemId(),item.itemKey(),item.kind(),item.audience(),item.title(),item.text(),item.state()));}
  if(items.stream().noneMatch(i->i.kind()==DraftDtos.Kind.FEATURE&&i.state()!=DraftDtos.State.EXCLUDED))throw invalid("모집할 기능을 하나 이상 남겨 주세요.");
  if(in.budgetMode()==DraftDtos.BudgetMode.AMOUNT?in.budgetAmountWon()==null:in.budgetAmountWon()!=null)throw invalid("예산 금액 또는 협의 중 하나를 선택해 주세요.");
  if(in.deadlineMode()==DraftDtos.DeadlineMode.DATE?in.desiredCompletionDate()==null:in.desiredCompletionDate()!=null)throw invalid("희망 완료일 또는 협의 중 하나를 선택해 주세요.");date(in.desiredCompletionDate());
  var content=new PostingDtos.Snapshot("posting-public-v1",old.sourceDraftVersion(),old.sourceScopeHash(),in.title(),in.brief(),List.copyOf(items),in.budgetMode(),in.budgetAmountWon(),in.deadlineMode(),in.desiredCompletionDate());
  if (old.equals(content)) return postingViewOwned(p);
  boolean coreChanged=!old.items().equals(content.items())||old.budgetMode()!=content.budgetMode()||!Objects.equals(old.budgetAmountWon(),content.budgetAmountWon())||old.deadlineMode()!=content.deadlineMode()||!Objects.equals(old.desiredCompletionDate(),content.desiredCompletionDate());
  long revision=store(id,content);String state=p.status().equals("OPEN")&&!p.recruitDeadline().isAfter(p.dbNow())?"EXPIRED":p.status();
  advance(p,revision,state,p.recruitDeadline());int affected=rows.reconfirm(id,false);invalidate(id);
  if (coreChanged) notifications.postingRevised(id, revision);
  else if (affected > 0 && state.equals("OPEN")) notifications.applicationReconfirmationRequired(id, revision);
  audit(actor.id(),"POSTING_REVISED","POSTING",id,Map.of("oldRevisionId",str(p.revisionId()),"revisionId",str(revision),"applicationsRequireReconfirmation",affected));return postingService.get(id);
 });}
 public PostingDtos.Detail cancelPosting(long id,PostingProof in,String key){var actor=access.actor(false);return commands.run(actor.id(),"POSTING_CANCEL",key,List.of(id,in),PostingDtos.Detail.class,()->{
  var p=access.posting(id,actor.id(),false);postingProof(p,in.expectedPostingVersion(),in.basePostingRevisionId());mutablePosting(p);if(p.status().equals("CANCELED"))throw conflict("이미 모집이 취소된 공고입니다.");
  advance(p,p.revisionId(),"CANCELED",p.recruitDeadline());int closed=rows.closeApplications(id);invalidate(id);notifications.postingCanceled(id,p.rowVersion()+1);audit(actor.id(),"POSTING_CANCELED","POSTING",id,Map.of("revisionId",str(p.revisionId()),"closedApplications",closed));return postingViewOwned(p);
 });}

 public record DeleteResult(String postingId,String outcome) {}
 public DeleteResult deletePosting(long id,PostingProof proof,boolean confirmed,String key){
  if(!confirmed)throw invalid("공고 삭제 또는 모집 취소를 확인해 주세요.");
  var actor=access.actor(false);
  return commands.run(actor.id(),"POSTING_DELETE",key,List.of(id,proof,confirmed),DeleteResult.class,()->{
   var p=access.posting(id,actor.id(),false);postingProof(p,proof.expectedPostingVersion(),proof.basePostingRevisionId());mutablePosting(p);
   if(rows.applicationCount(id)>0){cancelPosting(id,proof,key);return new DeleteResult(str(id),"CANCELED");}
   invalidate(id);if(rows.softDelete(id,p.rowVersion())!=1)throw stale();
   audit(actor.id(),"POSTING_DELETED","POSTING",id,Map.of("revisionId",str(p.revisionId())));
   return new DeleteResult(str(id),"DELETED");
  });
 }
 public PostingDtos.Detail reopenPosting(long id,ReopenPosting in,String key){var actor=access.actor(true);return commands.run(actor.id(),"POSTING_REOPEN",key,List.of(id,in),PostingDtos.Detail.class,()->{
  var p=access.posting(id,actor.id(),false);postingProof(p,in.expectedPostingVersion(),in.basePostingRevisionId());mutablePosting(p);if(p.isRestricted())throw conflict("운영 제한 중인 공고는 재모집할 수 없습니다.");
  boolean expired=p.status().equals("EXPIRED")||p.status().equals("OPEN")&&!p.recruitDeadline().isAfter(p.dbNow());if(!expired&&!Set.of("PAUSED","CANCELED").contains(p.status()))throw conflict("마감·일시중지·취소된 공고만 새 마감일로 재모집할 수 있습니다.");
  var deadline=in.recruitDeadline().withOffsetSameInstant(ZoneOffset.UTC).toLocalDateTime();if(deadline.getYear()<1000||deadline.getYear()>9999||!deadline.isAfter(p.dbNow()))throw invalid("현재보다 이후의 새 모집 마감일을 입력해 주세요.");
  long revision=store(id,verifiedSnapshot(id,p.revisionId()));advance(p,revision,"OPEN",deadline);int affected=rows.reconfirm(id,true);invalidate(id);
  if (affected > 0) notifications.applicationReconfirmationRequired(id, revision);
  audit(actor.id(),"POSTING_REOPENED","POSTING",id,Map.of("oldRevisionId",str(p.revisionId()),"revisionId",str(revision),"newRecruitDeadline",in.recruitDeadline().toString(),"applicationsRequireReconfirmation",affected));return postingService.get(id);
 });}
 public MatchingDtos.Application reviseApplication(long id,ReviseApplication in,String key){var actor=access.actor(true);var peek=requiredApplication(id);if(peek.applicantId()!=actor.id())throw ApiException.hidden();var p=access.posting(peek.postingId(),null,false);return commands.run(actor.id(),"APPLICATION_REVISE",key,List.of(id,in),MatchingDtos.Application.class,()->{
  access.posting(p.id(),null,true);pCheck(p,in.postingRevisionId());var head=review.lockHead(id);applicationProof(head,in.expectedApplicationVersion(),in.baseApplicationRevisionId());editableApplication(head);var old=matching.application(id);applications.decodeSnapshot(old);
  var profile=profiles.lock(actor.id());if(profile==null||profile.isRestricted())throw conflict("지원할 개발자 프로필을 확인해 주세요.");date(in.availableStartDate());
  var answers=applications.normalizeAnswers(postingService.get(p.id()),in.answers());var scope=new MatchingService.Scope(in.postingRevisionId(),in.workPlan(),in.additionalCosts(),answers);var profileSnapshot=json.valueToTree(profileService.mine());String invitation=old.sourceInvitationId()==null?null:str(old.sourceInvitationId());
  var frozen=new MatchingService.FrozenProposal(in.postingRevisionId(),str(actor.id()),invitation,old.entryRoute(),in.quoteAmountWon(),in.durationDays(),in.availableStartDate(),scope,profileSnapshot);
  rows.applicationRevisionCreate(p.id(),id,p.revisionId(),rows.nextApplicationRevision(id),in.quoteAmountWon(),in.durationDays(),in.availableStartDate(),json.writeValueAsString(scope),json.writeValueAsString(profileSnapshot),hashes.canonical(frozen));long revision=rows.lastId();
  for(var answer:answers)matching.insertAnswer(p.id(),p.revisionId(),revision,MatchingAccess.id(answer.itemId()),answer.state().name(),answer.text());
  if (rows.applicationAdvance(id, head.revisionId(), head.rowVersion(), revision) != 1) throw stale();
  review.invalidate(id);
  review.invalidateProposals(id);
  rows.invalidateRecommendations(p.id());
  audit(actor.id(), "APPLICATION_REVISED", "APPLICATION", id,
      Map.of("oldRevisionId", str(head.revisionId()), "revisionId", str(revision), "postingRevisionId", str(p.revisionId())));
  notifications.applicationRevised(p.ownerId(), id, revision);
  return applications.getApplication(id);
 });}
 public MatchingDtos.Application withdrawApplication(long id,WithdrawApplication in,String key){var actor=access.actor(false);var peek=requiredApplication(id);if(peek.applicantId()!=actor.id())throw ApiException.hidden();access.posting(peek.postingId(),null,false);return commands.run(actor.id(),"APPLICATION_WITHDRAW",key,List.of(id,in),MatchingDtos.Application.class,()->{
  var head=review.lockHead(id);applicationProof(head,in.expectedApplicationVersion(),in.baseApplicationRevisionId());editableApplication(head);
  if(rows.withdraw(id,head.revisionId(),head.rowVersion())!=1)throw stale();review.invalidate(id);review.invalidateProposals(id);rows.invalidateRecommendations(peek.postingId());audit(actor.id(),"APPLICATION_WITHDRAWN","APPLICATION",id,Map.of("revisionId",str(head.revisionId()),"reason",in.reason()));return applications.getApplication(id);
 });}
 public PostingHistory postingHistory(long id,Long cursor,int limit){var actor=access.actor(false);var p=access.posting(id,actor.id(),false);MatchingAccess.page(cursor,limit);var found=rows.postingHistory(id,cursor,limit+1);var items=found.stream().limit(limit).map(r->new PostingRevision(str(r.id()),r.revisionNo(),p.revisionId()==r.id(),r.snapshotHash(),verifiedSnapshot(id,r.id()))).toList();return new PostingHistory(str(id),effective(p),items,found.size()>limit?items.getLast().postingRevisionId():null);}
 public ApplicationHistory applicationHistory(long id, Long revisionId, Long cursor, int limit) {
  applications.getApplication(id);
  MatchingAccess.page(cursor, limit);
  if (revisionId != null && (revisionId <= 0 || cursor != null))
   throw invalid("지원서 버전 번호를 확인해 주세요.");
  var current = matching.application(id);
  var found = rows.applicationHistory(id, revisionId, cursor, limit + 1);
  if (revisionId != null && found.isEmpty()) throw ApiException.hidden();
  var items = found.stream().limit(limit).map(ref -> {
   var a = applications.decodeSnapshot(rows.applicationRevision(id, ref.id()));
   return new ApplicationRevision(a.applicationRevisionId(), ref.revisionNo(), a.postingRevisionId(),
       current.revisionId() == ref.id(), a.quoteAmountWon(), a.durationDays(), a.availableStartDate(),
       a.answers(), a.workPlan(), a.additionalCosts(), a.profileSnapshot(), a.snapshotHash(), a.submittedAt(), a.itemTitles());
  }).toList();
  return new ApplicationHistory(str(id), current.status(), current.entryRoute(),
      current.sourceInvitationId() == null ? null : str(current.sourceInvitationId()), items,
      found.size() > limit ? items.getLast().applicationRevisionId() : null);
 }
 private void mutablePosting(MatchingMapper.Posting p){if(!Set.of("OPEN","EXPIRED","PAUSED","CANCELED").contains(p.status())||rows.activeSelection(p.id())>0||rows.postingWorkspaces(p.id())>0)throw conflict("선정 응답·계약 협의 중에는 공고를 변경할 수 없습니다. 현재 선정 절차를 먼저 확인해 주세요.");}
 private void editableApplication(ReviewMapper.Head h){if(!Set.of("SUBMITTED","RECONFIRM").contains(h.status())||rows.selectedApplication(h.id())>0)throw conflict("제출·재확인 상태에서만 수정·철회할 수 있습니다. 선정 응답 중이면 선정 거절 절차를 이용해 주세요.");}
 private void postingProof(MatchingMapper.Posting p,long version,String revision){VersionGuard.matches(p.rowVersion(),version);pCheck(p,revision);}
 private void pCheck(MatchingMapper.Posting p,String revision){if(p.revisionId()!=MatchingAccess.id(revision))throw stale();}
 private void applicationProof(ReviewMapper.Head a,long version,String revision){VersionGuard.matches(a.rowVersion(),version);if(a.revisionId()!=MatchingAccess.id(revision))throw stale();}
 private MatchingMapper.ApplicationRow requiredApplication(long id){var a=matching.application(id);if(a==null)throw ApiException.hidden();return a;}
 private PostingDtos.Snapshot verifiedSnapshot(long posting,long revision){var r=rows.postingRevision(posting,revision);if(r==null)throw ApiException.hidden();var value=json.readValue(r.publicScopeJson(),PostingDtos.Snapshot.class);if(!value.schemaVersion().equals("posting-public-v1")||!hashes.canonical(value).equals(r.snapshotHash()))throw conflict("공고 원본의 저장 내용을 확인할 수 없습니다.");return value;}
 private long store(long posting,PostingDtos.Snapshot snapshot){rows.postingRevisionCreate(posting,rows.nextPostingRevision(posting),snapshot.title(),snapshot.budgetMode()==DraftDtos.BudgetMode.AMOUNT?"FIXED":"NEGOTIABLE",snapshot.budgetAmountWon(),json.writeValueAsString(snapshot),hashes.canonical(snapshot),snapshot.deadlineMode().name(),snapshot.desiredCompletionDate());long revision=rows.lastId();for(var item:snapshot.items())postings.insertItem(posting,revision,item.itemKey(),item.kind().name(),item.audience().name(),item.title(),item.text(),item.state()==DraftDtos.State.UNDECIDED?"UNDECIDED":"KNOWN",switch(item.state()){case KNOWN->"INCLUDED";case UNDECIDED->"DEFERRED";case EXCLUDED->"EXCLUDED";});return revision;}
 private void advance(MatchingMapper.Posting p,long revision,String status,LocalDateTime deadline){if(rows.postingAdvance(p.id(),p.revisionId(),p.rowVersion(),revision,status,deadline)!=1)throw stale();}
 private void invalidate(long posting){rows.invalidatePostingAi(posting);rows.invalidateInvitations(posting);rows.invalidateOffers(posting);}
 private PostingDtos.Detail postingViewOwned(MatchingMapper.Posting p){var r=postings.owned(p.id(),p.ownerId());return postingService.decodeSnapshot(r);}
 private void audit(long actor,String type,String kind,long id,Object details){rows.audit(actor,UUID.randomUUID().toString(),type,kind,id,json.writeValueAsString(details));}
 private String effective(MatchingMapper.Posting p){return p.status().equals("OPEN")&&!p.recruitDeadline().isAfter(p.dbNow())?"EXPIRED":p.status();}
 private static void date(LocalDate d){if(d!=null&&(d.getYear()<1000||d.getYear()>9999))throw invalid("저장 가능한 날짜를 입력해 주세요.");}
 private static String str(long id){return Long.toString(id);}private static ApiException invalid(String m){return MatchingAccess.invalid(m);}private static ApiException stale(){return new ApiException(409,"STALE_REVISION","공고·지원서 버전이 변경되었습니다. 최신 내용을 확인해 주세요.");}private static ApiException conflict(String m){return new ApiException(409,"STATE_CONFLICT",m);}
}
