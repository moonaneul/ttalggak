package com.ssafy.scope.agreement;
import com.sun.net.httpserver.HttpServer;import java.net.*;import java.net.http.*;import java.nio.file.*;import java.util.*;import java.util.concurrent.*;
import org.junit.jupiter.api.*;import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;import org.springframework.beans.factory.annotation.*;import org.springframework.boot.test.context.SpringBootTest;import org.springframework.jdbc.core.JdbcTemplate;import org.springframework.test.context.DynamicPropertyRegistry;import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_SETTLEMENT_INTEGRATION",matches="true")
@org.springframework.test.annotation.DirtiesContext
class SettlementHttpIntegrationTest extends AgreementFlowFixture {
 @Test void completionShowsFinalContractCorrectionReinspectionAndReceipts()throws Exception {
  var r=ready(true);var s=open(r);assertEquals(3210000,s.path("agreedTotalWon").asLong());assertEquals(r.inspection().path("deliveryId"),s.path("deliveryId"));
  s=received(r,pay(r,s,3210000,null),"CONFIRM",null);s=settled(r,s);var done=closed(r,s);var summary=done.path("summary");
  assertEquals("CLOSED_NORMAL",summary.path("phase").asText());assertEquals(2,summary.path("contracts").size());assertEquals(2,summary.path("inspections").size());assertEquals(2,summary.path("deliveries").size());
  assertTrue(summary.path("requests").valueStream().anyMatch(x->x.path("kind").asText().equals("CORRECTION")&&x.path("status").asText().equals("DONE")));
  assertTrue(summary.path("observations").valueStream().anyMatch(x->x.path("result").asText().equals("FAIL")));assertEquals(0,summary.path("automaticCorrectionFeeWon").asInt());
  assertEquals(3210000,summary.path("settlement").path("receivedTotalWon").asLong());assertEquals("CONFIRM",summary.path("settlement").path("payments").get(0).path("receiptDecision").asText());
  assertEquals(done,data(r.a().flow().c().developer().call("GET",cp(r),null,null,false)));assertEquals("CLOSED_NORMAL",data(r.a().flow().c().owner().call("GET",space(r.a().flow().offer()),null,null,false)).path("phase").asText());
  Path f=Path.of("target/settlement-contract-fixtures");Files.createDirectories(f);Files.write(f.resolve("completion.json"),JSON.writeValueAsBytes(done));Files.write(f.resolve("confirmed-agreement.json"),JSON.writeValueAsBytes(r.a().agreement()));
 }
 @Test void installmentsCountOnlyDeveloperConfirmedAmounts()throws Exception{var r=ready(false);var s=open(r);s=pay(r,s,1000000,null);assertEquals(0,s.path("receivedTotalWon").asLong());assertEquals(1000000,s.path("pendingTotalWon").asLong());assertEquals(3210000,s.path("remainingWon").asLong());s=received(r,s,"CONFIRM",null);assertEquals(2210000,s.path("remainingWon").asLong());s=received(r,pay(r,s,2210000,null),"CONFIRM",null);assertEquals("COMPLETE",settled(r,s).path("status").asText());}
 @Test void disputeAndReplacementKeepHistoryWithoutDoubleCounting()throws Exception{var r=ready(false);var s=received(r,pay(r,open(r),3210000,null),"DISPUTE","지급 날짜와 금액을 다시 확인해 주세요.");String old=s.path("payments").get(0).path("paymentRecordId").asText();assertEquals(1,s.path("unresolvedDisputes").asInt());error(r.a().flow().c().owner().call("POST",st(s)+"/payments",paymentBody(s,3210000,null),key(),true),409,"STATE_CONFLICT");s=received(r,pay(r,s,3210000,old),"CONFIRM",null);assertEquals(3210000,s.path("receivedTotalWon").asLong());assertEquals(0,s.path("unresolvedDisputes").asInt());assertEquals("DISPUTED",s.path("payments").get(0).path("status").asText());assertEquals(old,s.path("payments").get(1).path("supersedesRecordId").asText());closed(r,settled(r,s));}
 @Test void paymentEvidenceIsSharedWithParticipantsAndPreservedAcrossDisputeAndCompletion() throws Exception {
  var r=ready(false);
  var client=r.a().flow().c().owner();
  var developer=r.a().flow().c().developer();
  var stranger=member();
  var settlement=open(r);
  String path=st(settlement)+"/payments";
  var body=paymentBody(settlement,3210000,null);
  body.put("evidenceUrl","javascript:alert(1)");
  error(client.call("POST",path,body,key(),true),400,"VALIDATION_FAILED");
  body.put("evidenceUrl","https://user:secret@example.test/receipt");
  error(client.call("POST",path,body,key(),true),400,"VALIDATION_FAILED");
  assertEquals(0,data(client.call("GET",st(settlement),null,null,false)).path("payments").size());
  String first="https://example.test/receipt/initial";
  body.put("evidenceUrl",first);
  String command=key();
  var recorded=data(client.call("POST",path,body,command,true));
  assertEquals(recorded,data(client.call("POST",path,body,command,true)));
  assertEquals(0,recorded.path("receivedTotalWon").asLong());
  var developerView=data(developer.call("GET",st(settlement),null,null,false));
  assertEquals(first,developerView.path("payments").get(0).path("evidenceUrl").asText());
  error(stranger.call("GET",st(settlement),null,null,false),404,"RESOURCE_NOT_FOUND");

  var disputed=received(r,recorded,"DISPUTE","증빙을 다시 확인해 주세요.");
  String old=disputed.path("payments").get(0).path("paymentRecordId").asText();
  var replacement=paymentBody(disputed,3210000,old);
  String second="https://example.test/receipt/corrected";
  replacement.put("evidenceUrl",second);
  var corrected=data(client.call("POST",path,replacement,key(),true));
  assertEquals(first,corrected.path("payments").get(0).path("evidenceUrl").asText());
  assertEquals(second,corrected.path("payments").get(1).path("evidenceUrl").asText());
  var done=closed(r,settled(r,received(r,corrected,"CONFIRM",null)));
  var history=done.path("summary").path("settlement").path("payments");
  assertEquals(first,history.get(0).path("evidenceUrl").asText());
  assertEquals(second,history.get(1).path("evidenceUrl").asText());
  assertEquals(done,data(developer.call("GET",cp(r),null,null,false)));
  assertThrows(Exception.class,()->jdbc.update(
      "UPDATE audit_events SET details_json=JSON_OBJECT() WHERE workspace_id=? AND event_type='PAYMENT_RECORDED'",
      r.a().flow().offer().path("workspaceId").asLong()));
 }
 @Test void settlementEventsNotifyOnlyTheCounterpartyOnce() throws Exception {
  var ready = ready(false);
  var flow = ready.a().flow();
  var client = flow.c().owner();
  var developer = flow.c().developer();
  var stranger = member();
  String workspace = flow.offer().path("workspaceId").asText();
  var settlement = open(ready);
  String paymentEndpoint = st(settlement) + "/payments";
  var paymentBody = paymentBody(settlement, 3210000, null);
  String paymentKey = key();

  var recorded = data(client.call("POST", paymentEndpoint, paymentBody, paymentKey, true));
  assertEquals(recorded, data(client.call("POST", paymentEndpoint, paymentBody, paymentKey, true)));
  String original = recorded.path("payments").get(0).path("paymentRecordId").asText();
  assertSettlementNotice(developer, client, stranger, "PAYMENT_RECORDED:" + original, workspace);

  var disputed = received(ready, recorded, "DISPUTE", "합성 지급 기록의 날짜를 확인해 주세요.");
  assertSettlementNotice(client, developer, stranger, "PAYMENT_RECHECK_REQUESTED:" + original, workspace);
  var replacement = pay(ready, disputed, 3210000, original);
  String corrected = replacement.path("payments").get(1).path("paymentRecordId").asText();
  assertSettlementNotice(developer, client, stranger, "PAYMENT_RECORDED:" + corrected, workspace);

  var confirmed = received(ready, replacement, "CONFIRM", null);
  assertSettlementNotice(client, developer, stranger, "PAYMENT_RECEIPT_CONFIRMED:" + corrected, workspace);
  closed(ready, settled(ready, confirmed));
  assertSettlementNotice(developer, client, stranger, "PROJECT_COMPLETED:" + workspace, workspace);
 }

