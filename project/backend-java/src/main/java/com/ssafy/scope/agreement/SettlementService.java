package com.ssafy.scope.agreement;

import java.nio.charset.StandardCharsets;
import java.time.*;
import java.util.*;
import com.ssafy.scope.common.*;
import com.ssafy.scope.draft.DraftHash;
import com.ssafy.scope.matching.MatchingAccess;
import com.ssafy.scope.notification.NotificationService;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.agreement.SettlementDtos.*;

@Service @Profile("db") @Transactional(isolation=Isolation.READ_COMMITTED)
public class SettlementService {
    private record Basis(AgreementDtos.Confirmed agreement,DeliveryMapper.Row delivery,DeliveryMapper.Inspection inspection,String hash) {}
    private record Totals(long received,long pending,int disputes) {}
    private final ChangeAccess access;
    private final DeliveryAccess deliveryAccess;
    private final DeliveryMapper deliveries;
    private final DeliveryService deliveryService;
    private final AgreementService agreements;
    private final AgreementMapper agreementRows;
    private final SettlementMapper rows;
    private final IdempotentCommands commands;
    private final DraftHash hashes;
    private final JsonMapper json;
    private final NotificationService notifications;

    public SettlementService(ChangeAccess access,DeliveryAccess deliveryAccess,DeliveryMapper deliveries,
            DeliveryService deliveryService,AgreementService agreements,AgreementMapper agreementRows,
            SettlementMapper rows,IdempotentCommands commands,DraftHash hashes,JsonMapper json,
            NotificationService notifications) {
        this.access=access;this.deliveryAccess=deliveryAccess;this.deliveries=deliveries;
        this.deliveryService=deliveryService;this.agreements=agreements;this.agreementRows=agreementRows;
        this.rows=rows;this.commands=commands;this.hashes=hashes;this.json=json;
        this.notifications = notifications;
    }

    public View create(long space,Create in,String key) {
        var l=deliveryAccess.lockExistingWork(space,"CLIENT");
        return commands.run(l.basis().actor().id(),"SETTLEMENT_CREATE",key,List.of(space,in),View.class,()->{
            VersionGuard.matches(l.space().stateEpoch(),in.expectedEpoch());
            writable(l);var b=basis(l);
            deliveryAccess.currentForExistingWork(l,b.delivery().revisionId());
            if(!b.agreement().revisionId().equals(in.revisionId())||!str(b.delivery().id()).equals(in.deliveryId())
                ||!str(b.inspection().id()).equals(in.inspectionId())||!b.agreement().snapshotHash().equals(in.expectedAgreementHash())
                ||!b.delivery().basisHash().equals(in.expectedDeliveryHash())||b.inspection().rowVersion()!=in.expectedInspectionVersion())throw stale();
            if(rows.forSpace(space)!=null)throw conflict("이미 정산이 시작되었습니다. 현재 정산 내역을 확인해 주세요.");
            rows.create(space,Long.parseLong(in.revisionId()),b.delivery().id(),b.inspection().id(),amount(b),b.hash());
            long id=rows.lastId();advance(l);audit(l,id,"SETTLEMENT_OPENED",Map.of("basisHash",b.hash(),"agreedTotalWon",amount(b)));
            return get(id);
        });
    }

    public View forSpace(long space) {
        var l=access.lock(space,null,false);var s=rows.forSpace(space);if(s==null)throw ApiException.hidden();return view(l,s);
    }
    public View get(long id) {
        var peek=required(id);var l=access.lock(peek.workspaceId(),null,false);return view(l,rows.forSpace(peek.workspaceId()));
    }

