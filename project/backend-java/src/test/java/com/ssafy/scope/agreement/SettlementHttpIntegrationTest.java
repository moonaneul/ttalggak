package com.ssafy.scope.agreement;
import com.sun.net.httpserver.HttpServer;import java.net.*;import java.net.http.*;import java.nio.file.*;import java.util.*;import java.util.concurrent.*;
import org.junit.jupiter.api.*;import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;import org.springframework.beans.factory.annotation.*;import org.springframework.boot.test.context.SpringBootTest;import org.springframework.jdbc.core.JdbcTemplate;import org.springframework.test.context.DynamicPropertyRegistry;import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_SETTLEMENT_INTEGRATION",matches="true")
@org.springframework.test.annotation.DirtiesContext
class SettlementHttpIntegrationTest extends AgreementFlowFixture {
 private JsonNode readAs(Browser actor, String path) throws Exception {
  var response = actor.call("GET", path, null, null, false);
  ok(response);
  return data(response);
 }

 // Use independent signed-in clients for every example and verify the same data after each write.
 private Active bookingAgreement(long quote) throws Exception {
  var owner = member();
  var developer = member();
  profile(developer, false);
  var intake = owner.call("POST", "/drafts", Map.of(
      "title", "체험 공방 예약 " + key(), "brief", "예약한 손님이 예약을 직접 취소할 수 있어야 해요.",
      "budgetMode", "NEGOTIABLE", "deadlineMode", "NEGOTIABLE",
      "items", List.of(
          Map.of("kind", "FEATURE", "audience", "CUSTOMER", "title", "예약 문자", "text", "예약 접수 문자를 1회 보냅니다.", "state", "KNOWN"),
          Map.of("kind", "CONDITION", "audience", "CUSTOMER", "title", "예약 취소", "text", "", "state", "UNDECIDED"))),
      key(), true);
  ok(intake);
  var posted = owner.call("POST", "/postings", Map.of(
      "draftId", data(intake).path("draftId").asText(), "expectedDraftVersion", 1,
      "recruitDeadline", java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(10).toString(),
      "confirmPublicContent", true), key(), true);
  assertEquals(201, posted.statusCode(), posted.body());
  var posting = data(posted);
  var input = proposal(posting, null);
  input.put("quoteAmountWon", quote);
  input.put("durationDays", 30);
  input.put("answers", List.of(Map.of("itemId", posting.at("/items/0/itemId").asText(),
      "state", "INCLUDED", "text", "문자 발송은 1회로 제한합니다.")));
  input.put("workPlan", "문자 발송을 구현하고 취소 조건을 확인합니다.");
  var sent = apply(developer, posting, input, key());
  assertEquals(201, sent.statusCode(), sent.body());
  var c = new Case(owner, developer, posting, data(sent));
  var second = member();
  profile(second, false);
  var alternative = apply(second, posting, input, key());
  assertEquals(201, alternative.statusCode(), alternative.body());
  var question = askBody(c, null);
  question.put("question", "예약을 언제까지 직접 취소할 수 있나요?");
  var first = owner.call("POST", appPath(c) + "/clarifications", question, key(), true);
  assertEquals(201, first.statusCode(), first.body());
  var initial = answered(c, data(first), 70000, 3);
  question = askBody(refresh(c), null);
  question.put("question", "취소 시간이 지난 손님에게는 어떤 안내가 표시되나요?");
  var followUp = owner.call("POST", appPath(c) + "/clarifications", question, key(), true);
  assertEquals(201, followUp.statusCode(), followUp.body());
  String rule = "방문 3시간 전까지 직접 취소, 이후 매장 전화 안내";
  var details = new LinkedHashMap<>(replyBody(refresh(c), data(followUp), 50000, 2));
  details.put("proposedTerm", rule);
  details.put("answer", "취소 시간이 지나면 매장에 전화하도록 안내합니다.");
  var reply = developer.call("POST", threadPath(data(followUp)) + "/replies", details, key(), true);
  assertEquals(201, reply.statusCode(), reply.body());
  var selected = new LinkedHashMap<>(selection(data(reply)));
  selected.put("finalText", rule);
  assertNotEquals(selection(initial).get("replyId"), selected.get("replyId"));
  var result = accepted(refresh(c));
  var original = draft(c, result);
  assertEquals(quote, original.path("totalAmountWon").asLong());
  var applied = applySet(c, result, original, List.of(selected));
  var saved = currentDraft(new Flow(c, result, applied));
  assertEquals(quote + 50000, saved.path("totalAmountWon").asLong());
  assertEquals(32, saved.path("durationDays").asInt());
  assertEquals(original.at("/items/0/text"), saved.at("/items/0/text"));
  assertEquals(rule, saved.at("/items/1/text").asText());
  var f = complete(new Flow(c, result, saved));
  var pending = submit(f, proposal(f));
  String project = space(result);
  for (var actor : List.of(owner, developer)) {
   var preview = readAs(actor, pp(pending));
   assertEquals("NEGOTIATING", readAs(actor, project).path("phase").asText());
   assertEquals(1, preview.path("decisions").size());
   assertEquals(pending.path("snapshotHash"), preview.path("snapshotHash"));
   assertEquals(quote + 50000, preview.at("/contract/amountWon").asLong());
   assertEquals(32, preview.at("/contract/durationDays").asInt());
   assertEquals("예약 접수 문자를 1회 보냅니다.", preview.at("/contract/items/0/description").asText());
   assertEquals(rule, preview.at("/contract/items/1/description").asText());
  }
  String confirmationKey = key();
  var decision = decision(pending);
  var response = developer.call("POST", pp(pending) + "/accept", decision, confirmationKey, true);
  ok(response);
  assertEquals(data(response), data(developer.call("POST", pp(pending) + "/accept", decision, confirmationKey, true)));
  var confirmed = readAs(owner, project + "/agreement");
  assertEquals(confirmed, readAs(developer, project + "/agreement"));
  assertEquals(1, confirmed.path("versionNo").asInt());
  assertEquals(2, confirmed.path("decisions").size());
  assertEquals(pending.path("contract"), confirmed.path("contract"));
  assertEquals("MATCHED", jdbc.queryForObject("SELECT status FROM postings WHERE id=?", String.class, posting.path("postingId").asLong()));
  assertEquals("ACCEPTED", jdbc.queryForObject("SELECT status FROM applications WHERE id=?", String.class, c.application().path("applicationId").asLong()));
  assertEquals("NOT_SELECTED", jdbc.queryForObject("SELECT close_reason FROM applications WHERE id=? AND status='CLOSED'", String.class, data(alternative).path("applicationId").asLong()));
  error(second.call("GET", project + "/agreement", null, null, false), 404, "RESOURCE_NOT_FOUND");
  return current(new Active(f, confirmed, 0));
 }

