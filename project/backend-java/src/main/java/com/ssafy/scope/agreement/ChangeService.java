package com.ssafy.scope.agreement;
import java.time.*;import java.util.*;import com.ssafy.scope.common.*;import com.ssafy.scope.draft.DraftHash;import com.ssafy.scope.matching.MatchingAccess;
import com.ssafy.scope.notification.NotificationService;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.*;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.agreement.ChangeDtos.*;
@Service @Profile("db") @Transactional(isolation=Isolation.READ_COMMITTED)
public class ChangeService {
 private final ChangeMapper changes;private final ChangeAccess access;private final ContractDraftMapper rows;private final AgreementMapper agreements;private final AgreementService contracts;private final ChangeAnalysisService analyses;private final IdempotentCommands commands;private final DraftHash hashes;private final JsonMapper json;
 private final NotificationService notifications;
 private final DeliveryAccess existingWork;
 private static final Set<String> ACTIVE_PHASES = Set.of("DEVELOPING", "REVIEWING", "REVIEW_ACCEPTED");
 private static final Set<String> DISCUSSION = Set.of("WAITING", "DISCUSSING");
 public ChangeService(ChangeMapper changes,ChangeAccess access,ContractDraftMapper rows,AgreementMapper agreements,AgreementService contracts,ChangeAnalysisService analyses,IdempotentCommands commands,DraftHash hashes,JsonMapper json,NotificationService notifications,DeliveryAccess existingWork){this.changes=changes;this.access=access;this.rows=rows;this.agreements=agreements;this.contracts=contracts;this.analyses=analyses;this.commands=commands;this.hashes=hashes;this.json=json;this.notifications=notifications;this.existingWork=existingWork;}
 public WorkRequest create(long space, RequestInput in, String key) {
     var locked = access.lock(space, "CLIENT", true);
     long actor = locked.basis().actor().id();
     return commands.run(actor, "WORK_REQUEST_CREATE", key, List.of(space, in), WorkRequest.class, () -> {
         VersionGuard.matches(locked.space().stateEpoch(), in.expectedEpoch());
         long baseRevision = MatchingAccess.id(in.baseRevisionId());
         var current = access.current(locked, baseRevision);
         date(in.desiredBy());
         targets(current.agreement(), in.targetRequirementIds());
         changes.create(space, baseRevision, actor, in.description(), in.desiredBy());
         long id = changes.lastId();
         saveTargets(space, id, in.targetRequirementIds());
         notifications.workRequestReceived(locked.basis().developerId(), id, space);
         return view(locked, changes.request(id));
     });
 }
 public WorkRequest get(long id){var r=access.request(id);return view(access.lock(r.workspaceId(),null,false),r);}
 public RequestPage list(long space,Long cursor,int limit){var l=access.lock(space,null,false);MatchingAccess.page(cursor,limit);var found=changes.requests(space,cursor,limit+1);var list=found.stream().limit(limit).map(r->view(l,r)).toList();return new RequestPage(list,found.size()>limit?list.getLast().workRequestId():null);}

 public WorkRequest classify(long id, Classification input, String key) {
     var source = access.request(id);
     var locked = existingWork.lockExistingWork(source.workspaceId(), null);
     return commands.run(locked.basis().actor().id(), "WORK_REQUEST_CLASSIFY", key, List.of(id, input), WorkRequest.class, () -> {
         var request = editableWorkflow(locked, id, input.expectedVersion(), input.expectedEpoch());
         if (!DISCUSSION.contains(request.status())) throw conflict("등록 또는 협의 중인 요청만 유형을 바꿀 수 있습니다.");
         String kind = input.kind().name();
         if (kind.equals(request.kind())) return view(locked, request);
         if (changes.classify(id, request.rowVersion(), kind) != 1) throw ChangeAccess.stale();
         invalidate(id);
         recordEvent(locked, id, "CLASSIFIED", Map.of("previousKind", request.kind(), "kind", kind));
         return view(locked, changes.request(id));
     });
 }