    public View recordPayment(long id,Payment in,String key) {
        var peek=required(id);var l=deliveryAccess.lockExistingWork(peek.workspaceId(),"CLIENT");
        return commands.run(l.basis().actor().id(),"PAYMENT_RECORD",key,List.of(id,in),View.class,()->{
            var s=rows.forSpace(l.space().id());var b=guard(l,s,in.expectedVersion(),in.expectedEpoch(),in.basisHash(),true);
            var payments=rows.payments(id);var totals=totals(l,s,b,payments);
            if(payments.size()>=500)throw conflict("지급 기록이 많습니다. 정산 내역을 확인해 주세요.");
            if(totals.pending()!=0)throw conflict("개발자의 수령 확인을 기다리는 지급 기록이 있습니다.");
            if(in.amountWon()>s.agreedTotal()-totals.received())throw invalid("지급 기록 금액이 아직 수령 확인되지 않은 계약 잔액을 넘습니다.");
            if(in.paidOn().getYear()<1000||in.paidOn().isAfter(l.basis().dbNow().atOffset(ZoneOffset.UTC).atZoneSameInstant(ZoneId.of("Asia/Seoul")).toLocalDate()))throw invalid("오늘까지 실제 지급한 날짜를 입력해 주세요.");
            Long supersedes=in.supersedesRecordId()==null?null:MatchingAccess.id(in.supersedesRecordId());
            if(supersedes!=null) {
                var old=payments.stream().filter(p->p.id()==supersedes).findFirst().orElseThrow(ApiException::hidden);
                if(!old.status().equals("DISPUTED")||payments.stream().anyMatch(p->Objects.equals(p.supersedesRecordId(),supersedes)))throw conflict("재확인이 필요한 마지막 지급 기록에 새 기록을 연결해 주세요.");
            } else if(totals.disputes()>0)throw conflict("재확인 요청된 지급 기록을 선택해 보완해 주세요.");
            String evidenceUrl=in.evidenceUrl()==null?"":in.evidenceUrl().strip();
            if(!evidenceUrl.isEmpty())DeliveryService.url(evidenceUrl);
            rows.paymentCreate(s.workspaceId(),id,l.basis().actor().id(),in.amountWon(),in.paidOn(),in.methodMemo(),supersedes,b.agreement().snapshotHash());
            long payment=rows.lastId();if(rows.advance(id,s.rowVersion())!=1)throw stale();advance(l);
            var detail=new LinkedHashMap<String,Object>();
            detail.put("paymentRecordId",str(payment));
            detail.put("amountWon",in.amountWon());
            if(!evidenceUrl.isEmpty())detail.put("evidenceUrl",evidenceUrl);
            audit(l,id,"PAYMENT_RECORDED",detail);
            notifications.paymentRecorded(l.basis().developerId(), payment, s.workspaceId());
            return get(id);
        });
    }

    public View receipt(long payment,Receipt in,String key) {
        var peek=rows.payment(payment);if(peek==null)throw ApiException.hidden();var l=deliveryAccess.lockExistingWork(peek.workspaceId(),"DEVELOPER");
        return commands.run(l.basis().actor().id(),"PAYMENT_RECEIPT",key,List.of(payment,in),View.class,()->{
            var s=rows.forSpace(peek.workspaceId());var b=guard(l,s,in.expectedVersion(),in.expectedEpoch(),in.basisHash(),true);
            var p=rows.payment(payment);totals(l,s,b,rows.payments(s.id()));
            VersionGuard.matches(p.rowVersion(),in.expectedPaymentVersion());
            if(!p.status().equals("PENDING")||p.settlementId()!=s.id())throw conflict("현재 수령 확인을 기다리는 지급 기록만 응답할 수 있습니다.");
            if(in.decision()==ReceiptDecision.DISPUTE&&(in.reason()==null||in.reason().isBlank()))throw invalid("금액·날짜 등 다시 확인할 내용을 적어 주세요.");
            rows.receipt(s.workspaceId(),payment,l.basis().actor().id(),in.decision().name(),in.reason());
            if(rows.decide(payment,p.rowVersion(),in.decision()==ReceiptDecision.CONFIRM?"CONFIRMED":"DISPUTED")!=1||rows.advance(s.id(),s.rowVersion())!=1)throw stale();
            advance(l);
            audit(l,s.id(),"PAYMENT_"+in.decision(),Map.of("paymentRecordId",str(payment)));
            switch (in.decision()) {
                case CONFIRM -> notifications.paymentConfirmed(l.basis().clientId(), payment, s.workspaceId());
                case DISPUTE -> notifications.paymentDisputed(l.basis().clientId(), payment, s.workspaceId());
            }
            return get(s.id());
        });
    }

