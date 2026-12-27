package com.ssafy.scope.agreement;
import com.sun.net.httpserver.HttpServer;import java.net.*;import java.net.http.*;import java.nio.file.*;import java.util.*;import java.util.concurrent.*;
import org.junit.jupiter.api.*;import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;import org.springframework.beans.factory.annotation.*;import org.springframework.boot.test.context.SpringBootTest;import org.springframework.jdbc.core.JdbcTemplate;import org.springframework.test.context.DynamicPropertyRegistry;import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_DIRECT_INTEGRATION",matches="true")
@org.springframework.test.annotation.DirtiesContext
class DirectInvitationHttpIntegrationTest extends AgreementFlowFixture {
 record InviteCase(Browser owner,Browser developer,JsonNode draft,JsonNode invitation){}
 private void assertSharedDraft(JsonNode original, JsonNode snapshot) {
  // Compare every shared field against the original, independently of the production projection.
  var expected = original.deepCopy();
  var fields = (tools.jackson.databind.node.ObjectNode) expected;
  for (var privateKey : List.of("consultationAnswers", "appliedSources")) {
   fields.remove(privateKey);
   assertFalse(snapshot.has(privateKey), privateKey + " must remain private");
  }
  assertEquals(expected, snapshot);
 }

 Map<String,Object> draftBody(){var b=new LinkedHashMap<String,Object>();b.put("title","합성 직접 초대: 레스토랑 메뉴·예약");b.put("brief","아는 개발자에게 메뉴와 예약 웹사이트를 의뢰합니다. 😀");b.put("items",List.of(Map.of("kind","FEATURE","audience","CUSTOMER","title","메뉴 소개","text","메뉴와 가격을 보여 줍니다.","state","KNOWN"),Map.of("kind","CONDITION","audience","OWNER","title","예약 승인","text","사장님이 예약을 승인합니다.","state","KNOWN")));b.put("budgetMode","NEGOTIABLE");b.put("deadlineMode","NEGOTIABLE");return b;}
 JsonNode makeDraft(Browser owner)throws Exception{var x=owner.call("POST","/drafts",draftBody(),key(),true);ok(x);return data(x);}
 Map<String,Object> inviteBody(Browser dev,JsonNode d){return new LinkedHashMap<>(Map.of("developerLoginId",jdbc.queryForObject("SELECT login_id FROM members WHERE id=?",String.class,dev.id),"expectedDraftVersion",d.path("rowVersion").asLong(),"scopeHash",d.path("scopeHash").asText()));}
 InviteCase invitation()throws Exception{var owner=member();var dev=member();var d=makeDraft(owner);var x=owner.call("POST","/drafts/"+d.path("draftId").asText()+"/direct-invitations",inviteBody(dev,d),key(),true);assertEquals(201,x.statusCode(),x.body());return new InviteCase(owner,dev,d,data(x));}
 String inv(JsonNode i){return "/invitations/"+i.path("invitationId").asText();}
 Map<String,Object> inviteDecision(JsonNode i){return Map.of("snapshotHash",i.path("snapshotHash").asText());}
 JsonNode accept(InviteCase c)throws Exception{var x=c.developer().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),key(),true);ok(x);return data(x);}
 Map<String,Object> directSave(InviteCase c,JsonNode a,JsonNode existing){var b=new LinkedHashMap<String,Object>();b.put("expectedEpoch",existing==null?a.path("stateEpoch").asLong():existing.path("stateEpoch").asLong());b.put("expectedDraftVersion",existing==null?null:existing.path("rowVersion").asLong());b.put("amountWon",3010000);b.put("durationDays",23);b.put("items",c.draft().path("items").valueStream().map(i->Map.of("draftItemId",i.path("itemId").asText(),"text",i.path("text").asText(),"scopeType","INCLUDED")).toList());return b;}
 JsonNode save(InviteCase c,JsonNode a,JsonNode old)throws Exception{var x=c.owner().call("PUT",space(a)+"/direct-contract-draft",directSave(c,a,old),key(),true);ok(x);return data(x);}
 @Test void requireExactRecipientBeforeSendingAndAllowCorrectionAfterCancel() throws Exception {
  var owner = member();
  var developer = member();
  var intended = member();
  var draft = makeDraft(owner);
  var path = "/drafts/" + draft.path("draftId").asText() + "/direct-invitations";
  var input = inviteBody(developer, draft);
  var exact = (String) input.get("developerLoginId");
  for (var other : List.of(exact.toUpperCase(Locale.ROOT), "absent_" + exact.substring(2),
          (String) inviteBody(owner, draft).get("developerLoginId"))) {
   input.put("developerLoginId", other);
   error(owner.call("POST", path, input, key(), true), 400, "VALIDATION_FAILED");
  }
  assertEquals(0, jdbc.queryForObject("SELECT COUNT(*) FROM invitations WHERE draft_id=?", Integer.class,
          draft.path("draftId").asLong()));
  var first = data(owner.call("POST", path, inviteBody(developer, draft), key(), true));
  ok(owner.call("POST", inv(first) + "/cancel", inviteDecision(first), key(), true));
  var replacement = owner.call("POST", path, inviteBody(intended, draft), key(), true);
  assertEquals(201, replacement.statusCode(), replacement.body());
  assertEquals(intended.id, data(replacement).path("recipientId").asLong());
  assertEquals(409, developer.call("POST", inv(first) + "/accept", inviteDecision(first), key(), true).statusCode());
  ok(intended.call("POST", inv(data(replacement)) + "/accept", inviteDecision(data(replacement)), key(), true));
 }

 @Test void directInvitationNoticesReachOnlyTheCounterpartyAndKeepTheExactInvitation() throws Exception {
  var owner = member();
  var developer = member();
  var outsider = member();
  var draft = makeDraft(owner);
  String createPath = "/drafts/" + draft.path("draftId").asText() + "/direct-invitations";
  var body = inviteBody(developer, draft);

  String firstId = null;
  for (String action : List.of("decline", "cancel", "accept")) {
   String inviteKey = key();
   var created = owner.call("POST", createPath, body, inviteKey, true);
   assertEquals(201, created.statusCode(), created.body());
   var invitation = data(created);
   assertEquals(invitation, data(owner.call("POST", createPath, body, inviteKey, true)));
   String id = invitation.path("invitationId").asText();
   assertDirectNotice(developer, owner, outsider, "DIRECT_INVITATION_RECEIVED:" + id, id);
   error(outsider.call("GET", inv(invitation), null, null, false), 404, "RESOURCE_NOT_FOUND");

   boolean cancel = action.equals("cancel");
   var responder = cancel ? owner : developer;
   var recipient = cancel ? developer : owner;
   String decisionPath = inv(invitation) + "/" + action;
   String decisionKey = key();
   error(recipient.call("POST", decisionPath, inviteDecision(invitation), key(), true), 403, "ACTION_NOT_ALLOWED");
   var response = responder.call("POST", decisionPath, inviteDecision(invitation), decisionKey, true);
   ok(response);
   var updated = data(response);
   assertEquals(updated, data(responder.call("POST", decisionPath, inviteDecision(invitation), decisionKey, true)));
   String status = switch (action) {
    case "decline" -> "DECLINED";
    case "cancel" -> "CANCELED";
    default -> "ACCEPTED";
   };
   assertEquals(status, updated.path("status").asText());
   String event = "DIRECT_INVITATION_" + status + ":" + id;
   if (action.equals("accept")) event += ":" + updated.path("workspaceId").asText();
   assertDirectNotice(recipient, responder, outsider, event, id);
   if (firstId == null) firstId = id;
  }
  var first = owner.call("GET", "/invitations/" + firstId, null, null, false);
  ok(first);
  assertEquals("DECLINED", data(first).path("status").asText());
  assertSharedDraft(draft, data(first).path("draftSnapshot"));
 }

 private void assertDirectNotice(Browser recipient, Browser actor, Browser outsider, String event, String id)
         throws Exception {
  var received = directNotices(recipient, event);
  assertEquals(1, received.size(), event);
  assertEquals("DIRECT_INVITATION", received.getFirst().path("targetKind").asText());
  assertEquals(id, received.getFirst().path("targetId").asText());
  assertTrue(directNotices(actor, event).isEmpty(), event);
  assertTrue(directNotices(outsider, event).isEmpty(), event);
 }

 private List<JsonNode> directNotices(Browser viewer, String event) throws Exception {
  var response = viewer.call("GET", "/notifications", null, null, false);
  ok(response);
  return data(response).path("items").valueStream()
          .filter(notice -> event.equals(notice.path("eventKey").asText())).toList();
 }
 @Override Flow flow()throws Exception{var c=invitation();var a=accept(c);var d=save(c,a,null);return new Flow(new Case(c.owner(),c.developer(),c.draft(),json.createObjectNode()),a,d);}
 @Override Map<String,Object> supplementBody(Flow f){var d=f.draft();var b=new LinkedHashMap<String,Object>();b.put("expectedEpoch",d.path("stateEpoch").asLong());b.put("expectedDraftVersion",d.path("rowVersion").asLong());b.put("taxType","INCLUDED");b.put("startMode","AGREED_START");b.put("reviewDays",3);b.put("recheckDays",2);b.put("reviewStartRule","SUBMISSION");b.put("paymentClause","검수 후 외부 지급 기록");b.put("additionalCosts","자동 추가 비용 없음");b.put("sourceCodeClause","소스와 운영 안내 전달");b.put("defectSupportClause","30일 오류 수정");b.put("cancellationClause","별도 합의");b.put("criteria",d.path("items").valueStream().filter(i->i.path("scopeType").asText().equals("INCLUDED")).map(i->Map.of("requirementId",i.path("requirementId").asText(),"inspectorType","CLIENT","method","검수용 웹에서 직접 실행","expectedResult",i.path("text").asText(),"environmentNote","테스트 계정")).toList());return b;}
 @Test void latestInitialRestoresDirectDraftAndHidesItFromNonParticipants() throws Exception {
  var c = invitation();
  var accepted = accept(c);
  String restore = space(accepted) + "/revisions/latest-initial";
  var empty = c.owner().call("GET", restore, null, null, false);
  ok(empty);
  assertTrue(data(empty).isNull() || data(empty).isMissingNode());
  var saved = save(c, accepted, null);
  var result = c.developer().call("GET", restore, null, null, false);
  ok(result);
  var current = data(result);
  assertEquals(saved.path("revisionId"), current.path("revisionId"));
  assertEquals(saved.path("snapshotHash"), current.path("snapshotHash"));
  assertEquals(c.draft().path("items").get(0).path("itemId"), current.path("items").get(0).path("draftItemId"));
  error(member().call("GET", restore, null, null, false), 404, "RESOURCE_NOT_FOUND");
 }
 @Test void acceptedDirectInvitationCreatesOnlyOneNegotiationWithoutPublicPostingOrApplication()throws Exception{int posts=jdbc.queryForObject("SELECT COUNT(*) FROM postings",Integer.class),apps=jdbc.queryForObject("SELECT COUNT(*) FROM applications",Integer.class);var c=invitation();var a=accept(c);assertEquals("ACCEPTED",a.path("status").asText());assertEquals("INVITATION",jdbc.queryForObject("SELECT target_kind FROM audit_events WHERE workspace_id=? AND event_type='DIRECT_INVITATION_ACCEPTED'",String.class,a.path("workspaceId").asLong()));assertEquals(1,a.path("stateEpoch").asInt());assertEquals(posts,jdbc.queryForObject("SELECT COUNT(*) FROM postings",Integer.class));assertEquals(apps,jdbc.queryForObject("SELECT COUNT(*) FROM applications",Integer.class));assertEquals(2,jdbc.queryForObject("SELECT COUNT(*) FROM workspace_members WHERE workspace_id=?",Integer.class,a.path("workspaceId").asLong()));error(c.developer().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),key(),true),409,"STATE_CONFLICT");}
 @Test void defaultDeadlineIs48HoursAndCustomDeadlineIsPreserved()throws Exception{var c=invitation();double hours=jdbc.queryForObject("SELECT TIMESTAMPDIFF(SECOND,created_at,expires_at)/3600 FROM invitations WHERE id=?",Double.class,c.invitation().path("invitationId").asLong());assertTrue(hours>47.99&&hours<48.01);var d=makeDraft(c.owner());var b=inviteBody(c.developer(),d);String expiry=java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusHours(12).withNano(0).toString();b.put("expiresAt",expiry);var x=c.owner().call("POST","/drafts/"+d.path("draftId").asText()+"/direct-invitations",b,key(),true);assertEquals(201,x.statusCode());assertEquals(java.time.OffsetDateTime.parse(expiry),java.time.OffsetDateTime.parse(data(x).path("expiresAt").asText()));}
 @Test void expiredInvitationCannotCreateWorkspace()throws Exception{var c=invitation();jdbc.update("UPDATE invitations SET expires_at=UTC_TIMESTAMP(6)-INTERVAL 1 SECOND WHERE id=?",c.invitation().path("invitationId").asLong());assertEquals("EXPIRED",data(c.developer().call("GET",inv(c.invitation()),null,null,false)).path("status").asText());error(c.developer().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),key(),true),409,"STATE_CONFLICT");assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM workspaces WHERE source_invitation_id=?",Integer.class,c.invitation().path("invitationId").asLong()));}
 @Test void changedDraftRejectsAcceptanceAndNewInvitationKeepsOriginalSnapshot()throws Exception{var c=invitation();var b=draftBody();b.put("expectedVersion",1);b.put("title","새 의뢰 내용");var x=c.owner().call("PATCH","/drafts/"+c.draft().path("draftId").asText(),b,key(),true);ok(x);error(c.developer().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),key(),true),409,"STALE_REVISION");var fresh=c.owner().call("POST","/drafts/"+c.draft().path("draftId").asText()+"/direct-invitations",inviteBody(c.developer(),data(x)),key(),true);assertEquals(201,fresh.statusCode(),fresh.body());assertEquals("CANCELED",data(c.owner().call("GET",inv(c.invitation()),null,null,false)).path("status").asText());assertSharedDraft(c.draft(),data(c.owner().call("GET",inv(c.invitation()),null,null,false)).path("draftSnapshot"));}
 @Test void acceptedDraftCannotBeEditedOrPublishedAndBothMembersCanReadFrozenScope()throws Exception{var c=invitation();accept(c);var b=draftBody();b.put("expectedVersion",1);error(c.owner().call("PATCH","/drafts/"+c.draft().path("draftId").asText(),b,key(),true),409,"DRAFT_NOT_EDITABLE");error(c.owner().call("POST","/postings",Map.of("draftId",c.draft().path("draftId").asText(),"expectedDraftVersion",1,"recruitDeadline",java.time.OffsetDateTime.now().plusDays(5).toString(),"confirmPublicContent",true),key(),true),409,"DRAFT_NOT_EDITABLE");assertSharedDraft(c.draft(),data(c.developer().call("GET",inv(c.invitation()),null,null,false)).path("draftSnapshot"));}
 @Test void recipientSeesOnlyInvitationTitleUntilExplicitAcceptance() throws Exception {
  var c=invitation();
  var sender=data(c.owner().call("GET",inv(c.invitation()),null,null,false));
  assertSharedDraft(c.draft(),sender.path("draftSnapshot"));
  assertEquals("CLIENT",sender.path("senderSide").asText());
  assertEquals("NEW_AGREEMENT",sender.path("entryMode").asText());
  var preview=data(c.developer().call("GET",inv(c.invitation()),null,null,false));
  assertEquals(c.draft().path("title"),preview.path("draftSnapshot").path("title"));
  assertEquals(1,preview.path("draftSnapshot").size());
  assertTrue(preview.path("draftId").isNull());
  assertTrue(preview.path("draftVersion").isNull());
  assertEquals(sender.path("senderNickname"),preview.path("senderNickname"));
  assertEquals(sender.path("snapshotHash"),preview.path("snapshotHash"));
  var list=data(c.developer().call("GET","/members/me/invitations?box=RECEIVED",null,null,false));
  assertEquals(preview,list.path("items").get(0));
  var accepted=accept(c);
  assertSharedDraft(c.draft(),accepted.path("draftSnapshot"));
  assertSharedDraft(c.draft(),data(c.developer().call("GET",inv(c.invitation()),null,null,false)).path("draftSnapshot"));
 }

 @Test void declinedCanceledAndExpiredInvitationsKeepPrivateDetailsHidden() throws Exception {
  var c=invitation();
  String command=key();
  var decline=c.developer().call("POST",inv(c.invitation())+"/decline",inviteDecision(c.invitation()),command,true);
  ok(decline);
  assertEquals(1,data(decline).path("draftSnapshot").size());
  assertEquals(data(decline),data(c.developer().call("POST",inv(c.invitation())+"/decline",inviteDecision(c.invitation()),command,true)));
  assertSharedDraft(c.draft(),data(c.owner().call("GET",inv(c.invitation()),null,null,false)).path("draftSnapshot"));
  var canceled=invitation();
  ok(canceled.owner().call("POST",inv(canceled.invitation())+"/cancel",inviteDecision(canceled.invitation()),key(),true));
  assertEquals(1,data(canceled.developer().call("GET",inv(canceled.invitation()),null,null,false)).path("draftSnapshot").size());
  var expired=invitation();
  jdbc.update("UPDATE invitations SET expires_at=UTC_TIMESTAMP(6)-INTERVAL 1 SECOND WHERE id=?",expired.invitation().path("invitationId").asLong());
  var expiredPreview=data(expired.developer().call("GET",inv(expired.invitation()),null,null,false));
  assertEquals("EXPIRED",expiredPreview.path("status").asText());
  assertEquals(1,expiredPreview.path("draftSnapshot").size());
 }
 @Test void otherMembersCannotReadOrAcceptAndSenderCannotAccept()throws Exception{var c=invitation();var other=member();error(other.call("GET",inv(c.invitation()),null,null,false),404,"RESOURCE_NOT_FOUND");error(other.call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),key(),true),404,"RESOURCE_NOT_FOUND");error(c.owner().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),key(),true),403,"ACTION_NOT_ALLOWED");}
 @Test void duplicateInvitationAndSelfInvitationAreRejected()throws Exception{var c=invitation();error(c.owner().call("POST","/drafts/"+c.draft().path("draftId").asText()+"/direct-invitations",inviteBody(c.developer(),c.draft()),key(),true),409,"STATE_CONFLICT");var d=makeDraft(c.owner());error(c.owner().call("POST","/drafts/"+d.path("draftId").asText()+"/direct-invitations",inviteBody(c.owner(),d),key(),true),400,"VALIDATION_FAILED");}
 @Test void declineAndCancelAllowNewInvitation()throws Exception{var c=invitation();ok(c.developer().call("POST",inv(c.invitation())+"/decline",inviteDecision(c.invitation()),key(),true));var x=c.owner().call("POST","/drafts/"+c.draft().path("draftId").asText()+"/direct-invitations",inviteBody(c.developer(),c.draft()),key(),true);assertEquals(201,x.statusCode());ok(c.owner().call("POST",inv(data(x))+"/cancel",inviteDecision(data(x)),key(),true));error(c.developer().call("POST",inv(data(x))+"/accept",inviteDecision(data(x)),key(),true),409,"STATE_CONFLICT");}
 @Test void sendReceiveListsArePrivateAndPaginated()throws Exception{var c=invitation();var received=data(c.developer().call("GET","/members/me/invitations?limit=1",null,null,false));assertEquals(c.invitation().path("invitationId"),received.path("items").get(0).path("invitationId"));assertEquals(0,data(c.developer().call("GET","/members/me/invitations?box=SENT",null,null,false)).path("items").size());assertEquals(1,data(c.owner().call("GET","/members/me/invitations?box=SENT",null,null,false)).path("items").size());}
 @Test void repeatedAcceptWithSameKeyReturnsOriginalWorkspace()throws Exception{var c=invitation();String k=key();var first=c.developer().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),k,true);ok(first);assertEquals(data(first),data(c.developer().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),k,true)));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM workspaces WHERE source_invitation_id=?",Integer.class,c.invitation().path("invitationId").asLong()));}
 @Test void csrfAndExactSnapshotHashAreRequired()throws Exception{var c=invitation();error(c.developer().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),key(),false),403,"CSRF_INVALID");error(c.developer().call("POST",inv(c.invitation())+"/accept",Map.of("snapshotHash","0".repeat(64)),key(),true),409,"STALE_REVISION");}
 @Test void obsoleteDraftVersionAndBadDatesAreRejected()throws Exception{var owner=member();var dev=member();var d=makeDraft(owner);var b=inviteBody(dev,d);b.put("expectedDraftVersion",999);error(owner.call("POST","/drafts/"+d.path("draftId").asText()+"/direct-invitations",b,key(),true),409,"STALE_REVISION");b=inviteBody(dev,d);b.put("expiresAt",java.time.OffsetDateTime.now().minusHours(1).toString());error(owner.call("POST","/drafts/"+d.path("draftId").asText()+"/direct-invitations",b,key(),true),400,"VALIDATION_FAILED");}
 @Test void directDraftEditsReplaceAmountAndInvalidateOldConsent()throws Exception{var c=invitation();var a=accept(c);var d=save(c,a,null);var b=directSave(c,a,d);b.put("amountWon",3300000);var x=c.owner().call("PUT",space(a)+"/direct-contract-draft",b,key(),true);ok(x);assertEquals(3300000,data(x).path("totalAmountWon").asLong());error(c.owner().call("PUT",space(a)+"/direct-contract-draft",b,key(),true),409,"STALE_REVISION");var f=complete(new Flow(new Case(c.owner(),c.developer(),c.draft(),json.createObjectNode()),a,data(x)));var pending=submit(f,proposal(f));var copied=c.owner().call("POST",draftPath(f.draft())+"/copy",Map.of("expectedEpoch",pending.path("stateEpoch").asLong()),key(),true);assertEquals(201,copied.statusCode(),copied.body());error(c.developer().call("POST",pp(pending)+"/accept",decision(pending),key(),true),409,"STALE_REVISION");}
 @Test void onlyClientCanSaveAndEveryOriginalItemMustBeAccountedFor()throws Exception{var c=invitation();var a=accept(c);error(c.developer().call("PUT",space(a)+"/direct-contract-draft",directSave(c,a,null),key(),true),404,"RESOURCE_NOT_FOUND");var b=directSave(c,a,null);b.put("items",List.of(Map.of("draftItemId","unknown","text","잘못된 항목","scopeType","INCLUDED")));error(c.owner().call("PUT",space(a)+"/direct-contract-draft",b,key(),true),400,"VALIDATION_FAILED");}
 @Test void immutableDirectSnapshotCannotBeRewrittenInDatabase()throws Exception{var c=invitation();assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("UPDATE direct_invitation_bases SET snapshot_hash=? WHERE invitation_id=?","0".repeat(64),c.invitation().path("invitationId").asLong()));}
 @Test void fullDirectPathPreservesChangedContractCorrectionReinspectionAndSettlement()throws Exception{var r=ready(true);var s=open(r);assertEquals(3210000,s.path("agreedTotalWon").asLong());s=settled(r,received(r,pay(r,s,3210000,null),"CONFIRM",null));var done=closed(r,s);var summary=done.path("summary");assertEquals("CLOSED_NORMAL",summary.path("phase").asText());assertEquals(2,summary.path("contracts").size());assertEquals(2,summary.path("inspections").size());assertEquals(2,summary.path("deliveries").size());assertEquals(0,summary.path("automaticCorrectionFeeWon").asLong());assertTrue(summary.path("requests").valueStream().filter(x->x.path("kind").asText().equals("CHANGE")).allMatch(x->x.path("status").asText().equals("DONE")));var request=aiScope.prepare(new AgreementDtos.Confirmed(r.a().agreement().path("workspaceId").asText(),r.a().agreement().path("revisionId").asText(),r.a().agreement().path("versionNo").asInt(),r.a().agreement().path("snapshotHash").asText(),java.time.OffsetDateTime.parse(r.a().agreement().path("confirmedAt").asText()),r.a().agreement().path("contract"),List.of()));assertNotNull(request);assertEquals(done,data(r.a().flow().c().developer().call("GET",cp(r),null,null,false)));}
 @Autowired ReviewGuideService guideService;@Autowired com.ssafy.scope.consultation.AiConsultHttpClient aiHttp;@Autowired ReviewGuideValidator guideValidator;
 @Test void directContractReviewGuideUsesUnchangedV3WireAndExactConfirmedCriteria()throws Exception{var a=changed();var i=reviewing(a);long run=guide(a,i);var claimed=guideService.claim(run);assertNotNull(claimed);var response=aiHttp.execute(claimed.bytes(),claimed.hash());assertEquals(200,response.httpStatus());guideService.finish(run,guideValidator.validate(response.body(),claimed.request()),null,response.modelName());var result=guideResult(a,run,"SUCCEEDED");assertEquals("java-ai-handoff-v3.0.0",claimed.request().path("schema_version").asText());assertEquals(a.agreement().path("revisionId").asText(),claimed.request().path("payload").path("agreement").path("revision_id").asText());var out=Path.of("target/direct-contract-fixtures");Files.createDirectories(out);Files.write(out.resolve("REVIEW_GUIDE_request.json"),claimed.bytes());Files.write(out.resolve("REVIEW_GUIDE_response.json"),response.body());assertFalse(result.path("result").isNull());}
 @Test void concurrentAcceptanceCreatesOneWorkspace()throws Exception{var c=invitation();var start=new CountDownLatch(1);var pool=Executors.newFixedThreadPool(2);try{var one=pool.submit(()->{start.await();return c.developer().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),key(),true);});var two=pool.submit(()->{start.await();return c.developer().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),key(),true);});start.countDown();var statuses=new ArrayList<>(List.of(one.get().statusCode(),two.get().statusCode()));Collections.sort(statuses);assertEquals(List.of(200,409),statuses);assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM workspaces WHERE source_invitation_id=?",Integer.class,c.invitation().path("invitationId").asLong()));}finally{pool.shutdownNow();}}
 @Test void archivedOrRestrictedCounterpartCannotBeAccepted()throws Exception{var c=invitation();jdbc.update("UPDATE members SET status='RESTRICTED' WHERE id=?",c.owner().id);error(c.developer().call("POST",inv(c.invitation())+"/accept",inviteDecision(c.invitation()),key(),true),409,"STALE_REVISION");}

 @Autowired ContractDraftService directContracts;
 @Test void removedWorkspaceMembershipAlsoBlocksDirectAiWorkerAccess()throws Exception{var c=invitation();var a=accept(c);long space=a.path("workspaceId").asLong();assertNotNull(directContracts.workerLock(space,c.owner().id));jdbc.update("DELETE FROM workspace_members WHERE workspace_id=? AND member_id=?",space,c.owner().id);assertNull(directContracts.workerLock(space,c.owner().id));}
}