 public WorkRequest correction(long id, CorrectionCommand input, String key) {
     var source = access.request(id);
     boolean submitting = input.action() == CorrectionAction.SUBMIT_RESULT;
     String actorRole = switch (input.action()) {
         case START_WORK, SUBMIT_RESULT -> "DEVELOPER";
         case CONFIRM, REQUEST_REWORK -> "CLIENT";
     };
     var locked = existingWork.lockExistingWork(source.workspaceId(), actorRole);
     return commands.run(locked.basis().actor().id(), "WORK_REQUEST_CORRECTION", key, List.of(id, input), WorkRequest.class, () -> {
         var request = editableWorkflow(locked, id, input.expectedVersion(), input.expectedEpoch());
         boolean allowed = switch (input.action()) {
             case START_WORK -> DISCUSSION.contains(request.status());
             case SUBMIT_RESULT -> DISCUSSION.contains(request.status()) || "IN_PROGRESS".equals(request.status());
             case CONFIRM, REQUEST_REWORK -> "AWAITING_CHECK".equals(request.status());
         };
         if (!"CORRECTION".equals(request.kind()) || !allowed)
             throw conflict("현재 보완 요청에서 처리할 수 있는 작업을 확인해 주세요.");
         String note = input.note() == null ? "" : input.note().strip();
         if ((submitting || input.action() == CorrectionAction.REQUEST_REWORK) && note.isEmpty())
             throw invalid("보완 결과 또는 추가 보완 내용을 입력해 주세요.");
         String url = input.evidenceUrl() == null ? "" : input.evidenceUrl().strip();
         if (!url.isEmpty()) {
             if (!submitting) throw invalid("증빙 링크는 보완 결과에만 연결할 수 있습니다.");
             DeliveryService.url(url);
         }
         String next = switch (input.action()) {
             case START_WORK -> "IN_PROGRESS";
             case SUBMIT_RESULT -> "AWAITING_CHECK";
             case CONFIRM -> "DONE";
             case REQUEST_REWORK -> "DISCUSSING";
         };
         if (changes.correction(id, request.rowVersion(), request.status(), next) != 1) throw ChangeAccess.stale();
         invalidate(id);
         recordEvent(locked, id, input.action().name(), Map.of("note", note, "evidenceUrl", url));
         return view(locked, changes.request(id));
     });
 }

 public RequestEvents events(long id, Long cursor, int limit) {
     var request = access.request(id);
     access.lock(request.workspaceId(), null, false);
     MatchingAccess.page(cursor, limit);
     var found = changes.events(request.workspaceId(), id, cursor, limit + 1);
     var items = found.stream().limit(limit).map(event -> new RequestEvent(str(event.id()), event.eventType(),
             str(event.actorId()), event.createdAt().atOffset(ZoneOffset.UTC), json.readTree(event.detailsJson()))).toList();
     return new RequestEvents(items, found.size() > limit ? items.getLast().id() : null);
 }

 private ChangeMapper.Request editableWorkflow(ContractDraftService.Locked locked, long id, long version, long epoch) {
     if (!ACTIVE_PHASES.contains(locked.space().phase())) throw conflict("진행 중인 프로젝트의 요청만 처리할 수 있습니다.");
     VersionGuard.matches(locked.space().stateEpoch(), epoch);
     var request = changes.lockRequest(id);
     if (request == null || request.workspaceId() != locked.space().id()) throw ApiException.hidden();
     VersionGuard.matches(request.rowVersion(), version);
     if (request.originInspectionId() != null) throw conflict("검수 수정 요청은 납품·재검수 흐름에서 처리해 주세요.");
     existingWork.currentForExistingWork(locked, request.baseRevisionId());
     return request;
 }