    public View completeSettlement(long id,Finish in,String key) {
        var peek=required(id);var l=deliveryAccess.lockExistingWork(peek.workspaceId(),"CLIENT");
        return commands.run(l.basis().actor().id(),"SETTLEMENT_COMPLETE",key,List.of(id,in),View.class,()->{
            var s=rows.forSpace(peek.workspaceId());var b=guard(l,s,in.expectedVersion(),in.expectedEpoch(),in.basisHash(),true);
            fullyReceived(l,s,b);
            if(rows.complete(id,s.rowVersion())!=1)throw stale();advance(l);
            audit(l,id,"SETTLEMENT_COMPLETED",Map.of("receivedTotalWon",s.agreedTotal()));return get(id);
        });
    }

    public Completion completeProject(long space,Finish in,String key) {
        var l=deliveryAccess.lockExistingWork(space,"CLIENT");
        return commands.run(l.basis().actor().id(),"PROJECT_COMPLETE",key,List.of(space,in),Completion.class,()->{
            var s=rows.forSpace(space);if(s==null)throw conflict("정산을 먼저 완료해 주세요.");
            var b=guard(l,s,in.expectedVersion(),in.expectedEpoch(),in.basisHash(),false);
            if(!s.status().equals("COMPLETE")||rows.snapshot(space)!=null)throw conflict("정산 완료 후 프로젝트를 한 번 완료할 수 있습니다.");
            fullyReceived(l,s,b);
            rows.completeApprovedChanges(space);
            if(rows.unfinishedRequests(space)>0)
                throw new ApiException(409,"UNFINISHED_WORK_REQUESTS","변경 요청 탭에서 미처리 요청을 해결하거나 취소한 뒤 프로젝트를 완료해 주세요.");
            var summary=summary(l,s,b);String encoded=json.writeValueAsString(summary);
            if(encoded.getBytes(StandardCharsets.UTF_8).length>2*1024*1024)throw new ApiException(413,"SUMMARY_TOO_LARGE","완료 이력이 큽니다. 전체 이력을 보존한 상태로 확인이 필요합니다.");
            rows.snapshotCreate(space,s.revisionId(),s.deliveryId(),s.inspectionId(),s.id(),hashes.canonical(summary),encoded,l.basis().actor().id());
            if(rows.close(space,l.space().stateEpoch())!=1)throw stale();
            audit(l,s.id(),"PROJECT_COMPLETED",Map.of("basisHash",s.basisHash(),"snapshotHash",hashes.canonical(summary)));
            notifications.projectCompleted(l.basis().developerId(), space);
            return completion(space);
        });
    }

    public Completion completion(long space) {
        return verifiedCompletion(access.lock(space,null,false));
    }

    Completion verifiedCompletion(ContractDraftService.Locked l) {
        long space=l.space().id();
        var snapshot=rows.snapshot(space);if(snapshot==null)throw ApiException.hidden();
        if(!l.space().phase().equals("CLOSED_NORMAL"))throw stale();var value=json.readTree(snapshot.summaryJson());
        if(!hashes.canonical(value).equals(snapshot.snapshotHash())||!value.path("workspaceId").asText().equals(str(space)))throw conflict("완료 이력의 저장 내용을 확인할 수 없습니다.");
        return new Completion(str(space),snapshot.snapshotHash(),time(snapshot.createdAt()),value);
    }

