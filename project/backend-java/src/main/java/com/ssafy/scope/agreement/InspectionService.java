package com.ssafy.scope.agreement;
import java.util.*;import com.ssafy.scope.common.*;import com.ssafy.scope.matching.MatchingAccess;
import com.ssafy.scope.notification.NotificationService;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.*;
import tools.jackson.databind.json.JsonMapper;import static com.ssafy.scope.agreement.DeliveryDtos.*;
@Service @Profile("db") @Transactional(isolation=Isolation.READ_COMMITTED)
public class InspectionService {
 private final DeliveryMapper rows;private final DeliveryAccess access;private final DeliveryService deliveries;private final AgreementMapper agreements;private final ChangeMapper changes;private final IdempotentCommands commands;private final JsonMapper json;
 private final NotificationService notifications;
 public InspectionService(DeliveryMapper rows,DeliveryAccess access,DeliveryService deliveries,AgreementMapper agreements,ChangeMapper changes,IdempotentCommands commands,JsonMapper json,NotificationService notifications){this.rows=rows;this.access=access;this.deliveries=deliveries;this.agreements=agreements;this.changes=changes;this.commands=commands;this.json=json;this.notifications=notifications;}
 public Inspection record(long id,DeliveryDtos.Record in,String key){var peek=access.inspection(id);var l=access.lockExistingWork(peek.workspaceId(),"CLIENT");return commands.run(l.basis().actor().id(),"INSPECTION_RECORD",key,List.of(id,in),Inspection.class,()->{var i=rows.lockInspection(id);access.openForExistingWork(l,i,in.expectedVersion(),in.expectedEpoch());deliveries.integrity(access.delivery(i.deliveryId()));var allowed=new HashSet<Long>();agreements.criteria(i.revisionId()).forEach(c->allowed.add(c.id()));var artifacts=new HashSet<String>();rows.artifacts(i.deliveryId()).forEach(a->artifacts.add(Long.toString(a.id())));var old=new HashMap<Long,DeliveryMapper.Observation>();rows.observations(id).forEach(o->old.put(o.criterionId(),o));var seen=new HashSet<Long>();for(var o:in.observations()){long criterion=MatchingAccess.id(o.criterionId());if(!allowed.contains(criterion)||!seen.add(criterion)||!artifacts.containsAll(o.evidenceArtifactIds())||new HashSet<>(o.evidenceArtifactIds()).size()!=o.evidenceArtifactIds().size())throw invalid("현재 검수 항목과 해당 납품본의 증빙을 중복 없이 선택해 주세요.");if(o.result()!=ObservationResult.UNCHECKED&&(o.actualResult()==null||o.actualResult().isBlank()))throw invalid("직접 확인한 결과 또는 확인이 어려운 이유를 입력해 주세요.");}
  for(var o:in.observations()){long criterion=MatchingAccess.id(o.criterionId());var previous=old.get(criterion);rows.observation(i.workspaceId(),i.revisionId(),id,criterion,l.basis().actor().id(),o.result().name(),o.actualResult()==null?"":o.actualResult(),json.writeValueAsString(o.evidenceArtifactIds()),previous==null?1:previous.sequenceNo()+1,UUID.randomUUID().toString());}if(rows.touchInspection(id,in.expectedVersion())!=1)throw DeliveryAccess.stale();rows.invalidate(i.workspaceId());deliveries.audit(l,i.deliveryId(),"INSPECTION_OBSERVATIONS_SAVED",Map.of("inspectionId",id,"criterionIds",in.observations().stream().map(Observation::criterionId).toList()));return deliveries.inspection(id);});}
 public Inspection correction(long id,CorrectionsRequested in,String key){var peek=access.inspection(id);var l=access.lockExistingWork(peek.workspaceId(),"CLIENT");return commands.run(l.basis().actor().id(),"INSPECTION_CORRECTIONS",key,List.of(id,in),Inspection.class,()->{var i=rows.lockInspection(id);access.openForExistingWork(l,i,in.expectedVersion(),in.expectedEpoch());deliveries.integrity(access.delivery(i.deliveryId()));var failed=new HashMap<Long,DeliveryMapper.Observation>();rows.observations(id).stream().filter(o->Set.of("FAIL","RECHECK").contains(o.result())).forEach(o->failed.put(o.criterionId(),o));var chosen=new HashSet<Long>();in.criterionIds().forEach(x->chosen.add(MatchingAccess.id(x)));if(chosen.size()!=in.criterionIds().size()||failed.isEmpty()||!chosen.equals(failed.keySet()))throw invalid("실패·재확인으로 기록한 모든 항목을 수정 요청으로 연결해 주세요.");var criteria=new HashMap<Long,AgreementMapper.Criterion>();agreements.criteria(i.revisionId()).forEach(c->criteria.put(c.id(),c));for(long criterion:chosen){var o=failed.get(criterion);rows.fix(i.workspaceId(),i.revisionId(),l.basis().actor().id(),in.message(),id,i.deliveryId(),criterion,o.sequenceNo());changes.target(i.workspaceId(),rows.lastId(),criteria.get(criterion).requirementId());}if(rows.decide(id,in.expectedVersion(),"CHANGES_REQUESTED")!=1||rows.phase(i.workspaceId(),i.revisionId(),i.deliveryId(),l.space().stateEpoch(),"DEVELOPING",null)!=1)throw DeliveryAccess.stale();rows.closeHelps(id);deliveries.invalidate(i.workspaceId());deliveries.audit(l,i.deliveryId(),"INSPECTION_CHANGES_REQUESTED",Map.of("inspectionId",id,"criterionIds",in.criterionIds(),"automaticAmountDeltaWon",0));
  notifications.inspectionCorrectionsRequested(l.basis().developerId(), id, i.workspaceId());
  return deliveries.inspection(id);});}
 public Inspection accept(long id,Decide in,String key){var peek=access.inspection(id);var l=access.lockExistingWork(peek.workspaceId(),"CLIENT");return commands.run(l.basis().actor().id(),"INSPECTION_ACCEPT",key,List.of(id,in),Inspection.class,()->{var i=rows.lockInspection(id);access.openForExistingWork(l,i,in.expectedVersion(),in.expectedEpoch());var delivery=access.delivery(i.deliveryId());deliveries.integrity(delivery);
  var observed=new HashMap<Long,DeliveryMapper.Observation>();
  rows.observations(id).forEach(o->observed.put(o.criterionId(),o));
  var block=acceptanceBlock(delivery,agreements.criteria(i.revisionId()),observed,unresolvedHelp(rows,rows.helps(id),observed));
  if(block!=null)throw new ApiException(409,"INSPECTION_NOT_READY",block);
  if(rows.decide(id,in.expectedVersion(),"ACCEPTED")!=1||rows.phase(i.workspaceId(),i.revisionId(),i.deliveryId(),l.space().stateEpoch(),"REVIEW_ACCEPTED",rows.deadline(i.workspaceId()))!=1)throw DeliveryAccess.stale();rows.closeHelps(id);var visited=new HashSet<Long>();while(delivery.previousDeliveryId()!=null){if(!visited.add(delivery.id()))throw DeliveryAccess.stale();delivery=access.delivery(delivery.previousDeliveryId());var old=rows.forDelivery(delivery.id());if(old!=null)rows.doneFixes(old.id());}deliveries.invalidate(i.workspaceId());deliveries.audit(l,i.deliveryId(),"INSPECTION_ACCEPTED",Map.of("inspectionId",id,"automaticAmountDeltaWon",0));
  notifications.inspectionAccepted(l.basis().developerId(), id, i.workspaceId());
  return deliveries.inspection(id);});}
 static String acceptanceBlock(DeliveryMapper.Row delivery, List<AgreementMapper.Criterion> criteria,
                               Map<Long,DeliveryMapper.Observation> observed, boolean unresolvedHelp) {
  if (delivery.accessConfirmedAt() == null) return "납품 자료에 접근할 수 있는지 먼저 확인해 주세요.";
  if (unresolvedHelp) return "답변을 기다리는 도움 요청이 있어요.";
  if (criteria.stream().noneMatch(AgreementMapper.Criterion::isRequired)) {
   return "필수 검수 기준이 없어요. 최신 계약과 검수 항목을 다시 확인해 주세요.";
  }
  if (observed.values().stream().anyMatch(o -> Set.of("FAIL", "RECHECK").contains(o.result()))) {
   return "문제가 남아 있어요. 해당 항목의 수정 결과를 다시 확인해 주세요.";
  }
  if (observed.values().stream().anyMatch(o -> Set.of("BLOCKED", "EVIDENCE_PENDING").contains(o.result()))) {
   return "확인이 어려운 항목이 있어요. 도움이나 증빙을 요청하고 직접 결과를 기록해 주세요.";
  }
  if (criteria.stream().filter(AgreementMapper.Criterion::isRequired)
             .anyMatch(c -> !observed.containsKey(c.id()) || !"PASS".equals(observed.get(c.id()).result()))) {
   return "아직 확인하지 않은 필수 항목이 있어요. 직접 확인한 결과를 기록해 주세요.";
  }
  return null;
 }
 public Help help(long inspection,HelpInput in,String key) {
     var peek=access.inspection(inspection);
     var l=access.lockExistingWork(peek.workspaceId(),"CLIENT");
     return commands.run(l.basis().actor().id(),"INSPECTION_HELP",key,List.of(inspection,in),Help.class,()->{
         var i=rows.lockInspection(inspection);
         access.openForExistingWork(l,i,in.expectedVersion(),in.expectedEpoch());
         var observed=latestObservations(inspection);
         var chosen=new LinkedHashSet<Long>();
         for(String id:in.criterionIds()) {
             long criterion=MatchingAccess.id(id);
             if(!chosen.add(criterion) || !needsHelp(observed.get(criterion)))
                 throw invalid("확인 어려움 또는 증빙 대기로 기록한 항목을 선택해 주세요.");
         }
         // A reply targets the whole request. Once any item changes the old group cannot receive a reply.
         for(var prior:rows.helps(inspection)) {
             if("CLOSED".equals(prior.status())) continue;
             var items=rows.helpItems(prior.id());
             if(matchesObservations(items,observed) && items.stream().anyMatch(item -> chosen.contains(item.criterionId())))
                 throw state("같은 확인 결과의 도움 요청이 이미 있습니다.");
         }
         rows.helpCreate(i.workspaceId(),i.revisionId(),i.deliveryId(),inspection,l.basis().actor().id());
         long help=rows.lastId();
         for(long c:chosen) rows.helpItem(i.workspaceId(),i.revisionId(),help,c,observed.get(c).sequenceNo());
         if(rows.touchInspection(inspection,in.expectedVersion())!=1) throw DeliveryAccess.stale();
         rows.invalidate(i.workspaceId());
         notifications.inspectionHelpRequested(l.basis().developerId(), i.workspaceId(), inspection, help);
         return getHelp(help,null,20);
     });
 }
 public Help reply(long help, HelpReply in, String key) {
     var request = requiredHelp(help);
     var locked = access.lockExistingWork(request.workspaceId(), "DEVELOPER");
     long developer = locked.basis().actor().id();
     return commands.run(developer, "INSPECTION_HELP_REPLY", key, List.of(help, in), Help.class, () -> {
         var inspection = rows.lockInspection(request.inspectionId());
         access.openForExistingWork(locked, inspection, in.expectedInspectionVersion(), in.expectedEpoch());
         var current = rows.lockHelp(help);
         VersionGuard.matches(current.rowVersion(), in.expectedVersion());
         if (!helpCurrent(locked, current, inspection, rows.helpItems(help))) throw DeliveryAccess.stale();

         long workspace = inspection.workspaceId();
         rows.response(workspace, help, developer, in.instructions(), in.evidenceText());
         long reply = rows.lastId();
         if (rows.answered(help, in.expectedVersion()) != 1
                 || rows.touchInspection(inspection.id(), in.expectedInspectionVersion()) != 1
                 || rows.evidence(inspection.deliveryId()) != 1
                 || rows.phase(workspace, inspection.revisionId(), inspection.deliveryId(),
                         locked.space().stateEpoch(), "REVIEWING", rows.deadline(workspace)) != 1) {
             throw DeliveryAccess.stale();
         }
         rows.invalidate(workspace);
         notifications.inspectionHelpReplied(locked.basis().clientId(), workspace, inspection.id(), help, reply);
         return getHelp(help, null, 20);
     });
 }
 public Help getHelp(long id,Long cursor,int limit) {
     var l=access.lock(requiredHelp(id).workspaceId(),null,false);
     MatchingAccess.page(cursor,limit);
     var help=requiredHelp(id);
     var inspection=rows.inspection(help.inspectionId());
     var responses=rows.responses(id,cursor,limit+1);
     var items=responses.stream().limit(limit).map(r -> new HelpResponse(str(r.id()),str(r.respondedBy()),
             r.instructions(),r.evidenceText(),DeliveryService.time(r.createdAt()))).toList();
     var criteria=rows.helpItems(id);
     return new Help(str(id),str(help.inspectionId()),str(help.deliveryId()),help.status(),help.rowVersion(),
             inspection.rowVersion(),l.space().stateEpoch(),helpCurrent(l,help,inspection,criteria),
             criteria.stream().map(c -> str(c.criterionId())).toList(),items,
             responses.size()>limit ? items.getLast().responseId() : null);
 }