 private void recordEvent(ContractDraftService.Locked locked, long id, String type, Object detail) {
     changes.event(locked.basis().actor().id(), locked.space().id(), UUID.randomUUID().toString(), type, id, json.writeValueAsString(detail));
 }
 public WorkRequest edit(long id,EditRequest in,String key){var r=access.request(id);var l=access.lock(r.workspaceId(),"CLIENT",true);return commands.run(l.basis().actor().id(),"WORK_REQUEST_EDIT",key,List.of(id,in),WorkRequest.class,()->{rerequester(l,r);if(changes.inspectionCorrection(id)>0)throw conflict("검수 수정 요청은 납품·재검수 흐름에서 처리해 주세요.");var current=changes.lockRequest(id);access.require(l,current,in.expectedVersion(),in.expectedEpoch(),in.baseRevisionId());date(in.desiredBy());targets(access.current(l,current.baseRevisionId()).agreement(),in.targetRequirementIds());if(changes.edit(id,in.expectedVersion(),in.description(),in.desiredBy())!=1)throw ChangeAccess.stale();changes.clearTargets(id);saveTargets(r.workspaceId(),id,in.targetRequirementIds());invalidate(id);return view(l,changes.request(id));});}
 public WorkRequest cancel(long id,Cancel in,String key){var r=access.request(id);var l=access.lock(r.workspaceId(),"CLIENT",false);
  if(!ACTIVE_PHASES.contains(l.space().phase()))throw conflict("종료된 프로젝트의 요청은 취소할 수 없습니다.");
  return commands.run(l.basis().actor().id(),"WORK_REQUEST_CANCEL",key,List.of(id,in),WorkRequest.class,()->{rerequester(l,r);if(changes.inspectionCorrection(id)>0)throw conflict("검수 수정 요청은 납품·재검수 흐름에서 처리해 주세요.");if(changes.cancel(id,in.expectedVersion())!=1)throw ChangeAccess.stale();invalidate(id);return view(l,changes.request(id));});}
 private void invalidate(long request){changes.staleAiRequest(request);changes.staleRequest(request);}
 private void rerequester(ContractDraftService.Locked l,ChangeMapper.Request r){if(l.basis().actor().id()!=r.requesterId())throw ApiException.hidden();}
 private void targets(AgreementDtos.Confirmed a,List<String> ids){var allowed=new HashSet<String>();a.contract().path("items").forEach(i->allowed.add(i.path("requirementId").asText()));if(new HashSet<>(ids).size()!=ids.size()||!allowed.containsAll(ids))throw invalid("현재 확정 계약의 항목을 중복 없이 선택해 주세요.");}
 private void saveTargets(long space,long request,List<String> ids){for(String id:ids)changes.target(space,request,MatchingAccess.id(id));}
 private WorkRequest view(ContractDraftService.Locked l,ChangeMapper.Request r){return new WorkRequest(str(r.id()),str(r.workspaceId()),str(r.baseRevisionId()),str(r.requesterId()),r.kind(),r.status(),r.description(),r.desiredBy(),r.rowVersion(),l.space().stateEpoch(),access.basisCurrent(l,r),changes.targets(r.id()).stream().map(String::valueOf).toList(),r.originInspectionId()==null?null:str(r.originInspectionId()));}
 public AgreementDtos.View draft(long request,DraftInput in,String key){var r=access.request(request);var l=access.lock(r.workspaceId(),null,true);return commands.run(l.basis().actor().id(),"CHANGE_DRAFT_CREATE",key,List.of(request,in),AgreementDtos.View.class,()->{if(changes.inspectionCorrection(request)>0)throw conflict("검수 수정은 기존 계약의 재납품으로 처리합니다. 추가 비용을 붙이지 않습니다.");var current=changes.lockRequest(request);access.require(l,current,in.expectedRequestVersion(),in.expectedEpoch(),in.baseRevisionId());if(!Set.of("UNKNOWN","CHANGE").contains(current.kind()))throw conflict("업무 요청의 유형에 맞게 처리해 주세요.");var confirmed=access.current(l,current.baseRevisionId()).agreement();var counter=counterBasis(l,current,in);if(in.aiRunId()!=null)analyses.requireResult(MatchingAccess.id(in.aiRunId()),request);if(in.requestKind()==RequestKind.CORRECTION&&(in.amountDeltaWon()!=0||in.patches().stream().anyMatch(p->p.requirementId()==null)))throw invalid("기존 계약의 오류 수정에는 추가 비용이나 새 계약 항목을 붙일 수 없습니다.");long amount=Math.addExact(confirmed.contract().path("amountWon").asLong(),in.amountDeltaWon());long duration=(long)confirmed.contract().path("durationDays").asInt()+in.durationDeltaDays();if(amount<=0||amount>999999999999999L||duration<=0||duration>Integer.MAX_VALUE)throw invalid("변경 후 금액·기간이 저장 범위를 벗어났습니다.");
  long base=current.baseRevisionId();var baseRow=rows.revision(r.workspaceId(),base);var original=rows.items(r.workspaceId(),base);var allowed=new HashMap<Long,ContractDraftMapper.ItemRow>();original.forEach(i->allowed.put(i.requirementId(),i));var patchMap=new HashMap<Long,Patch>();int newCount=0;for(var p:in.patches()){if(p.scopeType()==ContractDraftDtos.Scope.DEFERRED||p.scopeType()==ContractDraftDtos.Scope.INCLUDED&&p.criteria().isEmpty()||p.scopeType()==ContractDraftDtos.Scope.EXCLUDED&&!p.criteria().isEmpty())throw invalid("포함 항목은 검수 기준이 필요하고 제외 항목은 검수 기준을 비워 주세요.");if(p.requirementId()==null)newCount++;else{long id=MatchingAccess.id(p.requirementId());if(!allowed.containsKey(id)||patchMap.put(id,p)!=null)throw invalid("기존 확정 항목은 중복 없이 지정해 주세요.");}}if(original.size()+newCount>100)throw invalid("계약 항목 수가 연동 한도를 넘었습니다.");
  var terms=json.readTree(baseRow.termsJson()).deepCopy();var meta=new LinkedHashMap<String,Object>();meta.put("workRequestId",str(request));meta.put("requestVersion",current.rowVersion());meta.put("requestHash",requestHash(current));meta.put("baseRevisionId",str(base));meta.put("baseSnapshotHash",confirmed.snapshotHash());meta.put("baseAmountWon",confirmed.contract().path("amountWon").asLong());meta.put("baseDurationDays",confirmed.contract().path("durationDays").asInt());meta.put("amountDeltaWon",in.amountDeltaWon());meta.put("durationDeltaDays",in.durationDeltaDays());meta.put("requestKind",in.requestKind().name());meta.put("classificationReason",in.classificationReason());meta.put("aiRunId",in.aiRunId());if(counter!=null)meta.put("counterProposalId",str(counter.id()));((tools.jackson.databind.node.ObjectNode)terms).set("change",json.valueToTree(meta));if(in.conditions()!=null)((tools.jackson.databind.node.ObjectNode)terms).set("supplement",supplement(in.conditions()));
  int number=rows.latest(r.workspaceId()).revisionNo()+1;changes.candidate(r.workspaceId(),number,base,amount,(int)duration,json.writeValueAsString(terms));long revision=changes.lastId();for(var item:original){var patch=patchMap.get(item.requirementId());String text=patch==null?item.description():patch.text();String title=patch==null?item.name():patch.title();String kind=patch==null?item.kind():patch.kind().name();String scope=patch==null?item.scopeType():patch.scopeType().name();rows.item(r.workspaceId(),revision,item.requirementId(),title,text,kind,scope,item.detailsJson());rows.origin(r.workspaceId(),revision,item.requirementId(),item.postingItemId(),item.threadId(),item.replyId(),l.basis().actor().id(),text);if(patch==null){for(var c:agreements.criteria(base))if(c.requirementId()==item.requirementId())addCriterion(r.workspaceId(),revision,item.requirementId(),c.inspectorType(),c.method(),c.expectedResult(),c.environmentJson());}else for(var c:patch.criteria())addCriterion(r.workspaceId(),revision,item.requirementId(),c.inspectorType().name(),c.method(),c.expectedResult(),json.writeValueAsString(Map.of("note",c.environmentNote())));}
  for(var p:in.patches())if(p.requirementId()==null){rows.requirement(r.workspaceId(),"CH_"+UUID.randomUUID());long requirement=rows.lastId();rows.item(r.workspaceId(),revision,requirement,p.title(),p.text(),p.kind().name(),p.scopeType().name(),json.writeValueAsString(Map.of("changeWorkRequestId",str(request),"requestVersion",current.rowVersion())));rows.origin(r.workspaceId(),revision,requirement,null,null,null,l.basis().actor().id(),p.text());for(var c:p.criteria())addCriterion(r.workspaceId(),revision,requirement,c.inspectorType().name(),c.method(),c.expectedResult(),json.writeValueAsString(Map.of("note",c.environmentNote())));}
  if(agreements.criteria(revision).size()>150||rows.items(r.workspaceId(),revision).stream().noneMatch(i->i.scopeType().equals("INCLUDED")))throw invalid("포함 항목과 검수 기준의 수를 확인해 주세요.");schedule(revision,base,in.conditions(),(int)duration);var supplement=terms.path("supplement");LocalDate paymentDate=in.conditions()==null?agreements.payments(base).getFirst().dueDate():in.conditions().paymentDueDate();agreements.payment(r.workspaceId(),revision,amount,supplement.path("paymentClause").asText(),paymentDate);String hash=hashes.canonical(contracts.snapshot(l,rows.revision(r.workspaceId(),revision)));agreements.setHash(revision,hash);changes.staleSpace(r.workspaceId());changes.staleAiSpace(r.workspaceId());changes.discussing(request);if(changes.advance(r.workspaceId(),l.space().stateEpoch())!=1)throw ChangeAccess.stale();long proposer=l.basis().actor().id();long responder=proposer==l.basis().clientId()?l.basis().developerId():l.basis().clientId();changes.proposalCreate(r.workspaceId(),revision,base,request,proposer,responder);long proposal=changes.lastId();audit(l,revision,"CHANGE_DRAFT_CREATED",meta);return proposalView(access.lock(r.workspaceId(),null,false),changes.proposal(proposal),false);});}
 // A client may propose an alternative only after rejecting the other party's current-basis offer.
 private ChangeMapper.Proposal counterBasis(ContractDraftService.Locked l,ChangeMapper.Request request,DraftInput input) {
  long actor=l.basis().actor().id();
  if(input.counterProposalId()==null) {
   if(actor==l.basis().clientId())throw new ApiException(403,"ACTION_NOT_ALLOWED","거절한 개발자 개정안을 기준으로 수정안을 제안해 주세요.");
   return null;
  }
  var source=changes.proposal(MatchingAccess.id(input.counterProposalId()));
  if(source==null || source.workspaceId()!=request.workspaceId() || source.workRequestId()!=request.id()
          || source.baseRevisionId()!=request.baseRevisionId() || source.responderId()!=actor)
   throw ApiException.hidden();
  if(!"REJECTED".equals(source.status()) || source.snapshotHash()==null)throw conflict("거절한 개정안만 수정 제안의 기준으로 사용할 수 있습니다.");
  var revision=rows.revision(source.workspaceId(),source.candidateRevisionId());
  if(revision==null || !source.snapshotHash().equals(revision.snapshotHash()))throw ChangeAccess.stale();
  var metadata=json.readTree(revision.termsJson()).path("change");
  if(metadata.path("requestVersion").asLong(-1)!=request.rowVersion() || !metadata.path("requestHash").asText().equals(requestHash(request)))
   throw ChangeAccess.stale();
  var latest=changes.latestProposal(request.id());
  if(latest==null)throw ChangeAccess.stale();
  if(latest.id()!=source.id()) {
   var latestRevision=rows.revision(latest.workspaceId(),latest.candidateRevisionId());
   if(latest.proposerId()!=actor || !Set.of("DRAFT","STALE","REJECTED","WITHDRAWN").contains(latest.status())
           || latestRevision==null || !json.readTree(latestRevision.termsJson()).path("change").path("counterProposalId").asText().equals(str(source.id())))
    throw ChangeAccess.stale();
  }
  return source;
 }
 private void addCriterion(long space,long revision,long requirement,String inspector,String method,String expected,String environment){agreements.criterion(space,revision,requirement,"CR_"+UUID.randomUUID(),inspector,method,expected,environment);}
 private JsonNode supplement(Conditions c){return json.valueToTree(Map.of("paymentClause",c.paymentClause(),"additionalCosts",c.additionalCosts(),"sourceCodeClause",c.sourceCodeClause(),"defectSupportClause",c.defectSupportClause(),"cancellationClause",c.cancellationClause()));}
 private void schedule(long revision,long base,Conditions c,int duration){var t=agreements.terms(base);String tax=c==null?t.taxType():c.taxType().name(),mode=c==null?t.startMode():c.startMode().name(),rule=c==null?t.reviewStartRule():c.reviewStartRule().name();LocalDate start=c==null?t.startDate():c.startDate(),due=null,explicit=c==null?t.explicitReviewDate():c.explicitReviewDate();if(mode.equals("FIXED_DATE")){if(start==null)throw invalid("확정 착수일을 입력해 주세요.");date(start);try{due=start.plusDays(duration);date(due);}catch(DateTimeException ex){throw invalid("변경 후 완료일의 날짜 범위를 확인해 주세요.");}}else if(start!=null)throw invalid("협의 착수 방식의 날짜는 비워 주세요.");if(rule.equals("EXPLICIT_DATE")){if(explicit==null)throw invalid("검수 지정일이 필요합니다.");date(explicit);}else if(explicit!=null)throw invalid("검수 지정일 방식만 날짜를 입력해 주세요.");if(c!=null)date(c.paymentDueDate());agreements.supplement(revision,tax,mode,start,due,c==null?t.reviewDays():c.reviewDays(),c==null?t.recheckDays():c.recheckDays(),rule,explicit);}
 String requestHash(ChangeMapper.Request r){return ChangeInputBuilder.hash(r,changes,hashes);}