    private Basis basis(ContractDraftService.Locked l) {
        if(!Set.of("REVIEW_ACCEPTED","CLOSED_NORMAL").contains(l.space().phase()))throw conflict("최신 납품본의 검수를 완료한 뒤 정산할 수 있습니다.");
        var a=agreements.confirmed(l);Long current=deliveries.current(l.space().id());if(current==null)throw stale();
        var d=deliveries.lock(current);var i=deliveries.forDelivery(current);
        if(d==null||!d.status().equals("SUBMITTED")||!str(d.revisionId()).equals(a.revisionId())||i==null||!i.status().equals("ACCEPTED")
            ||i.workspaceId()!=l.space().id()||i.revisionId()!=d.revisionId()||i.clientId()!=l.basis().clientId())throw stale();
        deliveryService.integrity(d);
        var observations=new HashMap<Long,DeliveryMapper.Observation>();deliveries.observations(i.id()).forEach(o->observations.put(o.criterionId(),o));
        if(observations.values().stream().anyMatch(o->Set.of("FAIL","RECHECK").contains(o.result()))||agreementRows.criteria(d.revisionId()).stream().anyMatch(c->c.isRequired()&&(!observations.containsKey(c.id())||!observations.get(c.id()).result().equals("PASS"))))throw stale();
        String hash=hashes.canonical(Map.of("format","settlement-basis-v1","workspaceId",str(l.space().id()),"revisionId",a.revisionId(),
            "agreementHash",a.snapshotHash(),"agreedTotalWon",a.contract().path("amountWon").asLong(),"deliveryId",str(d.id()),"deliveryHash",d.basisHash(),"inspectionId",str(i.id()),"inspectionVersion",i.rowVersion()));
        return new Basis(a,d,i,hash);
    }
    private Basis guard(ContractDraftService.Locked l,SettlementMapper.Row s,long version,long epoch,String hash,boolean open) {
        writable(l);VersionGuard.matches(l.space().stateEpoch(),epoch);VersionGuard.matches(s.rowVersion(),version);
        var b=basis(l);matches(s,b);deliveryAccess.currentForExistingWork(l,s.revisionId());
        if(!s.basisHash().equals(hash))throw stale();if(open&&!s.status().equals("OPEN"))throw conflict("완료된 정산의 지급 기록을 바꿀 수 없습니다.");return b;
    }
    private void matches(SettlementMapper.Row s,Basis b) {
        if(!s.basisHash().equals(b.hash())||s.revisionId()!=b.delivery().revisionId()||s.deliveryId()!=b.delivery().id()||s.inspectionId()!=b.inspection().id()||s.agreedTotal()!=amount(b))throw stale();
    }
    private Totals totals(ContractDraftService.Locked l,SettlementMapper.Row s,Basis b,List<SettlementMapper.PaymentRow> payments) {
        long received=0,pending=0;int disputes=0;Set<Long> replaced=new HashSet<>();
        for(var p:payments)if(p.supersedesRecordId()!=null)replaced.add(p.supersedesRecordId());
        for(var p:payments) {
            if(p.workspaceId()!=s.workspaceId()||p.settlementId()!=s.id()||p.recordedBy()!=l.basis().clientId()||!p.agreementHash().equals(b.agreement().snapshotHash()))throw stale();
            if(p.status().equals("PENDING")) {if(p.receiptActorId()!=null)throw stale();pending=Math.addExact(pending,p.amount());}
            else {
                if(p.receiptActorId()==null||p.receiptActorId()!=l.basis().developerId()||!Objects.equals(p.receiptDecision(),p.status().equals("CONFIRMED")?"CONFIRM":"DISPUTE"))throw stale();
                if(p.status().equals("CONFIRMED"))received=Math.addExact(received,p.amount());else if(!replaced.contains(p.id()))disputes++;
            }
        }
        if(received>s.agreedTotal()||pending>s.agreedTotal()-received)throw stale();return new Totals(received,pending,disputes);
    }
    private void fullyReceived(ContractDraftService.Locked l,SettlementMapper.Row s,Basis b) {
        var t=totals(l,s,b,rows.payments(s.id()));if(t.received()!=s.agreedTotal()||t.pending()!=0||t.disputes()!=0)throw conflict("계약 총액의 수령 확인과 지급 재확인을 모두 마친 뒤 완료해 주세요.");
    }
    private View view(ContractDraftService.Locked l,SettlementMapper.Row s) {
        var b=basis(l);matches(s,b);var payments=rows.payments(s.id());var t=totals(l,s,b,payments);
        return new View(str(s.id()),str(s.workspaceId()),str(s.revisionId()),str(s.deliveryId()),str(s.inspectionId()),s.agreedTotal(),b.agreement().snapshotHash(),b.delivery().basisHash(),s.basisHash(),s.status(),s.rowVersion(),l.space().stateEpoch(),true,t.received(),t.pending(),s.agreedTotal()-t.received(),t.disputes(),time(s.completedAt()),payments.stream().map(this::paymentView).toList());
    }
    private PaymentView paymentView(SettlementMapper.PaymentRow p) {
        return new PaymentView(str(p.id()),str(p.recordedBy()),p.amount(),p.paidOn(),p.methodMemo(),p.status(),p.rowVersion(),p.supersedesRecordId()==null?null:str(p.supersedesRecordId()),p.agreementHash(),time(p.createdAt()),p.receiptActorId()==null?null:str(p.receiptActorId()),p.receiptDecision(),p.receiptReason(),time(p.receiptAt()),p.evidenceUrl());
    }
    private JsonNode summary(ContractDraftService.Locked l,SettlementMapper.Row s,Basis b) {
        var contracts=new ArrayList<Object>();
        for(var r:rows.contracts(s.workspaceId())) {
            var contract=agreements.snapshot(l,r);var p=agreementRows.forRevision(r.id());
            if(p==null||!p.status().equals("APPROVED")||!hashes.canonical(contract).equals(r.snapshotHash()))throw stale();
            var decisions=agreementRows.decisions(p.id());
            if(decisions.size()!=2||decisions.stream().anyMatch(x->!x.snapshotHash().equals(r.snapshotHash()))
                ||decisions.stream().filter(x->x.action().equals("SUBMIT")&&x.actorId()==p.proposerId()).count()!=1
                ||decisions.stream().filter(x->x.action().equals("ACCEPT")&&x.actorId()==p.responderId()).count()!=1)throw stale();
            contracts.add(Map.of("revisionId",str(r.id()),"versionNo",agreementRows.terms(r.id()).versionNo(),"snapshotHash",r.snapshotHash(),"contract",contract,"decisions",decisions));
        }
        var deliveryHistory=new ArrayList<Object>();for(var d:rows.deliveries(s.workspaceId())) {deliveryService.integrity(d);deliveryHistory.add(deliveryService.view(l,d));}
        var inspections=new ArrayList<Object>();var help=new ArrayList<Object>();
        for(var i:rows.inspections(s.workspaceId())) {
            inspections.add(deliveryService.inspectionView(l,i));
            for(var h:deliveries.helps(i.id())) {
                var responses=new ArrayList<Object>();Long cursor=null;
                while(true){var page=deliveries.responses(h.id(),cursor,100);responses.addAll(page);if(page.size()<100)break;cursor=page.getLast().id();}
                help.add(Map.of("helpRequestId",str(h.id()),"inspectionId",str(i.id()),"status",h.status(),"items",deliveries.helpItems(h.id()),"responses",responses));
            }
        }
        var result=new LinkedHashMap<String,Object>();result.put("format","project-completion-v1");result.put("workspaceId",str(s.workspaceId()));result.put("phase","CLOSED_NORMAL");
        result.put("finalAgreement",b.agreement());result.put("settlement",view(l,s));result.put("finalDeliveryId",str(s.deliveryId()));result.put("acceptedInspectionId",str(s.inspectionId()));
        result.put("contracts",contracts);result.put("deliveries",deliveryHistory);result.put("inspections",inspections);
        result.put("observations",rows.observations(s.workspaceId()));result.put("requests",rows.requests(s.workspaceId()));result.put("inspectionHelp",help);
        result.put("paymentMethod","EXTERNAL_PAYMENT_RECORD_AND_DEVELOPER_RECEIPT");result.put("automaticCorrectionFeeWon",0);
        result.put("aiContractVersion","java-ai-handoff-v3.0.0");return json.valueToTree(result);
    }
    private void writable(ContractDraftService.Locked l) {if(!l.space().phase().equals("REVIEW_ACCEPTED"))throw conflict("검수 완료 후 진행 중인 정산에서만 변경할 수 있습니다.");}
    private void advance(ContractDraftService.Locked l) {if(rows.advanceSpace(l.space().id(),l.space().stateEpoch())!=1)throw stale();}
    private void audit(ContractDraftService.Locked l,long id,String type,Object detail) {rows.audit(l.basis().actor().id(),l.space().id(),UUID.randomUUID().toString(),type,id,json.writeValueAsString(detail));}
    private SettlementMapper.Row required(long id) {var s=rows.find(id);if(s==null)throw ApiException.hidden();return s;}
    private static long amount(Basis b){return b.agreement().contract().path("amountWon").asLong();}
    private static String str(long id){return Long.toString(id);}
    private static OffsetDateTime time(LocalDateTime t){return t==null?null:t.atOffset(ZoneOffset.UTC);}
    private static ApiException stale(){return new ApiException(409,"STALE_REVISION","계약·검수 완료 납품본·정산 기준이 바뀌었습니다. 최신 내용을 확인해 주세요.");}
    private static ApiException invalid(String m){return MatchingAccess.invalid(m);}
    private static ApiException conflict(String m){return new ApiException(409,"STATE_CONFLICT",m);}
}