 @Test void mixedCriterionIdsAndRepeatedReviewOpenOneInspectionAndHelpNeverPassesIt() throws Exception {
  var active = bookingAgreement(1200000);
  var c = active.flow().c();
  var body = deliveryBody(active, null, List.of());
  var criteria = active.agreement().at("/contract/criteria");
  long first = criteria.at("/0/id").asLong();
  String second = criteria.at("/1/id").asText();
  assertTrue(first > 0 && !second.isBlank());
  body.put("checks", List.of(
      Map.of("criterionId", first, "result", "PASS", "evidence", "발송 기록 1건"),
      Map.of("criterionId", second, "result", "PASS", "evidence", "매장 연락처 표시")));
  String workspace = space(active.flow().offer());
  var created = c.developer().call("POST", workspace + "/deliveries", body, key(), true);
  assertEquals(201, created.statusCode(), created.body());
  var delivery = submitDelivery(active, data(created));
  var confirmation = c.owner().call("POST", dp(delivery) + "/access-confirmation", proof(delivery), key(), true);
  ok(confirmation);
  String reviewKey = key();
  String requestPath = dp(delivery) + "/request-review";
  var proof = proof(data(confirmation));
  var requested = c.developer().call("POST", requestPath, proof, reviewKey, true);
  assertEquals(201, requested.statusCode(), requested.body());
  var inspection = data(requested);
  assertEquals(inspection, data(c.developer().call("POST", requestPath, proof, reviewKey, true)));
  assertEquals(1, jdbc.queryForObject("SELECT COUNT(*) FROM inspections WHERE delivery_id=?", Integer.class,
      delivery.path("deliveryId").asLong()));
  assertEquals(2, inspection.path("criteria").size());
  assertTrue(inspection.path("criteria").valueStream().allMatch(item -> "UNCHECKED".equals(item.path("result").asText())));
  var observations = new LinkedHashMap<>(observationBody(inspection, "BLOCKED"));
  String question = "발송 성공은 어디서 확인하나요?";
  observations.put("observations", List.of(
      Map.of("criterionId", Long.toString(first), "result", "BLOCKED", "actualResult", question, "evidenceArtifactIds", List.of()),
      Map.of("criterionId", second, "result", "PASS", "actualResult", "매장 연락처가 보입니다.", "evidenceArtifactIds", List.of())));
  var recorded = c.owner().call("POST", ip(inspection) + "/observations", observations, key(), true);
  ok(recorded);
  var blocked = data(recorded);
  var helpRequest = c.owner().call("POST", ip(inspection) + "/help-requests", Map.of(
      "expectedVersion", blocked.path("rowVersion").asLong(), "expectedEpoch", blocked.path("stateEpoch").asLong(),
      "criterionIds", List.of(Long.toString(first))), key(), true);
  assertEquals(201, helpRequest.statusCode(), helpRequest.body());
  var help = data(helpRequest);
  String helpPath = "/inspection-help/" + help.path("helpRequestId").asText();
  var waiting = readAs(c.owner(), ip(inspection));
  error(c.owner().call("POST", ip(inspection) + "/accept", acceptBody(waiting), key(), true), 409, "INSPECTION_NOT_READY");
  var reply = c.developer().call("POST", helpPath + "/responses", Map.of(
      "expectedVersion", help.path("rowVersion").asLong(), "expectedInspectionVersion", help.path("inspectionVersion").asLong(),
      "expectedEpoch", help.path("stateEpoch").asLong(), "instructions", "발송 내역에서 예약 번호를 찾으세요.",
      "evidenceText", "시험 예약 발송 성공 기록 1건"), key(), true);
  ok(reply);
  for (var actor : List.of(c.owner(), c.developer())) {
   var answered = readAs(actor, helpPath);
   var row = readAs(actor, ip(inspection));
   assertEquals(delivery.path("deliveryId"), answered.path("deliveryId"));
   assertEquals(1, answered.path("criterionIds").size());
   assertEquals(Long.toString(first), answered.at("/criterionIds/0").asText());
   assertEquals("시험 예약 발송 성공 기록 1건", answered.at("/responses/0/evidenceText").asText());
   assertEquals(question, row.at("/criteria/0/actualResult").asText());
   assertEquals("BLOCKED", row.at("/criteria/0/result").asText());
   assertEquals("PASS", row.at("/criteria/1/result").asText());
   assertEquals(active.agreement().path("snapshotHash"), readAs(actor, workspace + "/agreement").path("snapshotHash"));
  }
  var after = readAs(c.owner(), ip(inspection));
  error(c.owner().call("POST", ip(inspection) + "/accept", acceptBody(after), key(), true), 409, "INSPECTION_NOT_READY");
  var update = new LinkedHashMap<>(observationBody(after, "PASS"));
  update.put("observations", List.of(Map.of("criterionId", Long.toString(first), "result", "PASS",
      "actualResult", "발송 성공 기록을 직접 확인했습니다.", "evidenceArtifactIds", List.of())));
  var checked = c.owner().call("POST", ip(inspection) + "/observations", update, key(), true);
  ok(checked);
  assertEquals(after.at("/criteria/1"), data(checked).at("/criteria/1"));
  assertEquals("PASS", data(checked).at("/criteria/0/result").asText());
  assertEquals("OPEN", data(checked).path("status").asText());
 }