 public boolean handles(long id){return "CHANGE".equals(changes.proposalKind(id));}
 public AgreementDtos.View getProposal(long id){var p=proposal(id);var l=access.lock(p.workspaceId(),null,false);var locked=changes.lockProposal(id);if(locked.snapshotHash()==null&&locked.proposerId()!=l.basis().actor().id())throw ApiException.hidden();return proposalView(l,locked,true);}
 public AgreementDtos.View submit(long id,AgreementDtos.Submit in,String key){var p=proposal(id);var l=access.lock(p.workspaceId(),null,true);if(p.proposerId()!=l.basis().actor().id())throw ApiException.hidden();return commands.run(l.basis().actor().id(),"CHANGE_SUBMIT",key,List.of(id,in),AgreementDtos.View.class,()->{var current=changes.lockProposal(id);VersionGuard.matches(l.space().stateEpoch(),in.expectedEpoch());var r=rows.revision(p.workspaceId(),p.candidateRevisionId());if(!current.status().equals("DRAFT")||!str(r.id()).equals(in.expectedCandidateRevisionId())||!r.status().equals("DRAFT")||rows.latest(p.workspaceId()).id()!=r.id())throw conflict("최신 변경 초안을 확인해 주세요.");VersionGuard.matches(r.rowVersion(),in.expectedCandidateRowVersion());fresh(l,current,r);String hash=hashes.canonical(contracts.snapshot(l,r));if(!hash.equals(r.snapshotHash())||!hash.equals(in.expectedPreviewHash()))throw ChangeAccess.stale();LocalDateTime expires=in.expiresAt().withOffsetSameInstant(ZoneOffset.UTC).toLocalDateTime();if(expires.getYear()>9999||!expires.isAfter(l.basis().dbNow()))throw invalid("미래의 변경 동의 기한을 입력해 주세요.");if(agreements.freeze(r.id(),r.rowVersion())!=1||agreements.submit(id,hash,l.space().stateEpoch()+1,expires)!=1||changes.advance(p.workspaceId(),l.space().stateEpoch())!=1)throw ChangeAccess.stale();agreements.decide(p.workspaceId(),id,l.basis().actor().id(),"SUBMIT",hash);changes.staleAiSpace(p.workspaceId());audit(l,r.id(),"CHANGE_SUBMITTED",Map.of("proposalId",id,"snapshotHash",hash));
  notifications.changeProposalSubmitted(current.responderId(), id, p.workspaceId());
  return proposalView(access.lock(p.workspaceId(),null,false),changes.proposal(id),false);});}
 public AgreementDtos.View decide(long id, AgreementDtos.Decision in, String action, String key) {
     var proposal = proposal(id);
     long workspace = proposal.workspaceId();
     var locked = access.lock(workspace, null, true);
     long actor = locked.basis().actor().id();
     boolean withdrawing = action.equals("WITHDRAW");
     if (actor != (withdrawing ? proposal.proposerId() : proposal.responderId()))
         throw new ApiException(403, "ACTION_NOT_ALLOWED", "변경 제안의 상대방만 응답하고 제출자만 철회할 수 있습니다.");
     return commands.run(actor, "CHANGE_" + action, key, List.of(id, AgreementDtos.fingerprint(in, action)),
             AgreementDtos.View.class, () -> {
         var current = changes.lockProposal(id);
         VersionGuard.matches(locked.space().stateEpoch(), in.expectedEpoch());
         if (!current.status().equals("PENDING") || !Objects.equals(current.snapshotHash(), in.snapshotHash()))
             throw conflict("대기 중인 동일 변경 계약본을 확인해 주세요.");
         var revision = rows.revision(workspace, current.candidateRevisionId());
         if (!valid(locked, current, revision)) throw ChangeAccess.stale();
         var receipts = agreements.decisions(id);
         if (receipts.size() != 1 || receipts.getFirst().actorId() != current.proposerId()
                 || !receipts.getFirst().action().equals("SUBMIT") || !receipts.getFirst().snapshotHash().equals(in.snapshotHash()))
             throw ChangeAccess.stale();

         agreements.decide(workspace, id, actor, action, in.snapshotHash());
         boolean accepted = action.equals("ACCEPT");
         String status = accepted ? "APPROVED" : withdrawing ? "WITHDRAWN" : "REJECTED";
         if (agreements.terminal(id, status) != 1) throw ChangeAccess.stale();
         if (accepted) {
             var base = access.current(locked, current.baseRevisionId()).agreement();
             var meta = json.readTree(revision.termsJson()).path("change");
             if (changes.confirm(revision.id(), workspace, base.versionNo() + 1, in.snapshotHash()) != 1
                     || changes.apply(workspace, current.baseRevisionId(), revision.id(), locked.space().stateEpoch()) != 1
                     || changes.accepted(current.workRequestId(), meta.path("requestVersion").asLong(), meta.path("requestKind").asText()) != 1)
                 throw ChangeAccess.stale();
             contracts.retainLinkedDocuments(workspace, revision.id());
             changes.staleSpace(workspace);
             changes.staleReview(workspace);
             changes.staleInspections(workspace);
             notifications.changeAgreementConfirmed(current.proposerId(), id, workspace);
         } else {
             if (changes.advance(workspace, locked.space().stateEpoch()) != 1) throw ChangeAccess.stale();
             if (withdrawing) notifications.changeProposalWithdrawn(current.responderId(), id, workspace);
             else notifications.changeProposalRejected(current.proposerId(), id, workspace);
         }
         changes.staleAiSpace(workspace);
         audit(locked, revision.id(), "CHANGE_" + status, Map.of("proposalId", id, "snapshotHash", in.snapshotHash()));
         return proposalView(access.lock(workspace, null, false), changes.proposal(id), false);
     });
 }
 private void fresh(ContractDraftService.Locked l,ChangeMapper.Proposal p,ContractDraftMapper.Revision r){var b=access.current(l,p.baseRevisionId());var request=changes.lockRequest(p.workRequestId());var meta=json.readTree(r.termsJson()).path("change");if(request==null||!Set.of("WAITING","DISCUSSING").contains(request.status())||request.baseRevisionId()!=p.baseRevisionId()||meta.path("requestVersion").asLong(-1)!=request.rowVersion()||!meta.path("requestHash").asText().equals(requestHash(request))||!meta.path("baseSnapshotHash").asText().equals(b.agreement().snapshotHash())||rows.latest(p.workspaceId()).id()!=r.id())throw ChangeAccess.stale();long amount=b.agreement().contract().path("amountWon").asLong()+meta.path("amountDeltaWon").asLong();long duration=b.agreement().contract().path("durationDays").asLong()+meta.path("durationDeltaDays").asLong();if(amount!=r.totalAmount()||duration!=r.durationDays()||meta.path("requestKind").asText().equals("CORRECTION")&&meta.path("amountDeltaWon").asLong()!=0)throw ChangeAccess.stale();}
 private boolean valid(ContractDraftService.Locked l,ChangeMapper.Proposal p,ContractDraftMapper.Revision r){try{if(r==null||!r.status().equals("FROZEN")||p.guardEpoch()==null||p.guardEpoch()!=l.space().stateEpoch()||p.expiresAt()==null||!p.expiresAt().isAfter(l.basis().dbNow()))return false;fresh(l,p,r);return p.snapshotHash()!=null&&p.snapshotHash().equals(r.snapshotHash())&&p.snapshotHash().equals(hashes.canonical(contracts.snapshot(l,r)));}catch(ApiException ex){return false;}}
 private AgreementDtos.View proposalView(ContractDraftService.Locked l,ChangeMapper.Proposal p,boolean refresh){var r=rows.revision(p.workspaceId(),p.candidateRevisionId());if(r==null)throw ApiException.hidden();var content=contracts.snapshot(l,r);String hash=hashes.canonical(content);boolean current=false;try{if(p.status().equals("DRAFT")){fresh(l,p,r);current=r.status().equals("DRAFT");}else if(p.status().equals("APPROVED"))current=r.status().equals("CONFIRMED")&&hash.equals(p.snapshotHash());else current=valid(l,p,r);}catch(ApiException ignored){}String status=p.status();if(refresh&&status.equals("PENDING")&&!current){agreements.terminal(p.id(),"STALE");status="STALE";audit(l,r.id(),"CHANGE_CONSENT_STALE",Map.of("proposalId",p.id()));}return new AgreementDtos.View(str(p.id()),str(p.workspaceId()),str(p.candidateRevisionId()),status,str(p.proposerId()),str(p.responderId()),p.status().equals("DRAFT")?hash:p.snapshotHash(),r.rowVersion(),l.space().stateEpoch(),current,status.equals("PENDING")&&current&&l.basis().actor().id()==p.responderId(),p.expiresAt()==null?null:p.expiresAt().atOffset(ZoneOffset.UTC),content,agreements.decisions(p.id()).stream().map(d->new AgreementDtos.Receipt(str(d.actorId()),d.action(),d.snapshotHash(),d.createdAt().atOffset(ZoneOffset.UTC))).toList());}
 private ChangeMapper.Proposal proposal(long id){var p=changes.proposal(id);if(p==null)throw ApiException.hidden();return p;}
 private void audit(ContractDraftService.Locked l,long revision,String type,Object detail){rows.audit(l.basis().actor().id(),l.space().id(),UUID.randomUUID().toString(),type,revision,json.writeValueAsString(detail));}
 private static void date(LocalDate d){if(d!=null&&(d.getYear()<1000||d.getYear()>9999))throw invalid("저장 가능한 날짜를 지정해 주세요.");}
 private static String str(long id){return Long.toString(id);}private static ApiException invalid(String m){return MatchingAccess.invalid(m);}private static ApiException conflict(String m){return new ApiException(409,"STATE_CONFLICT",m);}
}
