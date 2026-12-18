package com.ssafy.scope.agreement;
import java.net.*;import java.net.http.*;import java.nio.file.*;import java.util.*;import java.util.concurrent.*;
import org.junit.jupiter.api.*;import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;import org.springframework.beans.factory.annotation.*;import org.springframework.boot.test.context.SpringBootTest;import org.springframework.jdbc.core.JdbcTemplate;import org.springframework.test.context.DynamicPropertyRegistry;import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_CONTRACT_DRAFT_INTEGRATION",matches="true")
class ContractDraftHttpIntegrationTest {
 @DynamicPropertySource static void props(DynamicPropertyRegistry r){r.add("app.ai.worker.enabled",()->false);}
 @Value("${local.server.port}")int port;@Autowired JdbcTemplate jdbc;@Autowired JsonMapper json;final List<Long> created=new ArrayList<>();
 @BeforeEach void setup(){assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));}
 @AfterEach void cleanup(){for(long id:created)jdbc.update("UPDATE members SET status='WITHDRAWN',auth_version=auth_version+1 WHERE id=?",id);}
    class Browser {final HttpClient http=HttpClient.newBuilder().cookieHandler(new CookieManager(null,CookiePolicy.ACCEPT_ALL)).build();String token;long id;
        HttpResponse<String> call(String method,String path,Object body,String key,boolean csrf)throws Exception{var b=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1"+path)).timeout(java.time.Duration.ofSeconds(20)).header("Content-Type","application/json");if(key!=null)b.header("Idempotency-Key",key);if(csrf&&token!=null)b.header("X-CSRF-TOKEN",token);return http.send(b.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body))).build(),HttpResponse.BodyHandlers.ofString());}
        void token()throws Exception{token=data(call("GET","/csrf",null,null,false)).path("token").asText();}}
    Browser member()throws Exception{var b=new Browser();String login="m_"+UUID.randomUUID().toString().replace("-","").substring(0,12);b.token();var r=b.call("POST","/members",Map.of("loginId",login,"nickname",login,"password","Synthetic-matching-password!","termsVersion","dev-v1","privacyVersion","dev-v3"),null,true);ok(r);b.id=data(r).path("memberId").asLong();created.add(b.id);ok(b.call("POST","/sessions",Map.of("loginId",login,"password","Synthetic-matching-password!"),null,true));b.token();return b;}
    JsonNode data(HttpResponse<String> r){return json.readTree(r.body()).path("data");}void ok(HttpResponse<String> r){assertEquals(200,r.statusCode(),r.body());}void error(HttpResponse<String> r,int status,String code){assertEquals(status,r.statusCode(),r.body());assertEquals(code,json.readTree(r.body()).path("error").path("code").asText());}String key(){return UUID.randomUUID().toString();}
    Map<String,Object> profile(long version,boolean publicFlag){return new LinkedHashMap<>(Map.of("headline","메뉴·예약 웹 개발","bio","합성 검증용 프로필","field","WEB","skills",List.of(),"matchingOptIn",publicFlag,"isPublic",publicFlag,"availableForNewWork",publicFlag,"expectedRowVersion",version,"consentVersion","profile-dev-v1"));}
    void profile(Browser b,boolean publicFlag)throws Exception{
        if(publicFlag) com.ssafy.scope.profile.ProfileFixtures.publish(b::call,jdbc,profile(0,true));
        else ok(b.call("PUT","/members/me/profile",profile(0,false),key(),true));
    }
    JsonNode posting(Browser owner)throws Exception{var body=new LinkedHashMap<String,Object>();body.put("title","합성 매칭 검증 "+key());body.put("brief","손님용 메뉴·예약 웹사이트 의뢰");body.put("items",List.of(Map.of("kind","FEATURE","audience","CUSTOMER","title","메뉴 소개","text","메뉴와 가격 표시","state","KNOWN"),Map.of("kind","CONDITION","audience","OWNER","title","예약 간격","text","","state","UNDECIDED")));body.put("budgetMode","NEGOTIABLE");body.put("budgetAmountWon",null);body.put("deadlineMode","NEGOTIABLE");body.put("desiredCompletionDate",null);var d=owner.call("POST","/drafts",body,key(),true);ok(d);var p=owner.call("POST","/postings",Map.of("draftId",data(d).path("draftId").asText(),"expectedDraftVersion",1,"recruitDeadline",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(10).toString(),"confirmPublicContent",true),key(),true);assertEquals(201,p.statusCode(),p.body());return data(p);}
    Map<String,Object> proposal(JsonNode p,JsonNode invitation){var x=new LinkedHashMap<String,Object>();x.put("postingRevisionId",p.path("postingRevisionId").asText());x.put("invitationId",invitation==null?null:invitation.path("invitationId").asText());x.put("quoteAmountWon",3000000L);x.put("durationDays",21);x.put("availableStartDate",null);x.put("answers",List.of(Map.of("itemId",p.path("items").get(0).path("itemId").asText(),"state","INCLUDED","text","메뉴·가격을 보여주는 화면을 구현합니다.")));x.put("workPlan","메뉴 화면과 사장님 관리 화면을 순서대로 개발합니다.");x.put("additionalCosts","문자·도메인·서버 비용은 별도입니다.");return x;}
    HttpResponse<String> apply(Browser dev,JsonNode p,Map<String,Object> body,String k)throws Exception{return dev.call("POST","/postings/"+p.path("postingId").asText()+"/applications",body,k,true);}
    record Case(Browser owner,Browser developer,JsonNode posting,JsonNode application) {}
    Case scenario()throws Exception{var owner=member();var developer=member();profile(developer,false);var p=posting(owner);var r=apply(developer,p,proposal(p,null),key());assertEquals(201,r.statusCode(),r.body());return new Case(owner,developer,p,data(r));}
    String appPath(Case c){return "/applications/"+c.application().path("applicationId").asText();}
    Map<String,Object> askBody(Case c,Long run){var x=new LinkedHashMap<String,Object>();x.put("expectedApplicationVersion",c.application().path("rowVersion").asLong());x.put("postingRevisionId",c.posting().path("postingRevisionId").asText());x.put("applicationRevisionId",c.application().path("applicationRevisionId").asText());x.put("itemId",c.posting().path("items").get(1).path("itemId").asText());x.put("question","예약 간격·관리 범위를 알려 주세요. 😀");if(run!=null)x.put("aiRunId",Long.toString(run));return x;}
    JsonNode ask(Case c,Long run)throws Exception{var r=c.owner().call("POST",appPath(c)+"/clarifications",askBody(c,run),key(),true);assertEquals(201,r.statusCode(),r.body());return data(r);}
    Map<String,Object> replyBody(Case c,JsonNode thread,long amount,int days){return Map.of("expectedVersion",thread.path("thread").path("rowVersion").asLong(),"expectedApplicationVersion",c.application().path("rowVersion").asLong(),"postingRevisionId",c.posting().path("postingRevisionId").asText(),"applicationRevisionId",c.application().path("applicationRevisionId").asText(),"answer","사장님이 간격을 정하고 예약을 관리합니다.","proposedTerm","30분 간격으로 예약하고 사장님이 승인합니다. 😀","additionalAmountWon",amount,"additionalDays",days);}
    String threadPath(JsonNode t){return "/clarifications/"+t.path("thread").path("threadId").asText();}
    Case refresh(Case c)throws Exception{return new Case(c.owner(),c.developer(),data(c.owner().call("GET","/postings/"+c.posting().path("postingId").asText(),null,null,false)),data(c.owner().call("GET",appPath(c),null,null,false)));}
    void newApplicationRevision(Case c){long old=c.application().path("applicationRevisionId").asLong();jdbc.update("INSERT INTO application_revisions(created_at,posting_id,application_id,posting_revision_id,revision_no,quote_amount,duration_days,available_start,scope_json,profile_snapshot_json,snapshot_hash,submitted_at) SELECT UTC_TIMESTAMP(6),posting_id,application_id,posting_revision_id,revision_no+1,quote_amount,duration_days,available_start,scope_json,profile_snapshot_json,snapshot_hash,UTC_TIMESTAMP(6) FROM application_revisions WHERE id=?",old);long rev=jdbc.queryForObject("SELECT MAX(id) FROM application_revisions WHERE application_id=?",Long.class,c.application().path("applicationId").asLong());jdbc.update("UPDATE applications SET current_revision_id=?,row_version=row_version+1 WHERE id=?",rev,c.application().path("applicationId").asLong());}
    void newPostingRevision(Case c){long old=c.posting().path("postingRevisionId").asLong();jdbc.update("INSERT INTO posting_revisions(created_at,posting_id,revision_no,title,service_type,development_type,budget_type,budget_min,budget_max,desired_days,public_scope_json,snapshot_hash,deadline_mode,desired_completion_date) SELECT UTC_TIMESTAMP(6),posting_id,revision_no+1,title,service_type,development_type,budget_type,budget_min,budget_max,desired_days,public_scope_json,snapshot_hash,deadline_mode,desired_completion_date FROM posting_revisions WHERE id=?",old);long rev=jdbc.queryForObject("SELECT MAX(id) FROM posting_revisions WHERE posting_id=?",Long.class,c.posting().path("postingId").asLong());jdbc.update("INSERT INTO posting_items(posting_id,posting_revision_id,item_key,item_type,audience,title,requirement_text,knowledge_state,scope_state) SELECT posting_id,?,item_key,item_type,audience,title,requirement_text,knowledge_state,scope_state FROM posting_items WHERE posting_revision_id=?",rev,old);jdbc.update("UPDATE postings SET current_revision_id=?,row_version=row_version+1 WHERE id=?",rev,c.posting().path("postingId").asLong());}

 Map<String,Object> offerBody(Case c){return new LinkedHashMap<>(Map.of("applicationId",c.application().path("applicationId").asText(),"applicationRevisionId",c.application().path("applicationRevisionId").asText(),"postingRevisionId",c.posting().path("postingRevisionId").asText(),"expectedApplicationVersion",c.application().path("rowVersion").asLong(),"expectedPostingVersion",c.posting().path("rowVersion").asLong(),"expiresAt",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(2).toString()));}
 String offers(Case c){return "/postings/"+c.posting().path("postingId").asText()+"/selection-offers";}
 JsonNode offer(Case c)throws Exception{var r=c.owner().call("POST",offers(c),offerBody(c),key(),true);assertEquals(201,r.statusCode(),r.body());return data(r);}
 Map<String,Object> acceptBody(Case c){return Map.of("expectedApplicationVersion",c.application().path("rowVersion").asLong(),"applicationRevisionId",c.application().path("applicationRevisionId").asText(),"postingRevisionId",c.posting().path("postingRevisionId").asText());}
 String offerPath(JsonNode o){return "/selection-offers/"+o.path("offerId").asText();}
 String space(JsonNode o){return "/workspaces/"+o.path("workspaceId").asText();}
 JsonNode accepted(Case c)throws Exception{var o=offer(c);var r=c.developer().call("POST",offerPath(o)+"/accept",acceptBody(c),key(),true);ok(r);return data(r);}
 Map<String,Object> createBody(Case c,long epoch){var b=new LinkedHashMap<String,Object>(acceptBody(c));b.put("expectedEpoch",epoch);return b;}
 JsonNode draft(Case c,JsonNode o)throws Exception{var r=c.owner().call("POST",space(o)+"/revisions",createBody(refresh(c),1),key(),true);assertEquals(201,r.statusCode(),r.body());return data(r);}
 JsonNode answered(Case c,JsonNode t,long amount,int days)throws Exception{var r=c.developer().call("POST",threadPath(t)+"/replies",replyBody(refresh(c),t,amount,days),key(),true);assertEquals(201,r.statusCode(),r.body());return data(r);}
 Map<String,Object> selection(JsonNode t){return Map.of("replyId",t.path("thread").path("latestReply").path("replyId").asText(),"expectedThreadVersion",t.path("thread").path("rowVersion").asLong(),"finalText","예약 간격30분·사장님 승인 😀","scopeType","INCLUDED");}
 Map<String,Object> applyBody(Case c,JsonNode d,List<Object> selections){var b=new LinkedHashMap<String,Object>(createBody(c,d.path("stateEpoch").asLong()));b.put("candidateRevisionId",d.path("revisionId").asText());b.put("expectedDraftVersion",d.path("rowVersion").asLong());b.put("selections",selections);return b;}
 String applyPath(JsonNode o){return space(o)+"/clarification-applications";}
 String draftPath(JsonNode d){return "/workspaces/"+d.path("workspaceId").asText()+"/revisions/"+d.path("revisionId").asText();}
 JsonNode applySet(Case c,JsonNode o,JsonNode d,List<Object> selected)throws Exception{var r=c.owner().call("POST",applyPath(o),applyBody(refresh(c),d,selected),key(),true);ok(r);return data(r);}
 @Test void onlyCurrentPendingSelectionAppearsInEachPartysApplicationList() throws Exception {
  var c = scenario();
  var outsider = member();
  String mine = "/members/me/applications";
  String received = "/postings/" + c.posting().path("postingId").asText() + "/applications";
  profile(outsider, false);
  var other = apply(outsider, c.posting(), proposal(c.posting(), null), key());
  assertEquals(201, other.statusCode(), other.body());
  var initial = c.developer().call("GET", mine, null, null, false);
  ok(initial);
  assertTrue(data(initial).path("items").get(0).path("pendingSelection").isNull());

  var pending = offer(c);
  var developerList = c.developer().call("GET", mine, null, null, false);
  var clientList = c.owner().call("GET", received + "?limit=1", null, null, false);
  ok(developerList);
  ok(clientList);
  var developerRow = data(developerList).path("items").get(0);
  assertEquals("SUBMITTED", developerRow.path("status").asText());
  assertEquals(pending.path("offerId"), developerRow.path("pendingSelection").path("offerId"));
  assertEquals(pending.path("expiresAt"), developerRow.path("pendingSelection").path("expiresAt"));
  var otherRow = data(clientList).path("items").get(0);
  assertEquals(data(other).path("applicationId"), otherRow.path("applicationId"));
  assertTrue(otherRow.path("pendingSelection").isNull());
  var next = c.owner().call("GET", received + "?cursor=" + data(clientList).path("nextCursor").asText(), null, null, false);
  ok(next);
  assertEquals(developerRow.path("pendingSelection"), data(next).path("items").get(0).path("pendingSelection"));
  var otherList = outsider.call("GET", mine, null, null, false);
  ok(otherList);
  assertTrue(data(otherList).path("items").get(0).path("pendingSelection").isNull());
  error(outsider.call("GET", received, null, null, false), 404, "RESOURCE_NOT_FOUND");

  jdbc.update("UPDATE selection_offers SET expires_at=UTC_TIMESTAMP(6)-INTERVAL 1 SECOND WHERE id=?",
          pending.path("offerId").asLong());
  var expiredList = c.developer().call("GET", mine, null, null, false);
  ok(expiredList);
  assertTrue(data(expiredList).path("items").get(0).path("pendingSelection").isNull());
  assertEquals("PENDING", jdbc.queryForObject("SELECT status FROM selection_offers WHERE id=?",
          String.class, pending.path("offerId").asLong()));
 }
 @Test void selectionRequestNotifiesApplicantOnceAndKeepsRequestPending() throws Exception {
  var c = scenario();
  var requestKey = key();
  var body = offerBody(c);
  var created = c.owner().call("POST", offers(c), body, requestKey, true);
  assertEquals(201, created.statusCode(), created.body());
  var replay = c.owner().call("POST", offers(c), body, requestKey, true);
  assertEquals(201, replay.statusCode(), replay.body());
  var offer = data(created);
  assertEquals(offer, data(replay));
  assertEquals("PENDING", offer.path("status").asText());
  assertTrue(offer.path("workspaceId").isNull());

  var list = c.developer().call("GET", "/notifications", null, null, false);
  ok(list);
  var items = data(list).path("items");
  assertEquals(1, items.size());
  var notice = items.get(0);
  assertEquals("SELECTION_OFFER_RECEIVED:" + offer.path("offerId").asText(), notice.path("eventKey").asText());
  assertEquals("APPLICATION", notice.path("targetKind").asText());
  assertEquals(offer.path("applicationId"), notice.path("targetId"));
  var latest = c.developer().call("GET", appPath(c) + "/latest-selection-offer", null, null, false);
  ok(latest);
  assertEquals(offer.path("offerId"), data(latest).path("offerId"));
  var other = member();
  var otherList = other.call("GET", "/notifications", null, null, false);
  ok(otherList);
  assertTrue(data(otherList).path("items").isEmpty());
  error(other.call("POST", "/notifications/" + notice.path("id").asText() + "/read", null, null, true), 404, "RESOURCE_NOT_FOUND");
 }
 @Test void latestSelectionOfferShowsOnlyApplicantAndPostingOwner() throws Exception {
  var c=scenario();
  var path=appPath(c)+"/latest-selection-offer";
  var empty=c.owner().call("GET",path,null,null,false);ok(empty);
  assertTrue(data(empty).isNull() || data(empty).isMissingNode());
  var created=offer(c);
  var owner=c.owner().call("GET",path,null,null,false);ok(owner);
  var applicant=c.developer().call("GET",path,null,null,false);ok(applicant);
  assertEquals(created.path("offerId"),data(owner).path("offerId"));
  assertEquals(data(owner),data(applicant));
  error(member().call("GET",path,null,null,false),404,"RESOURCE_NOT_FOUND");
 }
 @Test void selectionNeedsDeveloperAcceptanceAndCreatesOnlyOneWorkspace() throws Exception {
  var c = scenario();
  var offered = offer(c);
  var outsider = member();
  assertTrue(offered.path("workspaceId").isNull());
  String path = offerPath(offered) + "/accept";
  error(c.owner().call("POST", path, acceptBody(c), key(), true), 403, "ACTION_NOT_ALLOWED");

  String commandKey = key();
  var response = c.developer().call("POST", path, acceptBody(c), commandKey, true);
  ok(response);
  var accepted = data(response);
  assertEquals("ACCEPTED", accepted.path("status").asText());
  assertFalse(accepted.path("workspaceId").isNull());
  assertEquals(accepted, data(c.developer().call("POST", path, acceptBody(c), commandKey, true)));
  assertEquals(2, jdbc.queryForObject("SELECT COUNT(*) FROM workspace_members WHERE workspace_id=?",
          Integer.class, accepted.path("workspaceId").asLong()));
  assertEquals("MATCHED", refresh(c).posting().path("status").asText());
  String event = "SELECTION_OFFER_ACCEPTED:" + accepted.path("offerId").asText() + ":" + accepted.path("workspaceId").asText();
  assertSelectionNotice(c.owner(), c.developer(), outsider, event, accepted.path("applicationId"));
 }
 @Test void offerIsPrivateVersionedIdempotentAndExclusive()throws Exception{var c=scenario();String k=key();var body=offerBody(c);var r=c.owner().call("POST",offers(c),body,k,true);assertEquals(201,r.statusCode(),r.body());assertEquals(data(r),data(c.owner().call("POST",offers(c),body,k,true)));error(c.owner().call("POST",offers(c),offerBody(c),key(),true),409,"STATE_CONFLICT");var other=member();error(other.call("GET",offerPath(data(r)),null,null,false),404,"RESOURCE_NOT_FOUND");var stale=scenario();var bad=offerBody(stale);var distant=offerBody(stale);distant.put("expiresAt","+10000-01-01T00:00:00Z");error(stale.owner().call("POST",offers(stale),distant,key(),true),400,"VALIDATION_FAILED");bad.put("expectedApplicationVersion",0);error(stale.owner().call("POST",offers(stale),bad,key(),true),409,"STALE_REVISION");}
 @Test void expiredSelectionDoesNotAutoAcceptAndSlotCanBeReused()throws Exception{var c=scenario();var o=offer(c);jdbc.update("UPDATE selection_offers SET expires_at=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 SECOND) WHERE id=?",o.path("offerId").asLong());var r=c.owner().call("GET",offerPath(o),null,null,false);ok(r);assertEquals("EXPIRED",data(r).path("status").asText());error(c.developer().call("POST",offerPath(o)+"/accept",acceptBody(c),key(),true),409,"STATE_CONFLICT");assertTrue(offer(c).path("workspaceId").isNull());}
 @Test void declineAndCancelHaveSeparateRolesAndReleaseSlot() throws Exception {
  var c = scenario();
  var outsider = member();
  var first = offer(c);
  String decline = offerPath(first) + "/decline";
  error(c.owner().call("POST", decline, null, key(), true), 403, "ACTION_NOT_ALLOWED");
  String declineKey = key();
  var declined = c.developer().call("POST", decline, null, declineKey, true);
  ok(declined);
  assertEquals(data(declined), data(c.developer().call("POST", decline, null, declineKey, true)));
  assertTrue(data(declined).path("workspaceId").isNull());
  assertSelectionNotice(c.owner(), c.developer(), outsider,
          "SELECTION_OFFER_DECLINED:" + first.path("offerId").asText() + ":" + first.path("postingId").asText(),
          first.path("applicationId"));

  var second = offer(c);
  String cancel = offerPath(second) + "/cancel";
  error(c.developer().call("POST", cancel, null, key(), true), 404, "RESOURCE_NOT_FOUND");
  String cancelKey = key();
  var canceled = c.owner().call("POST", cancel, null, cancelKey, true);
  ok(canceled);
  assertEquals(data(canceled), data(c.owner().call("POST", cancel, null, cancelKey, true)));
  assertTrue(data(canceled).path("workspaceId").isNull());
  assertSelectionNotice(c.developer(), c.owner(), outsider,
          "SELECTION_OFFER_CANCELED:" + second.path("offerId").asText(), second.path("applicationId"));

  assertEquals("PENDING", offer(c).path("status").asText());
  assertEquals("DECLINED", data(c.owner().call("GET", offerPath(first), null, null, false)).path("status").asText());
  assertEquals("CANCELED", data(c.developer().call("GET", offerPath(second), null, null, false)).path("status").asText());
 }

 private void assertSelectionNotice(Browser recipient, Browser actor, Browser outsider, String event, JsonNode application) throws Exception {
  var notices = selectionNotices(recipient, event);
  assertEquals(1, notices.size());
  assertEquals("APPLICATION", notices.getFirst().path("targetKind").asText());
  assertEquals(application, notices.getFirst().path("targetId"));
  assertTrue(selectionNotices(actor, event).isEmpty());
  assertTrue(selectionNotices(outsider, event).isEmpty());
 }

 private List<JsonNode> selectionNotices(Browser viewer, String event) throws Exception {
  var response = viewer.call("GET", "/notifications", null, null, false);
  ok(response);
  return data(response).path("items").valueStream().filter(row -> event.equals(row.path("eventKey").asText())).toList();
 }
 @Test void revisedPostingOrApplicationPreventsAcceptingOldSelection()throws Exception{for(boolean post:List.of(true,false)){var c=scenario();var o=offer(c);if(post)newPostingRevision(c);else newApplicationRevision(c);error(c.developer().call("POST",offerPath(o)+"/accept",acceptBody(c),key(),true),409,"STALE_REVISION");assertTrue(data(c.owner().call("GET",offerPath(o),null,null,false)).path("workspaceId").isNull());}}
 @Test void initialDraftPreservesOriginalQuoteAndUndecidedCondition()throws Exception{var c=scenario();var o=accepted(c);var d=draft(c,o);assertEquals("DRAFT",d.path("status").asText());assertEquals(3000000,d.path("totalAmountWon").asLong());assertEquals(21,d.path("durationDays").asInt());assertEquals("DEFERRED",d.path("items").get(1).path("scopeType").asText());assertEquals("UNANSWERED",d.path("items").get(1).path("originalAnswerState").asText());assertTrue(d.path("items").get(1).path("replyId").isNull());assertTrue(d.path("basisCurrent").asBoolean());assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM proposals WHERE workspace_id=?",Integer.class,d.path("workspaceId").asLong()));}
 @Test void chosenCurrentReplyChangesDraftOnlyAndPersistsOrigins()throws Exception{var c=scenario();var t=ask(c,null);var a=answered(c,t,10000,2);var o=accepted(refresh(c));var d=draft(c,o);var r=applySet(c,o,d,List.of(selection(a)));assertEquals(3010000,r.path("totalAmountWon").asLong());assertEquals(23,r.path("durationDays").asInt());assertEquals(a.path("thread").path("latestReply").path("replyId"),r.path("items").get(1).path("replyId"));assertEquals("INCLUDED",r.path("items").get(1).path("scopeType").asText());assertEquals(3000000,refresh(c).application().path("quoteAmountWon").asLong());assertEquals("UNANSWERED",refresh(c).application().path("answers").get(1).path("state").asText());var out=Path.of("target/contract-draft-fixtures");Files.createDirectories(out);Files.writeString(out.resolve("selected-draft.json"),json.writeValueAsString(r));}
 @Test void duplicateSendAndNewKeyReapplyNeverDoubleCharge()throws Exception{var c=scenario();var a=answered(c,ask(c,null),10000,2);var o=accepted(refresh(c));var d=draft(c,o);var body=applyBody(refresh(c),d,List.of(selection(a)));String k=key();var first=c.owner().call("POST",applyPath(o),body,k,true);ok(first);assertEquals(data(first),data(c.owner().call("POST",applyPath(o),body,k,true)));var again=applySet(c,o,data(first),List.of(selection(a)));assertEquals(3010000,again.path("totalAmountWon").asLong());assertEquals(23,again.path("durationDays").asInt());assertEquals(data(first).path("snapshotHash"),again.path("snapshotHash"));assertEquals(2,jdbc.queryForObject("SELECT COUNT(*) FROM audit_events WHERE workspace_id=? AND event_type='CONTRACT_CLARIFICATIONS_REPLACED'",Integer.class,d.path("workspaceId").asLong()));}
 @Test void replacingLatestReplySubtractsPreviousDeltaAndUnselectRestoresBase()throws Exception{var c=scenario();var a=answered(c,ask(c,null),10000,3);var o=accepted(refresh(c));var d=applySet(c,o,draft(c,o),List.of(selection(a)));var latest=answered(c,a,5000,1);var read=c.owner().call("GET",draftPath(d),null,null,false);ok(read);assertFalse(data(read).path("basisCurrent").asBoolean());d=applySet(c,o,d,List.of(selection(latest)));assertEquals(3005000,d.path("totalAmountWon").asLong());assertEquals(22,d.path("durationDays").asInt());d=applySet(c,o,d,List.of());assertEquals(3000000,d.path("totalAmountWon").asLong());assertEquals(21,d.path("durationDays").asInt());assertEquals("DEFERRED",d.path("items").get(1).path("scopeType").asText());assertTrue(d.path("items").get(1).path("replyId").isNull());}
 @Test void oldApplicationVersionOrOldReplyCannotBeApplied()throws Exception{var c=scenario();var a=answered(c,ask(c,null),10000,1);var o=accepted(refresh(c));var d=draft(c,o);var before=refresh(c);answered(c,a,5000,1);error(c.owner().call("POST",applyPath(o),applyBody(before,d,List.of(selection(a))),key(),true),409,"STALE_REVISION");error(c.owner().call("POST",applyPath(o),applyBody(refresh(c),d,List.of(selection(a))),key(),true),409,"STALE_REVISION");assertEquals(d.path("snapshotHash"),data(c.owner().call("GET",draftPath(d),null,null,false)).path("snapshotHash"));}
 @Test void staleDraftOrWorkspaceEpochCannotOverwriteAndWholeSetIsAtomic()throws Exception{var c=scenario();var a=answered(c,ask(c,null),1000,1);var o=accepted(refresh(c));var d=draft(c,o);var applied=applySet(c,o,d,List.of(selection(a)));error(c.owner().call("POST",applyPath(o),applyBody(refresh(c),d,List.of()),key(),true),409,"STALE_REVISION");assertEquals(applied,data(c.developer().call("GET",draftPath(d),null,null,false)));}
 @Test void wrongPartyAndDifferentApplicationsReplyAreRejectedWithoutMutation()throws Exception{var c=scenario();var o=accepted(c);var d=draft(c,o);error(c.developer().call("POST",applyPath(o),applyBody(refresh(c),d,List.of()),key(),true),404,"RESOURCE_NOT_FOUND");var stranger=member();error(stranger.call("GET",draftPath(d),null,null,false),404,"RESOURCE_NOT_FOUND");var other=scenario();var a=answered(other,ask(other,null),1,1);error(c.owner().call("POST",applyPath(o),applyBody(refresh(c),d,List.of(selection(a))),key(),true),404,"RESOURCE_NOT_FOUND");assertEquals(d,data(c.owner().call("GET",draftPath(d),null,null,false)));}
 @Test void samePostingItemCannotBeChargedTwiceEvenAcrossDifferentThreads()throws Exception{var c=scenario();var a=answered(c,ask(c,null),1000,1);var b=answered(c,ask(refresh(c),null),2000,2);var o=accepted(refresh(c));var d=draft(c,o);error(c.owner().call("POST",applyPath(o),applyBody(refresh(c),d,List.of(selection(a),selection(b))),key(),true),400,"VALIDATION_FAILED");assertEquals(d,data(c.owner().call("GET",draftPath(d),null,null,false)));}
 @Test void canceledQuestionCannotEnterDraft()throws Exception{var c=scenario();var a=answered(c,ask(c,null),1000,1);var o=accepted(refresh(c));var d=draft(c,o);ok(c.owner().call("POST",threadPath(a)+"/cancel",Map.of("expectedVersion",2),key(),true));error(c.owner().call("POST",applyPath(o),applyBody(refresh(c),d,List.of(selection(a))),key(),true),409,"STALE_REVISION");}
 @Test void immutableRevisionChangesBlockContractApply()throws Exception{for(boolean posting:List.of(true,false)){var c=scenario();var o=accepted(c);var d=draft(c,o);if(posting)newPostingRevision(c);else newApplicationRevision(c);var now=new Case(c.owner(),c.developer(),c.posting(),data(c.owner().call("GET",appPath(c),null,null,false)));error(c.owner().call("POST",applyPath(o),applyBody(now,d,List.of()),key(),true),409,"STALE_REVISION");}}
 @Test void closedNegotiationOrRestrictedAccountCannotChangeDraft()throws Exception{var c=scenario();var o=accepted(c);var d=draft(c,o);jdbc.update("UPDATE workspaces SET phase='NEGOTIATION_CLOSED',state_epoch=state_epoch+1 WHERE id=?",d.path("workspaceId").asLong());error(c.owner().call("POST",applyPath(o),applyBody(refresh(c),d,List.of()),key(),true),409,"STATE_CONFLICT");var other=scenario();var oo=accepted(other);var dd=draft(other,oo);jdbc.update("UPDATE members SET status='RESTRICTED' WHERE id=?",other.owner().id);error(other.owner().call("POST",applyPath(oo),applyBody(other,dd,List.of()),key(),true),403,"NEW_TRADE_NOT_ALLOWED");}
 @Test void inputValidationAndMoneyOverflowRollBackAllChanges()throws Exception{var c=scenario();var a=answered(c,ask(c,null),999999999999999L,1);var o=accepted(refresh(c));var d=draft(c,o);error(c.owner().call("POST",applyPath(o),applyBody(refresh(c),d,List.of(selection(a))),key(),true),400,"VALIDATION_FAILED");assertEquals(d,data(c.owner().call("GET",draftPath(d),null,null,false)));var body=applyBody(refresh(c),d,List.of(selection(a)));error(c.owner().call("POST",applyPath(o),body,key(),false),403,"CSRF_INVALID");}
 @Test void concurrentApplySucceedsOnceWithoutPartialOrigins()throws Exception{var c=scenario();var a=answered(c,ask(c,null),10000,2);var o=accepted(refresh(c));var d=draft(c,o);var body=applyBody(refresh(c),d,List.of(selection(a)));var pool=Executors.newFixedThreadPool(2);try{var x=pool.submit(()->c.owner().call("POST",applyPath(o),body,key(),true));var y=pool.submit(()->c.owner().call("POST",applyPath(o),body,key(),true));var codes=List.of(x.get().statusCode(),y.get().statusCode());assertTrue(codes.contains(200)&&codes.contains(409));var read=data(c.owner().call("GET",draftPath(d),null,null,false));assertEquals(3010000,read.path("totalAmountWon").asLong());assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM revision_item_origins WHERE revision_id=? AND reply_id IS NOT NULL",Integer.class,d.path("revisionId").asLong()));}finally{pool.shutdownNow();}}

 @Test void frozenDraftAndDatabaseOriginImmutabilityAreEnforced()throws Exception{var c=scenario();var o=accepted(c);var d=draft(c,o);jdbc.update("UPDATE agreement_revisions SET status='FROZEN' WHERE id=?",d.path("revisionId").asLong());error(c.owner().call("POST",applyPath(o),applyBody(refresh(c),d,List.of()),key(),true),409,"STATE_CONFLICT");assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("UPDATE revision_item_origins SET final_text='changed' WHERE revision_id=?",d.path("revisionId").asLong()));}
 @Test void distinctSelectedItemsAddOnceAndUnselectedItemReverts()throws Exception{var c=scenario();var a=answered(c,ask(c,null),1000,1);var now=refresh(c);var b=askBody(now,null);b.put("itemId",c.posting().path("items").get(0).path("itemId").asText());var q=c.owner().call("POST",appPath(c)+"/clarifications",b,key(),true);assertEquals(201,q.statusCode(),q.body());var second=answered(c,data(q),2000,2);var o=accepted(refresh(c));var d=applySet(c,o,draft(c,o),List.of(selection(a),selection(second)));assertEquals(3003000,d.path("totalAmountWon").asLong());assertEquals(24,d.path("durationDays").asInt());d=applySet(c,o,d,List.of(selection(a)));assertEquals(3001000,d.path("totalAmountWon").asLong());assertEquals("INCLUDED",d.path("items").get(0).path("scopeType").asText());assertTrue(d.path("items").get(0).path("replyId").isNull());}
 @Test void unboundHistoricalReplyCannotBeRelabelledAsCurrent()throws Exception{var c=scenario();var a=answered(c,ask(c,null),1000,1);var o=accepted(refresh(c));var d=draft(c,o);jdbc.update("UPDATE clarification_threads SET application_revision_id=NULL WHERE id=?",a.path("thread").path("threadId").asLong());error(c.owner().call("POST",applyPath(o),applyBody(refresh(c),d,List.of(selection(a))),key(),true),409,"STALE_REVISION");assertEquals(d,data(c.owner().call("GET",draftPath(d),null,null,false)));}
 @Test void changedSelectionBasisBeforeFirstDraftRequiresReconfirmation()throws Exception{var c=scenario();var o=accepted(c);newApplicationRevision(c);var current=refresh(c);var r=c.owner().call("POST",space(o)+"/revisions",createBody(current,1),key(),true);error(r,409,"STALE_REVISION");assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM agreement_revisions WHERE workspace_id=?",Integer.class,o.path("workspaceId").asLong()));}
}
