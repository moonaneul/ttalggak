package com.ssafy.scope.agreement;
import java.net.URI;import java.time.*;import java.util.*;import com.ssafy.scope.common.*;import com.ssafy.scope.draft.DraftHash;import com.ssafy.scope.matching.MatchingAccess;
import com.ssafy.scope.notification.NotificationService;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.*;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;import static com.ssafy.scope.agreement.DeliveryDtos.*;
@Service @Profile("db") @Transactional(isolation=Isolation.READ_COMMITTED)
public class DeliveryService {
 private final DeliveryMapper rows;private final DeliveryAccess access;private final AgreementMapper agreements;private final ChangeMapper changes;private final ContractDraftMapper contracts;private final IdempotentCommands commands;private final DraftHash hashes;private final JsonMapper json;
 private final NotificationService notifications;
 public DeliveryService(DeliveryMapper rows,DeliveryAccess access,AgreementMapper agreements,ChangeMapper changes,ContractDraftMapper contracts,IdempotentCommands commands,DraftHash hashes,JsonMapper json,NotificationService notifications){this.rows=rows;this.access=access;this.agreements=agreements;this.changes=changes;this.contracts=contracts;this.commands=commands;this.hashes=hashes;this.json=json;this.notifications=notifications;}
 public View create(long space,Create in,String key){var l=access.lockExistingWork(space,"DEVELOPER");return commands.run(l.basis().actor().id(),"DELIVERY_CREATE",key,List.of(space,in),View.class,()->{VersionGuard.matches(l.space().stateEpoch(),in.expectedEpoch());long revision=MatchingAccess.id(in.revisionId());access.currentForExistingWork(l,revision);if(!l.space().phase().equals("DEVELOPING"))throw state("개발 진행 또는 수정 요청 뒤에 납품본을 작성해 주세요.");Long previous=in.previousDeliveryId()==null?null:MatchingAccess.id(in.previousDeliveryId());if(!Objects.equals(previous,rows.current(space)))throw DeliveryAccess.stale();var criteria=agreements.criteria(revision);Set<Long> ids=new HashSet<>();criteria.forEach(c->ids.add(c.id()));var checked=new HashSet<Long>();for(var c:in.checks())if(!ids.contains(MatchingAccess.id(c.criterionId()))||!checked.add(MatchingAccess.id(c.criterionId())))throw invalid("현재 계약의 서로 다른 검수 기준에 자체 확인 결과를 입력해 주세요.");if(!checked.equals(ids))throw invalid("현재 계약의 모든 검수 기준에 자체 확인 결과가 필요합니다.");for(var a:in.artifacts())url(a.url());validateCheckEvidence(in);var fixes=new HashMap<Long,DeliveryMapper.Fix>();DeliveryMapper.Inspection old=null;if(previous!=null){var before=access.delivery(previous);if(before.workspaceId()!=space||before.revisionId()!=revision||!before.status().equals("SUBMITTED"))throw DeliveryAccess.stale();old=rows.forDelivery(previous);if(old!=null){if(!old.status().equals("CHANGES_REQUESTED"))throw state("이미 검수한 납품본은 수정 요청을 거쳐 재납품해 주세요.");for(var f:rows.fixes(old.id())){if(!f.status().equals("WAITING"))throw DeliveryAccess.stale();fixes.put(f.originCriterionId(),f);}}else for(var f:rows.carriedFixes(previous)){if(!f.status().equals("AWAITING_CHECK")||f.baseRevisionId()!=revision)throw DeliveryAccess.stale();fixes.put(f.originCriterionId(),f);}}var corrected=new HashSet<Long>();for(var c:in.corrections()){long criterion=MatchingAccess.id(c.criterionId());var f=fixes.get(criterion);if(!corrected.add(criterion)||f==null||f.id()!=MatchingAccess.id(c.workRequestId())||c.evidenceArtifactIndex()!=null&&c.evidenceArtifactIndex()>=in.artifacts().size())throw invalid("직전 검수의 수정 요청과 새 납품 증빙을 연결해 주세요.");}if(!corrected.equals(fixes.keySet()))throw invalid("직전 검수의 모든 수정 요청에 수정 내용과 확인 결과가 필요합니다.");var latest=rows.latest(space);rows.create(space,revision,l.basis().actor().id(),latest==null?1:latest.deliveryNo()+1,in.releaseRef(),in.notes(),previous);long id=rows.lastId();for(var a:in.artifacts())rows.artifact(space,id,a.label(),a.url());for(var c:in.checks())rows.check(space,revision,id,MatchingAccess.id(c.criterionId()),c.result().name(),c.evidence());var artifacts=rows.artifacts(id);for(var c:in.corrections()){var f=fixes.get(MatchingAccess.id(c.criterionId()));rows.correction(space,revision,id,previous,f.originInspectionId(),f.originCriterionId(),f.id(),c.correctionText(),c.verificationText(),c.evidenceArtifactIndex()==null?null:artifacts.get(c.evidenceArtifactIndex()).id());}audit(l,id,"DELIVERY_DRAFT_CREATED",draftDetails(revision,in.checks(),artifacts));rows.hash(id,hash(rows.find(id)));if(rows.advance(space,l.space().stateEpoch())!=1)throw DeliveryAccess.stale();invalidate(space);return view(access.lock(space,null,false),rows.find(id));});}
 public View get(long id){var d=access.delivery(id);var l=access.lock(d.workspaceId(),null,false);
  if(d.status().equals("DRAFT")&&!ownsDrafts(l))throw ApiException.hidden();
  return view(l,d);
 }
 private void requireConfirmedRevision(long workspace,Long revisionId) {
  if(revisionId==null)return;
  var revision=contracts.revision(workspace,revisionId);
  if(revision==null||!"CONFIRMED".equals(revision.status()))throw ApiException.hidden();
 }
 private boolean ownsDrafts(ContractDraftService.Locked l){return l.basis().actor().id()==l.basis().developerId();}
 public Page list(long space,Long revision,Long cursor,int limit){var l=access.lock(space,null,false);MatchingAccess.page(cursor,limit);requireConfirmedRevision(space,revision);var found=rows.list(space,revision,cursor,limit+1,ownsDrafts(l));var items=found.stream().limit(limit).map(d->view(l,d)).toList();return new Page(items,found.size()>limit?items.getLast().deliveryId():null);}
 public View submit(long id,Proof in,String key){var peek=access.delivery(id);var l=access.lockExistingWork(peek.workspaceId(),"DEVELOPER");return commands.run(l.basis().actor().id(),"DELIVERY_SUBMIT",key,List.of(id,in),View.class,()->{var d=rows.lock(id);proof(l,d,in);if(!l.space().phase().equals("DEVELOPING")||!d.status().equals("DRAFT"))throw state("현재 납품 초안만 제출할 수 있습니다.");if(rows.submit(id,d.basisHash())!=1||rows.activate(d.workspaceId(),d.revisionId(),id,l.space().stateEpoch())!=1)throw DeliveryAccess.stale();for(var c:rows.corrections(id))rows.awaiting(c.originInspectionId());invalidate(d.workspaceId());audit(l,id,"DELIVERY_SUBMITTED",Map.of("deliveryHash",d.basisHash()));return view(access.lock(d.workspaceId(),null,false),rows.find(id));});}
 public Inspection requestReview(long id, Proof in, String key) {
     var peek = access.delivery(id);
     var locked = access.lockExistingWork(peek.workspaceId(), "DEVELOPER");
     return commands.run(locked.basis().actor().id(), "DELIVERY_REQUEST_REVIEW", key, List.of(id, in), Inspection.class, () -> {
         var delivery = rows.lock(id);
         proof(locked, delivery, in);
         if (!delivery.status().equals("SUBMITTED") || !locked.space().phase().equals("DEVELOPING") || rows.forDelivery(id) != null)
             throw state("새로 제출한 납품본으로 검수를 요청해 주세요.");
         var check = reviewRequestBlock(agreements.criteria(delivery.revisionId()), rows.checks(id),
                 rows.artifacts(id));
         if (check != null) throw new ApiException(409, "REVIEW_NOT_READY", check);
         long workspace = delivery.workspaceId();
         long client = locked.basis().clientId();
         rows.inspectionCreate(workspace, delivery.revisionId(), id, client, rows.nextAttempt(workspace));
         long inspection = rows.lastId();
         rows.requestedReview(id);
         if (rows.phase(workspace, delivery.revisionId(), id, locked.space().stateEpoch(), "REVIEWING", deadline(delivery)) != 1)
             throw DeliveryAccess.stale();
         invalidate(workspace);
         audit(locked, id, "DELIVERY_REVIEW_REQUESTED", Map.of("inspectionId", inspection));
         notifications.inspectionRequested(client, inspection, workspace);
         return inspectionView(access.lock(workspace, null, false), rows.inspection(inspection));
     });
 }
 public View confirmAccess(long id,Proof in,String key){var peek=access.delivery(id);var l=access.lockExistingWork(peek.workspaceId(),"CLIENT");return commands.run(l.basis().actor().id(),"DELIVERY_ACCESS_CONFIRMED",key,List.of(id,in),View.class,()->{var d=rows.lock(id);proof(l,d,in);if(!d.status().equals("SUBMITTED")||!Set.of("DEVELOPING","REVIEWING").contains(l.space().phase()))throw DeliveryAccess.stale();if(d.accessConfirmedAt()!=null)throw state("이미 접근 확인을 기록했습니다.");rows.confirmAccess(id);var updated=rows.find(id);if(rows.phase(d.workspaceId(),d.revisionId(),id,l.space().stateEpoch(),l.space().phase(),rows.forDelivery(id)==null?null:deadline(updated))!=1)throw DeliveryAccess.stale();rows.invalidate(d.workspaceId());return view(access.lock(d.workspaceId(),null,false),updated);});}
 void proof(ContractDraftService.Locked l,DeliveryMapper.Row d,Proof in){VersionGuard.matches(l.space().stateEpoch(),in.expectedEpoch());if(!in.revisionId().equals(str(d.revisionId()))||!access.deliveryCurrentForExistingWork(l,d)||!Objects.equals(in.expectedDeliveryHash(),d.basisHash()))throw DeliveryAccess.stale();integrity(d);}
 void integrity(DeliveryMapper.Row d){if(d.basisHash()==null||!d.basisHash().equals(hash(d)))throw new ApiException(409,"DELIVERY_BASIS_INVALID","납품본의 저장 내용과 증빙을 확인할 수 없습니다.");}
 String hash(DeliveryMapper.Row d){var content=new LinkedHashMap<String,Object>();content.put("workspaceId",d.workspaceId());content.put("revisionId",d.revisionId());content.put("deliveryNo",d.deliveryNo());content.put("releaseRef",d.releaseRef());content.put("notes",d.notes());content.put("previousDeliveryId",d.previousDeliveryId());content.put("artifacts",rows.artifacts(d.id()));content.put("checks",rows.checks(d.id()));content.put("corrections",rows.corrections(d.id()));var details=checkDetails(d);if(!details.isEmpty())content.put("checkDetails",details);return hashes.canonical(content);}
 public Inspection inspection(long id){var i=access.inspection(id);var l=access.lock(i.workspaceId(),null,false);return inspectionView(l,rows.inspection(id));}
 public History history(long space,Long revision,Long cursor,int limit){var l=access.lock(space,null,false);MatchingAccess.page(cursor,limit);requireConfirmedRevision(space,revision);var all=rows.inspections(space,revision,cursor,limit+1);var items=all.stream().limit(limit).map(i->inspectionView(l,i)).toList();return new History(items,all.size()>limit?items.getLast().inspectionId():null);}
 Inspection inspectionView(ContractDraftService.Locked l,DeliveryMapper.Inspection i){var observations=new HashMap<Long,DeliveryMapper.Observation>();rows.observations(i.id()).forEach(o->observations.put(o.criterionId(),o));var checks=new HashMap<Long,DeliveryMapper.Check>();rows.checks(i.deliveryId()).forEach(c->checks.put(c.criterionId(),c));var names=new HashMap<Long,String>();contracts.items(i.workspaceId(),i.revisionId()).forEach(r->names.put(r.requirementId(),r.name()));var criteria=agreements.criteria(i.revisionId()).stream().map(c->{var o=observations.get(c.id());var self=checks.get(c.id());return new CriterionView(str(c.id()),str(c.requirementId()),names.get(c.requirementId()),c.inspectorType(),c.method(),c.expectedResult(),json.readTree(c.environmentJson()).path("note").asText(),c.isRequired(),o==null?"UNCHECKED":o.result(),o==null?"":o.actualResult(),o==null?0:o.sequenceNo(),o==null||o.evidenceJson()==null?List.of():json.readTree(o.evidenceJson()).valueStream().map(JsonNode::asText).toList(),self==null?"NOT_RUN":self.result(),self==null?"":self.evidence());}).toList();
  var delivery = rows.find(i.deliveryId());
  var timing = reviewTiming(delivery);
  var helps = rows.helps(i.id());
  var block = i.status().equals("OPEN") ? InspectionService.acceptanceBlock(
          delivery, agreements.criteria(i.revisionId()), observations,
          InspectionService.unresolvedHelp(rows, helps, observations)) : null;
  return new Inspection(str(i.id()),str(i.workspaceId()),str(i.revisionId()),str(i.deliveryId()),i.attemptNo(),i.status(),i.rowVersion(),l.space().stateEpoch(),access.inspectionCurrentForExistingWork(l,i),reviewDeadline(timing),view(l,delivery),criteria,rows.fixes(i.id()).stream().map(f->str(f.id())).toList(),helps.stream().map(h->str(h.id())).toList(),rows.fixes(i.id()).stream().map(f->new FixView(str(f.id()),str(f.originCriterionId()),f.originObservedSequence(),f.status())).toList(), timing, block);
 }
 View view(ContractDraftService.Locked l,DeliveryMapper.Row d){return new View(str(d.id()),str(d.workspaceId()),str(d.revisionId()),d.deliveryNo(),d.status(),d.previousDeliveryId()==null?null:str(d.previousDeliveryId()),d.releaseRef(),d.notes(),d.basisHash(),d.evidenceEpoch(),l.space().stateEpoch(),access.deliveryCurrentForExistingWork(l,d),time(d.submittedAt()),time(d.accessConfirmedAt()),rows.artifacts(d.id()).stream().map(a->new ArtifactView(str(a.id()),a.label(),a.url())).toList(),checkViews(d),rows.corrections(d.id()).stream().map(c->new CorrectionView(str(c.id()),str(c.criterionId()),str(c.workRequestId()),str(c.previousDeliveryId()),str(c.originInspectionId()),c.observedSequence(),c.observedProblem(),c.correctionText(),c.verificationText(),c.artifactId()==null?null:str(c.artifactId()))).toList());}
 private void validateCheckEvidence(Create in) {
  for (var check : in.checks()) {
   var verification=check.verification();
   if(verification==null)continue;
   var indices=verification.evidenceArtifactIndices();
   if(new HashSet<>(indices).size()!=indices.size() || indices.stream().anyMatch(i->i>=in.artifacts().size()))
    throw invalid("자체 확인 항목에 현재 납품본의 서로 다른 증빙을 연결해 주세요.");
  }
 }
 private Map<String,Object> draftDetails(long revision,List<Check> checks,List<DeliveryMapper.Artifact> artifacts) {
  var details=new LinkedHashMap<String,CheckVerificationView>();
  for(var check:checks) {
   var verification=check.verification();
   if(verification!=null) details.put(check.criterionId(),new CheckVerificationView(
       verification.testEnvironment(),verification.testInput(),
       verification.evidenceArtifactIndices().stream().map(i->str(artifacts.get(i).id())).toList()));
  }
  var event=new LinkedHashMap<String,Object>();
  event.put("revisionId",revision);
  if(!details.isEmpty())event.put("checkDetails",details);
  return event;
 }
 private JsonNode checkDetails(DeliveryMapper.Row d) {
  String value=rows.checkDetails(d.workspaceId(),d.submittedBy(),d.id());
  if(value==null)return json.createObjectNode();
  var details=json.readTree(value);
  if(!details.isObject())throw new ApiException(409,"DELIVERY_BASIS_INVALID","납품본의 자체 확인 증빙을 확인할 수 없습니다.");
  return details;
 }
 private List<CheckView> checkViews(DeliveryMapper.Row d) {
  var details=checkDetails(d);
  return rows.checks(d.id()).stream().map(check->{
   String criterionId=str(check.criterionId());
   var verification=details.get(criterionId);
   return new CheckView(criterionId,check.result(),check.evidence(),
       verification==null?null:json.convertValue(verification,CheckVerificationView.class));
  }).toList();
 }
 static String reviewRequestBlock(List<AgreementMapper.Criterion> criteria, List<DeliveryMapper.Check> checks,
                                  List<DeliveryMapper.Artifact> artifacts) {
  if (artifacts.isEmpty()) return "납품 증빙을 등록한 뒤 검수를 요청해 주세요.";
  var passed = new HashSet<Long>();
  for (var check : checks) {
   if ("PASS".equals(check.result()) && check.evidence() != null && !check.evidence().isBlank()) {
    passed.add(check.criterionId());
   }
  }
  if (criteria.stream().noneMatch(AgreementMapper.Criterion::isRequired)
          || criteria.stream().anyMatch(c -> c.isRequired() && !passed.contains(c.id()))) {
   return "필수 항목의 자체 확인을 모두 정상으로 기록한 납품본으로 검수를 요청해 주세요.";
  }
  return null;
 }
 private LocalDateTime deadline(DeliveryMapper.Row delivery) {
  var result = reviewDeadline(reviewTiming(delivery));
  return result == null ? null : result.toLocalDateTime();
 }
 private ReviewTiming reviewTiming(DeliveryMapper.Row delivery) {
  var terms = agreements.terms(delivery.revisionId());
  boolean recheck = !rows.corrections(delivery.id()).isEmpty();
  if (!recheck && delivery.previousDeliveryId() != null) {
   var previous = rows.forDelivery(delivery.previousDeliveryId());
   recheck = previous != null && previous.status().equals("CHANGES_REQUESTED");
  }
  var startsAt = switch (terms.reviewStartRule()) {
   case "ACCESS_CONFIRMED" -> time(delivery.accessConfirmedAt());
   case "EXPLICIT_DATE" -> terms.explicitReviewDate().atStartOfDay(ZoneId.of("Asia/Seoul"))
       .withZoneSameInstant(ZoneOffset.UTC).toOffsetDateTime();
   default -> time(delivery.submittedAt());
  };
  return new ReviewTiming(terms.reviewStartRule(), startsAt, recheck ? terms.recheckDays() : terms.reviewDays(), recheck);
 }
 private OffsetDateTime reviewDeadline(ReviewTiming timing) {
  if (timing.startsAt() == null) return null;
  try {
   var result = timing.startsAt().plusDays(timing.durationDays());
   if (result.getYear() > 9999) throw invalid("검수 기한의 날짜 범위를 확인해 주세요.");
   return result;
  } catch (DateTimeException ex) {
   throw invalid("검수 기한의 날짜 범위를 확인해 주세요.");
  }
 }
 void invalidate(long space){rows.invalidate(space);changes.staleSpace(space);changes.staleAiSpace(space);}
 void audit(ContractDraftService.Locked l,long delivery,String type,Object details){rows.audit(l.basis().actor().id(),l.space().id(),UUID.randomUUID().toString(),type,delivery,json.writeValueAsString(details));}
 static OffsetDateTime time(LocalDateTime t){return t==null?null:t.atOffset(ZoneOffset.UTC);}static String str(long id){return Long.toString(id);}static ApiException state(String m){return new ApiException(409,"STATE_CONFLICT",m);}static ApiException invalid(String m){return MatchingAccess.invalid(m);}
 static void url(String text){try{URI u=URI.create(text);if(!Set.of("https","http").contains(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null)throw new IllegalArgumentException();}catch(RuntimeException ex){throw invalid("계정 정보가 포함되지 않은 http/https 증빙 링크를 입력해 주세요.");}}
}