 private boolean helpCurrent(ContractDraftService.Locked l,DeliveryMapper.Help h,DeliveryMapper.Inspection i,
                             List<DeliveryMapper.HelpItem> items) {
     return !"CLOSED".equals(h.status()) && "OPEN".equals(i.status()) && access.inspectionCurrentForExistingWork(l,i)
             && matchesObservations(items,latestObservations(i.id()));
 }

 private Map<Long,DeliveryMapper.Observation> latestObservations(long inspection) {
     var observed=new HashMap<Long,DeliveryMapper.Observation>();
     rows.observations(inspection).forEach(o -> observed.put(o.criterionId(),o));
     return observed;
 }

 static boolean unresolvedHelp(DeliveryMapper rows, List<DeliveryMapper.Help> helps,
                               Map<Long,DeliveryMapper.Observation> observed) {
     return helps.stream().anyMatch(help -> "OPEN".equals(help.status())
             && matchesObservations(rows.helpItems(help.id()), observed));
 }

 private static boolean needsHelp(DeliveryMapper.Observation o) {
     return o!=null && ("BLOCKED".equals(o.result()) || "EVIDENCE_PENDING".equals(o.result()));
 }

 private static boolean matchesObservations(List<DeliveryMapper.HelpItem> items,Map<Long,DeliveryMapper.Observation> observed) {
     return !items.isEmpty() && items.stream().allMatch(item -> {
         var result=observed.get(item.criterionId());
         return needsHelp(result) && result.sequenceNo()==item.observedSequence();
     });
 }
 private DeliveryMapper.Help requiredHelp(long id){var h=rows.help(id);if(h==null)throw ApiException.hidden();return h;}
 private static String str(long id){return Long.toString(id);}private static ApiException invalid(String m){return MatchingAccess.invalid(m);}private static ApiException state(String m){return new ApiException(409,"STATE_CONFLICT",m);}
}