 private void assertSettlementNotice(Browser recipient, Browser sender, Browser stranger, String eventKey,
         String workspace) throws Exception {
  for (var actor : List.of(recipient, sender, stranger)) {
   var items = data(actor.call("GET", "/notifications", null, null, false)).path("items");
   var matches = items.valueStream().filter(item -> eventKey.equals(item.path("eventKey").asText())).toList();
   assertEquals(actor == recipient ? 1 : 0, matches.size(), eventKey);
   if (actor == recipient) {
    assertEquals("WORKSPACE", matches.getFirst().path("targetKind").asText());
    assertEquals(workspace, matches.getFirst().path("targetId").asText());
   }
  }
 }
 @Test void unpaidPendingAndUnresolvedCannotComplete()throws Exception{var r=ready(false);var s=open(r);error(r.a().flow().c().owner().call("POST",st(s)+"/complete",finishBody(s),key(),true),409,"STATE_CONFLICT");error(r.a().flow().c().owner().call("POST",cp(r),finishBody(s),key(),true),409,"STATE_CONFLICT");s=pay(r,s,3210000,null);error(r.a().flow().c().owner().call("POST",st(s)+"/complete",finishBody(s),key(),true),409,"STATE_CONFLICT");s=received(r,s,"DISPUTE","입금 확인이 필요합니다.");error(r.a().flow().c().owner().call("POST",st(s)+"/complete",finishBody(s),key(),true),409,"STATE_CONFLICT");}
 @Test void overpaymentDuplicatePendingAndZeroAreRejected()throws Exception{var r=ready(false);var s=open(r);error(r.a().flow().c().owner().call("POST",st(s)+"/payments",paymentBody(s,3210001,null),key(),true),400,"VALIDATION_FAILED");error(r.a().flow().c().owner().call("POST",st(s)+"/payments",paymentBody(s,0,null),key(),true),400,"VALIDATION_FAILED");s=pay(r,s,1000000,null);error(r.a().flow().c().owner().call("POST",st(s)+"/payments",paymentBody(s,1000000,null),key(),true),409,"STATE_CONFLICT");s=received(r,s,"CONFIRM",null);error(r.a().flow().c().owner().call("POST",st(s)+"/payments",paymentBody(s,2210001,null),key(),true),400,"VALIDATION_FAILED");}
 @Test void rolesAndUnrelatedMembersCannotWriteOrReadFinancialData()throws Exception{var r=ready(false);var s=open(r);var owner=r.a().flow().c().owner();var dev=r.a().flow().c().developer();error(dev.call("POST",st(s)+"/payments",paymentBody(s,3210000,null),key(),true),403,"ACTION_NOT_ALLOWED");s=pay(r,s,3210000,null);error(owner.call("POST",receiptPath(s),receiptBody(s,"CONFIRM",null),key(),true),403,"ACTION_NOT_ALLOWED");var stranger=member();error(stranger.call("GET",st(s),null,null,false),404,"RESOURCE_NOT_FOUND");error(stranger.call("GET",cp(r),null,null,false),404,"RESOURCE_NOT_FOUND");error(dev.call("POST",st(s)+"/complete",finishBody(s),key(),true),403,"ACTION_NOT_ALLOWED");}
 @Test void currentContractDeliveryInspectionAndHashesAreMandatory()throws Exception{var r=ready(false);for(String field:List.of("revisionId","deliveryId","inspectionId","expectedAgreementHash","expectedDeliveryHash")){var b=openBody(r);b.put(field,field.endsWith("Hash")?"a".repeat(64):"9999999");error(r.a().flow().c().owner().call("POST",sp(r),b,key(),true),409,"STALE_REVISION");}var s=open(r);assertEquals(r.a().agreement().path("snapshotHash"),s.path("agreementHash"));}
 @Test void inspectionNotYetAcceptedCannotStartSettlement()throws Exception{var a=changed();var i=reviewing(a);var r=new Ready(current(a),i);error(a.flow().c().owner().call("POST",sp(r),openBody(r),key(),true),409,"STATE_CONFLICT");assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM settlements WHERE workspace_id=?",Integer.class,i.path("workspaceId").asLong()));}
 @Test void oldVersionsAndBasisHashCannotAddOrConfirmPayments()throws Exception{var r=ready(false);var s=open(r);var old=s;s=pay(r,s,3210000,null);error(r.a().flow().c().owner().call("POST",st(s)+"/payments",paymentBody(old,3210000,null),key(),true),409,"STALE_REVISION");var b=receiptBody(s,"CONFIRM",null);b.put("basisHash","a".repeat(64));error(r.a().flow().c().developer().call("POST",receiptPath(s),b,key(),true),409,"STALE_REVISION");b=receiptBody(s,"CONFIRM",null);b.put("expectedPaymentVersion",9);error(r.a().flow().c().developer().call("POST",receiptPath(s),b,key(),true),409,"STALE_REVISION");}
 @Test void idempotentFinancialWritesAndCompletionCreateOnlyOneRecord()throws Exception{var r=ready(false);String k=key();var b=openBody(r);var first=r.a().flow().c().owner().call("POST",sp(r),b,k,true);assertEquals(data(first),data(r.a().flow().c().owner().call("POST",sp(r),b,k,true)));var s=data(first);k=key();var p=paymentBody(s,3210000,null);var paid=r.a().flow().c().owner().call("POST",st(s)+"/payments",p,k,true);assertEquals(data(paid),data(r.a().flow().c().owner().call("POST",st(s)+"/payments",p,k,true)));s=data(paid);k=key();var rb=receiptBody(s,"CONFIRM",null);var got=r.a().flow().c().developer().call("POST",receiptPath(s),rb,k,true);assertEquals(data(got),data(r.a().flow().c().developer().call("POST",receiptPath(s),rb,k,true)));s=settled(r,data(got));k=key();var cb=finishBody(s);var done=r.a().flow().c().owner().call("POST",cp(r),cb,k,true);ok(done);assertEquals(data(done),data(r.a().flow().c().owner().call("POST",cp(r),cb,k,true)));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM completion_snapshots WHERE workspace_id=?",Integer.class,r.a().flow().offer().path("workspaceId").asLong()));}
 @Test void concurrentPaymentRecordsUseOneCurrentVersion()throws Exception{var r=ready(false);var s=open(r);var b=paymentBody(s,3210000,null);var start=new CountDownLatch(1);var pool=Executors.newFixedThreadPool(2);try{var x=pool.submit(()->{start.await();return r.a().flow().c().owner().call("POST",st(s)+"/payments",b,key(),true);});var y=pool.submit(()->{start.await();return r.a().flow().c().owner().call("POST",st(s)+"/payments",b,key(),true);});start.countDown();var codes=List.of(x.get().statusCode(),y.get().statusCode());assertTrue(codes.contains(201)&&codes.contains(409));}finally{pool.shutdownNow();}}
 @Test void disputeRequiresReasonAndPaymentDateMustBeReal()throws Exception{var r=ready(false);var s=open(r);var b=paymentBody(s,3210000,null);b.put("paidOn",java.time.LocalDate.now(java.time.ZoneId.of("Asia/Seoul")).plusDays(1).toString());error(r.a().flow().c().owner().call("POST",st(s)+"/payments",b,key(),true),400,"VALIDATION_FAILED");s=pay(r,s,3210000,null);error(r.a().flow().c().developer().call("POST",receiptPath(s),receiptBody(s,"DISPUTE"," "),key(),true),400,"VALIDATION_FAILED");assertEquals("PENDING",data(r.a().flow().c().owner().call("GET",st(s),null,null,false)).path("payments").get(0).path("status").asText());}
 @Test void cannotReplaceConfirmedOrAnotherProjectsPayment()throws Exception{var r=ready(false);var s=received(r,pay(r,open(r),1000000,null),"CONFIRM",null);String old=s.path("payments").get(0).path("paymentRecordId").asText();error(r.a().flow().c().owner().call("POST",st(s)+"/payments",paymentBody(s,2210000,old),key(),true),409,"STATE_CONFLICT");error(r.a().flow().c().owner().call("POST",st(s)+"/payments",paymentBody(s,2210000,"99999999"),key(),true),404,"RESOURCE_NOT_FOUND");}
 @Test void completedPaymentsAndSummaryAreImmutableAndProjectCannotReopen()throws Exception{var r=ready(true);var s=settled(r,received(r,pay(r,open(r),3210000,null),"CONFIRM",null));var done=closed(r,s);long id=s.path("settlementId").asLong(),pid=s.path("payments").get(0).path("paymentRecordId").asLong();assertThrows(Exception.class,()->jdbc.update("UPDATE settlements SET agreed_total=1 WHERE id=?",id));assertThrows(Exception.class,()->jdbc.update("UPDATE payment_records SET amount=1 WHERE id=?",pid));assertThrows(Exception.class,()->jdbc.update("DELETE FROM payment_receipt_events WHERE payment_record_id=?",pid));assertThrows(Exception.class,()->jdbc.update("UPDATE completion_snapshots SET summary_json=JSON_OBJECT() WHERE workspace_id=?",r.a().flow().offer().path("workspaceId").asLong()));error(r.a().flow().c().owner().call("POST",st(s)+"/payments",paymentBody(s,1,null),key(),true),409,"STATE_CONFLICT");assertEquals(done,data(r.a().flow().c().owner().call("GET",cp(r),null,null,false)));}
 @Test void csrfAndExplicitCompletionConfirmationAreRequired()throws Exception{var r=ready(false);error(r.a().flow().c().owner().call("POST",sp(r),openBody(r),key(),false),403,"CSRF_INVALID");var s=open(r);var b=new LinkedHashMap<String,Object>(finishBody(s));b.put("confirmComplete",false);error(r.a().flow().c().owner().call("POST",st(s)+"/complete",b,key(),true),400,"VALIDATION_FAILED");}
 @Test void forgedReceiptStatusWithoutDeveloperEventCannotComplete()throws Exception{var r=ready(false);var s=pay(r,open(r),3210000,null);jdbc.update("UPDATE payment_records SET status='CONFIRMED' WHERE id=?",s.path("payments").get(0).path("paymentRecordId").asLong());error(r.a().flow().c().owner().call("GET",st(s),null,null,false),409,"STALE_REVISION");}
 @Test void completedFinalDeliveryRemainsCurrentWhileAllWritesStayClosed()throws Exception{var r=ready(true);var s=settled(r,received(r,pay(r,open(r),3210000,null),"CONFIRM",null));closed(r,s);var client=r.a().flow().c().owner();var dev=r.a().flow().c().developer();var inspection=data(client.call("GET",ip(r.inspection()),null,null,false));assertTrue(inspection.path("basisCurrent").asBoolean());assertTrue(inspection.path("delivery").path("basisCurrent").asBoolean());var history=data(client.call("GET",space(r.a().flow().offer())+"/inspections",null,null,false));assertFalse(history.path("items").get(1).path("basisCurrent").asBoolean());error(client.call("POST",ip(inspection)+"/observations",observationBody(inspection,"FAIL"),key(),true),409,"STALE_REVISION");error(dev.call("POST",space(r.a().flow().offer())+"/deliveries",deliveryBody(current(r.a()),inspection.path("delivery"),List.of()),key(),true),409,"STATE_CONFLICT");}
 @AfterAll static void stop(){AI.stop(0);}
 @Test void completionWaitsUntilTheOutstandingWorkRequestIsCanceled() throws Exception {
    var a=changed();
    var pending=request(a);
    var inspection=observe(a,reviewing(a),"PASS");
    var client=a.flow().c().owner();
    var accepted=client.call("POST",ip(inspection)+"/accept",acceptBody(inspection),key(),true);
    ok(accepted);
    var r=new Ready(current(a),data(accepted));
    var paid=settled(r,received(r,pay(r,open(r),3210000,null),"CONFIRM",null));
    error(client.call("POST",cp(r),finishBody(paid),key(),true),409,"UNFINISHED_WORK_REQUESTS");
    assertEquals("IN_PROGRESS",jdbc.queryForObject(
            "SELECT status FROM work_requests WHERE workspace_id=? AND kind='CHANGE'",String.class,
            a.flow().offer().path("workspaceId").asLong()));
    ok(client.call("POST",rp(pending)+"/cancel",Map.of("expectedVersion",pending.path("rowVersion").asLong()),key(),true));
    var fresh=data(client.call("GET",st(paid),null,null,false));
    var requests=closed(r,fresh).path("summary").path("requests");
    assertTrue(requests.valueStream().anyMatch(x->x.path("kind").asText().equals("CHANGE")&&x.path("status").asText().equals("DONE")));
    assertTrue(requests.valueStream().anyMatch(x->x.path("id").asText().equals(pending.path("workRequestId").asText())
            &&x.path("status").asText().equals("CANCELED")));
 }

 @Test void earlyClosureKeepsTheConfirmedRevisionAndRecordsBothDecisions() throws Exception {
    var active=active();
    var workspace=space(active.flow().offer());
    var client=active.flow().c().owner();
    var developer=active.flow().c().developer();
    var outsider=member();
    var request=request(active);
    var read=client.call("GET",workspace+"/early-closure",null,null,false);
    ok(read);
    var basis=data(read);
    var submitted=client.call("POST",workspace+"/early-closure",Map.of("expectedEpoch",basis.path("basis").path("epoch").asLong(),
            "expectedBasisHash",basis.path("basisHash").asText(),"reason","합성 종료 사유",
            "remainingIssues","검토 중인 요청","issueAgreement","기존 자료를 전달하고 남은 요청을 종료","paymentAgreement","별도 협의에 따라 지급",
            "confirm",true),key(),true);
    ok(submitted);
    var proposed=data(submitted);
    var path=workspace+"/early-closure/"+proposed.path("id").asText()+"/decision";
    var decision=Map.of("decision","ACCEPT","snapshotHash",proposed.path("snapshotHash").asText(),"confirm",true);
    error(outsider.call("GET",workspace+"/early-closure",null,null,false),404,"RESOURCE_NOT_FOUND");
    error(client.call("POST",path,decision,key(),true),403,"ACTION_NOT_ALLOWED");
    ok(developer.call("POST",path,decision,key(),true));
    var historical=data(client.call("GET",workspace+"/early-closure",null,null,false));
    assertEquals("CLOSED_EARLY",historical.path("phase").asText());
    assertEquals("APPROVED",historical.path("proposal").path("status").asText());
    assertEquals(2,historical.path("proposal").path("decisions").size());
    assertEquals(active.agreement(),data(developer.call("GET",workspace+"/agreement",null,null,false)));
    assertEquals("WAITING",data(client.call("GET",rp(request),null,null,false)).path("status").asText());
 }

 @Test void actualWithdrawalAfterNormalCompletionPreservesCounterpartyContractAndHistory()throws Exception{
  var r=ready(false);var s=open(r);s=received(r,pay(r,s,3210000,null),"CONFIRM",null);s=settled(r,s);var done=closed(r,s);
  var owner=r.a().flow().c().owner();var dev=r.a().flow().c().developer();var agreement=data(dev.call("GET",space(r.a().flow().offer())+"/agreement",null,null,false));
  var left=owner.call("DELETE","/members/me",Map.of("confirmWithdrawal",true),key(),true);ok(left);assertEquals("WITHDRAWN",data(left).path("status").asText());
  error(owner.call("GET","/members/me",null,null,false),401,"AUTHENTICATION_REQUIRED");assertEquals(agreement,data(dev.call("GET",space(r.a().flow().offer())+"/agreement",null,null,false)));assertEquals(done,data(dev.call("GET",cp(r),null,null,false)));
  assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM privacy_retention_reviews WHERE member_id=? AND reviewed_at IS NULL",Integer.class,owner.id));
 }

}