 private Ready inspectBooking(Active active, boolean correct) throws Exception {
  var owner = active.flow().c().owner();
  var developer = active.flow().c().developer();
  var inspection = reviewing(active);
  assertEquals(2, inspection.path("criteria").size());
  error(owner.call("POST", ip(inspection) + "/accept", acceptBody(inspection), key(), true), 409, "INSPECTION_NOT_READY");
  if (correct) {
   var fixed = corrections(active, observe(active, inspection, "FAIL"));
   var next = submitDelivery(active, delivery(active, fixed.path("delivery"), fixEntries(fixed)));
   inspection = review(active, next);
   assertEquals(next.path("deliveryId"), inspection.path("deliveryId"));
   assertNotEquals(fixed.path("deliveryId"), inspection.path("deliveryId"));
   assertEquals(fixed.path("revisionId"), inspection.path("revisionId"));
   for (var actor : List.of(owner, developer)) {
    assertEquals("FAIL", readAs(actor, ip(fixed)).at("/criteria/0/result").asText());
    var fresh = readAs(actor, ip(inspection));
    assertEquals(2, fresh.path("criteria").size());
    assertTrue(fresh.path("criteria").valueStream().allMatch(item -> "UNCHECKED".equals(item.path("result").asText())));
   }
  }
  var passed = observe(active, inspection, "PASS");
  var accepted = owner.call("POST", ip(passed) + "/accept", acceptBody(passed), key(), true);
  ok(accepted);
  for (var actor : List.of(owner, developer)) {
   var saved = readAs(actor, ip(passed));
   assertEquals("ACCEPTED", saved.path("status").asText());
   assertEquals(inspection.path("deliveryId"), saved.path("deliveryId"));
   assertEquals(inspection.path("revisionId"), saved.path("revisionId"));
  }
  return new Ready(current(active), data(accepted));
 }

 @Test void bookingClosesWithAndWithoutCorrectionAndBothActorsSeeOriginalTerms() throws Exception {
  for (boolean correction : List.of(false, true)) {
   var ready = inspectBooking(bookingAgreement(1200000), correction);
   var settlement = open(ready);
   assertEquals(1250000, settlement.path("agreedTotalWon").asLong());
   assertTrue(settlement.path("payments").isEmpty());
   var sent = pay(ready, settlement, 1250000, null);
   if (correction) {
    var disputed = received(ready, sent, "DISPUTE", "날짜를 다시 확인해 주세요.");
    sent = pay(ready, disputed, 1250000, disputed.at("/payments/0/paymentRecordId").asText());
   }
   var finished = closed(ready, settled(ready, received(ready, sent, "CONFIRM", null)));
   var summary = finished.path("summary");
   int expectedCount = correction ? 2 : 1;
   assertEquals(expectedCount, summary.path("deliveries").size());
   assertEquals(expectedCount, summary.path("inspections").size());
   assertEquals(expectedCount, summary.at("/settlement/payments").size());
   assertEquals(correction, summary.path("requests").valueStream().anyMatch(r -> "CORRECTION".equals(r.path("kind").asText())));
   assertEquals(1250000, summary.at("/settlement/receivedTotalWon").asLong());
   assertEquals("CLOSED_NORMAL", summary.path("phase").asText());
   var c = ready.a().flow().c();
   assertEquals(finished, readAs(c.owner(), cp(ready)));
   assertEquals(finished, readAs(c.developer(), cp(ready)));
  }
 }

 private void cannotFinish(Ready ready, JsonNode settlement) throws Exception {
  var c = ready.a().flow().c();
  for (var path : List.of(st(settlement) + "/complete", cp(ready))) {
   error(c.owner().call("POST", path, finishBody(settlement), key(), true), 409, "STATE_CONFLICT");
  }
  for (var actor : List.of(c.owner(), c.developer())) {
   var saved = readAs(actor, st(settlement));
   assertEquals(1, saved.path("remainingWon").asLong());
   assertEquals(999999, saved.path("receivedTotalWon").asLong());
   assertEquals(settlement.path("payments"), saved.path("payments"));
  }
 }

 @Test void oneWonAndEveryPendingReceiptBlockBothCompletionSteps() throws Exception {
  var ready = inspectBooking(bookingAgreement(950000), false);
  var partial = received(ready, pay(ready, open(ready), 999999, null), "CONFIRM", null);
  cannotFinish(ready, partial);
  var pending = pay(ready, partial, 1, null);
  cannotFinish(ready, pending);
  var disputed = received(ready, pending, "DISPUTE", "남은 1원 입금을 다시 확인해 주세요.");
  cannotFinish(ready, disputed);
  var corrected = pay(ready, disputed, 1, disputed.at("/payments/1/paymentRecordId").asText());
  cannotFinish(ready, corrected);
  var paid = received(ready, corrected, "CONFIRM", null);
  assertEquals(1000000, paid.path("receivedTotalWon").asLong());
  assertEquals(0, paid.path("remainingWon").asLong());
  assertEquals(0, paid.path("unresolvedDisputes").asInt());
  error(ready.a().flow().c().owner().call("POST", cp(ready), finishBody(paid), key(), true), 409, "STATE_CONFLICT");
  assertEquals(3, closed(ready, settled(ready, paid)).at("/summary/settlement/payments").size());
 }

 @Test void receiptAfterContractChangeLeavesOnlyConfirmedFiveHundredThousand() throws Exception {
  var initial = bookingAgreement(1200000);
  approve(initial, sendChange(initial, changeDraft(initial, request(initial), 100000, 1)));
  var current = current(initial);
  var checked = observe(current, reviewing(current), "PASS");
  var c = current.flow().c();
  var accepted = c.owner().call("POST", ip(checked) + "/accept", acceptBody(checked), key(), true);
  ok(accepted);
  var ready = new Ready(current(current), data(accepted));
  var opened = open(ready);
  assertEquals(1350000, opened.path("agreedTotalWon").asLong());
  var body = paymentBody(opened, 500000, null);
  String proof = "https://example.com/synthetic-payment";
  body.put("evidenceUrl", proof);
  var submitted = c.owner().call("POST", st(opened) + "/payments", body, key(), true);
  assertEquals(201, submitted.statusCode(), submitted.body());
  var pending = data(submitted);
  var disputed = received(ready, pending, "DISPUTE", "금액이 다릅니다.");
  var replacement = pay(ready, disputed, 500000, pending.at("/payments/0/paymentRecordId").asText());
  for (var step : List.of(pending, disputed, replacement)) {
   assertEquals(0, step.path("receivedTotalWon").asLong());
   assertEquals(1350000, step.path("remainingWon").asLong());
  }
  var confirmed = received(ready, replacement, "CONFIRM", null);
  for (var actor : List.of(c.owner(), c.developer())) {
   var saved = readAs(actor, st(confirmed));
   assertEquals(500000, saved.path("receivedTotalWon").asLong());
   assertEquals(850000, saved.path("remainingWon").asLong());
   assertEquals(2, saved.path("payments").size());
   assertEquals(proof, saved.at("/payments/0/evidenceUrl").asText());
   assertEquals("금액이 다릅니다.", saved.at("/payments/0/receiptReason").asText());
   assertEquals(saved.at("/payments/0/paymentRecordId"), saved.at("/payments/1/supersedesRecordId"));
   assertEquals("CONFIRM", saved.at("/payments/1/receiptDecision").asText());
  }
 }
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
