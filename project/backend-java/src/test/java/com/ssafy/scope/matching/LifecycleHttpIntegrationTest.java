package com.ssafy.scope.matching;
import com.ssafy.scope.profile.PublicProfileFixture;
import java.net.*;import java.net.http.*;import java.nio.file.*;import java.util.*;import java.util.concurrent.*;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.*;import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.*;import org.springframework.boot.test.context.SpringBootTest;import org.springframework.jdbc.core.JdbcTemplate;import org.springframework.test.context.DynamicPropertyRegistry;import org.springframework.test.context.DynamicPropertySource;import org.springframework.test.util.ReflectionTestUtils;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@org.springframework.test.annotation.DirtiesContext
@EnabledIfEnvironmentVariable(named="RUN_LIFECYCLE_INTEGRATION",matches="true")
class LifecycleHttpIntegrationTest {
    static final JsonMapper JSON=JsonMapper.builder().build();static final HttpServer AI;static final Path SNAPSHOTS;
    static final Map<String,byte[]> REQUESTS=new ConcurrentHashMap<>(),RESPONSES=new ConcurrentHashMap<>();static final Map<String,Integer> CALLS=new ConcurrentHashMap<>();static final Map<Long,String> MODES=new ConcurrentHashMap<>();static final Map<Long,Long> TARGET=new ConcurrentHashMap<>();
    static volatile CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);
    static {try{SNAPSHOTS=Files.createTempDirectory("matching-synthetic-snapshots-");AI=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);AI.setExecutor(Executors.newCachedThreadPool());AI.createContext("/internal/v3/analyses",exchange->{
        try{byte[] raw=exchange.getRequestBody().readAllBytes();assertEquals("synthetic-matching-token",exchange.getRequestHeaders().getFirst("X-Internal-Token"));assertEquals(sha(raw),exchange.getRequestHeaders().getFirst("X-Request-SHA256"));var q=JSON.readTree(raw);assertTrue(Set.of("RECOMMEND","COMPARE").contains(q.path("task").asText()));String request=q.path("request_id").asText();REQUESTS.put(request,raw);CALLS.merge(request,1,Integer::sum);long revision=q.path("context").path("posting_revision_id").asLong();String mode=MODES.getOrDefault(revision,"VALID");if(mode.equals("BLOCK")){entered.countDown();release.await(6,TimeUnit.SECONDS);}if(mode.equals("TIMEOUT"))Thread.sleep(3400);
            var r=new LinkedHashMap<String,Object>();r.put("schema_version",q.path("schema_version").asText());r.put("request_id",request);r.put("task",q.path("task").asText());r.put("context_echo",JSON.convertValue(q.path("context"),Object.class));r.put("used_source_ids",q.path("sources").valueStream().map(x->x.path("source_id").asText()).toList());r.put("warnings",List.of("SYNTHETIC_INTEGRATION_TEST"));r.put("status","OK");r.put("error",null);int status=200;
            if(q.path("task").asText().equals("RECOMMEND")) {
                long target=TARGET.getOrDefault(revision,q.path("payload").path("candidates").get(0).path("member_id").asLong());String source="profile-"+target;String item=q.path("payload").path("posting").path("items").get(0).path("item_id").asText();
                r.put("result",Map.of("outcome","CANDIDATES","candidates",List.of(Map.of("member_id",Long.toString(target),"matched_item_ids",List.of(item),"unverified_item_ids",List.of(),"reasons",List.of("합성 검증: 현재 메뉴 구현 조건 비교"),"source_ids",List.of(source)))));
            } else {
                var answers=new HashMap<String,JsonNode>();q.path("payload").path("answers").forEach(x->answers.put(x.path("item_id").asText(),x));var findings=new ArrayList<Object>();
                for(var item:q.path("payload").path("posting").path("items")){String itemId=item.path("item_id").asText();var answer=answers.get(itemId);boolean included=item.path("state").asText().equals("KNOWN")&&answer!=null&&answer.path("state").asText().equals("INCLUDED");var f=new LinkedHashMap<String,Object>();f.put("item_id",itemId);f.put("status",included?"INCLUDED":"NEEDS_CONFIRMATION");f.put("explanation","합성 검증: 현재 공고·지원 답변");f.put("question",included?null:"조건을 확인해 주세요.");f.put("source_ids",JSON.convertValue(item.path("source_ids"),List.class));findings.add(f);}r.put("result",Map.of("findings",findings));
            }
            if(mode.equals("BAD_CONTEXT")){var c=new LinkedHashMap<>(JSON.convertValue(q.path("context"),Map.class));c.put("scope_hash","0".repeat(64));r.put("context_echo",c);}
            if(mode.equals("FAIL")){status=503;r.put("status","ERROR");r.put("result",null);r.put("error",Map.of("code","MODEL_NOT_CONFIGURED","message","private-provider-detail","retryable",false));}
            byte[] response=JSON.writeValueAsBytes(r);RESPONSES.put(request,response);exchange.getResponseHeaders().set("Content-Type","application/json");exchange.sendResponseHeaders(status,response.length);exchange.getResponseBody().write(response);
        }catch(Exception|AssertionError ignored){}finally{exchange.close();}});AI.start();}catch(Exception ex){throw new ExceptionInInitializerError(ex);}}
    @DynamicPropertySource static void props(DynamicPropertyRegistry r){r.add("app.ai.review-guide-worker.enabled",()->false);r.add("app.ai.change-worker.enabled",()->false);r.add("app.ai.compare-worker.enabled",()->true);r.add("app.ai.base-url",()->"http://127.0.0.1:"+AI.getAddress().getPort());r.add("app.ai.service-token",()->"synthetic-matching-token");r.add("app.ai.worker.enabled",()->true);r.add("app.ai.consult-worker.enabled",()->false);r.add("app.ai.recommend-worker.enabled",()->true);r.add("app.ai.dispatch-delay-ms",()->30);r.add("app.ai.worker-initial-delay-ms",()->50);r.add("app.ai.timeout-seconds",()->3);r.add("app.ai.snapshot-directory",()->SNAPSHOTS.toString());r.add("app.ai.daily-recommendation-limit",()->20);r.add("app.matching.worker.enabled",()->true);r.add("app.matching.expiry-delay-ms",()->40);}
    @Value("${local.server.port}")int port;@Autowired JdbcTemplate jdbc;@Autowired JsonMapper json;@Autowired RecommendationWorker worker;
    final List<Long> created=new ArrayList<>();
    @BeforeEach void setup(){assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));jdbc.update("UPDATE developer_profiles SET is_public=0,matching_opt_in=0,available_for_new_work=0");entered=new CountDownLatch(1);release=new CountDownLatch(1);}
    @AfterEach void cleanup(){release.countDown();ReflectionTestUtils.setField(worker,"ready",true);for(long id:created)jdbc.update("UPDATE members SET status='WITHDRAWN',auth_version=auth_version+1 WHERE id=?",id);}
    static String sha(byte[] raw){try{return HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(raw));}catch(Exception ex){throw new RuntimeException(ex);}}
    class Browser {final HttpClient http=HttpClient.newBuilder().cookieHandler(new CookieManager(null,CookiePolicy.ACCEPT_ALL)).build();String token;long id;
        HttpResponse<String> call(String method,String path,Object body,String key,boolean csrf)throws Exception{var b=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1"+path)).timeout(java.time.Duration.ofSeconds(20)).header("Content-Type","application/json");if(key!=null)b.header("Idempotency-Key",key);if(csrf&&token!=null)b.header("X-CSRF-TOKEN",token);return http.send(b.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body))).build(),HttpResponse.BodyHandlers.ofString());}
        void token()throws Exception{token=data(call("GET","/csrf",null,null,false)).path("token").asText();}}
    Browser member()throws Exception{var b=new Browser();String login="m_"+UUID.randomUUID().toString().replace("-","").substring(0,12);b.token();var r=b.call("POST","/members",Map.of("loginId",login,"nickname",login,"password","Synthetic-matching-password!","termsVersion","dev-v1","privacyVersion","dev-v3"),null,true);ok(r);b.id=data(r).path("memberId").asLong();created.add(b.id);ok(b.call("POST","/sessions",Map.of("loginId",login,"password","Synthetic-matching-password!"),null,true));b.token();return b;}
    JsonNode data(HttpResponse<String> r){return json.readTree(r.body()).path("data");}void ok(HttpResponse<String> r){assertEquals(200,r.statusCode(),r.body());}void error(HttpResponse<String> r,int status,String code){assertEquals(status,r.statusCode(),r.body());assertEquals(code,json.readTree(r.body()).path("error").path("code").asText());}String key(){return UUID.randomUUID().toString();}
    Map<String,Object> profile(long version,boolean publicFlag){return new LinkedHashMap<>(Map.of("headline","메뉴·예약 웹 개발","bio","합성 검증용 프로필","field","WEB","skills",PublicProfileFixture.skills(jdbc),"matchingOptIn",publicFlag,"isPublic",publicFlag,"availableForNewWork",publicFlag,"expectedRowVersion",version,"consentVersion","profile-dev-v1"));}
    void profile(Browser b,boolean publicFlag)throws Exception{
        ok(b.call("PUT","/members/me/profile",profile(0,false),key(),true));
        if(publicFlag) publishProfile(b,key());
    }
    void publishProfile(Browser b,String publishKey)throws Exception{
        ok(b.call("POST","/members/me/experiences",PublicProfileFixture.experience(1),key(),true));
        ok(b.call("PUT","/members/me/profile",profile(2,true),publishKey,true));
    }
    JsonNode posting(Browser owner)throws Exception{var body=new LinkedHashMap<String,Object>();body.put("title","합성 매칭 검증 "+key());body.put("brief","손님용 메뉴·예약 웹사이트 의뢰");body.put("items",List.of(Map.of("kind","FEATURE","audience","CUSTOMER","title","메뉴 소개","text","메뉴와 가격 표시","state","KNOWN"),Map.of("kind","CONDITION","audience","OWNER","title","예약 간격","text","","state","UNDECIDED")));body.put("budgetMode","NEGOTIABLE");body.put("budgetAmountWon",null);body.put("deadlineMode","NEGOTIABLE");body.put("desiredCompletionDate",null);var d=owner.call("POST","/drafts",body,key(),true);ok(d);var p=owner.call("POST","/postings",Map.of("draftId",data(d).path("draftId").asText(),"expectedDraftVersion",1,"recruitDeadline",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(10).toString(),"confirmPublicContent",true),key(),true);assertEquals(201,p.statusCode(),p.body());return data(p);}
    Map<String,Object> recommendInput(){return Map.of("expectedVersion",1,"allowAiUse",true,"consentVersion","recommend-dev-v1");}
    long start(Browser owner,JsonNode p,String k)throws Exception{var r=owner.call("POST","/postings/"+p.path("postingId").asText()+"/recommendations",recommendInput(),k,true);assertEquals(202,r.statusCode(),r.body());return data(r).path("aiRunId").asLong();}
    JsonNode await(Browser b,long id,String status)throws Exception{for(int n=0;n<150;n++){var r=b.call("GET","/ai-runs/"+id,null,null,false);ok(r);if(data(r).path("status").asText().equals(status))return data(r);Thread.sleep(40);}fail("Recommendation did not become "+status);return null;}
    long success(Browser owner,Browser developer,JsonNode p)throws Exception{TARGET.put(p.path("postingRevisionId").asLong(),developer.id);long id=start(owner,p,key());await(owner,id,"SUCCEEDED");return id;}
    Map<String,Object> inviteBody(JsonNode p,Browser developer,Long run){var x=new LinkedHashMap<String,Object>();x.put("postingRevisionId",p.path("postingRevisionId").asText());x.put("recipientId",Long.toString(developer.id));x.put("message","공고를 보고 제안을 제출해 주세요.");if(run!=null)x.put("aiRunId",Long.toString(run));return x;}
    JsonNode invite(Browser owner,Browser developer,JsonNode p,Long run)throws Exception{var r=owner.call("POST","/postings/"+p.path("postingId").asText()+"/support-invitations",inviteBody(p,developer,run),key(),true);assertEquals(201,r.statusCode(),r.body());return data(r);}
    Map<String,Object> proposal(JsonNode p,JsonNode invitation){var x=new LinkedHashMap<String,Object>();x.put("postingRevisionId",p.path("postingRevisionId").asText());x.put("invitationId",invitation==null?null:invitation.path("invitationId").asText());x.put("quoteAmountWon",3000000L);x.put("durationDays",21);x.put("availableStartDate",null);x.put("answers",List.of(Map.of("itemId",p.path("items").get(0).path("itemId").asText(),"state","INCLUDED","text","메뉴·가격을 보여주는 화면을 구현합니다.")));x.put("workPlan","메뉴 화면과 사장님 관리 화면을 순서대로 개발합니다.");x.put("additionalCosts","문자·도메인·서버 비용은 별도입니다.");return x;}
    HttpResponse<String> apply(Browser dev,JsonNode p,Map<String,Object> body,String k)throws Exception{return dev.call("POST","/postings/"+p.path("postingId").asText()+"/applications",body,k,true);}
    int apps(JsonNode p){return jdbc.queryForObject("SELECT COUNT(*) FROM applications WHERE posting_id=?",Integer.class,p.path("postingId").asLong());}
    @AfterAll static void stop(){AI.stop(0);}
 record Case(Browser owner,Browser dev,JsonNode posting,JsonNode application) {}
 Case scenario(boolean withApp)throws Exception{var o=member();var d=member();profile(d,true);var p=posting(o);JsonNode app=null;if(withApp){var x=apply(d,p,proposal(p,null),key());assertEquals(201,x.statusCode(),x.body());app=data(x);}return new Case(o,d,p,app);}
 String pp(JsonNode p){return "/postings/"+p.path("postingId").asText();}String ap(JsonNode a){return "/applications/"+a.path("applicationId").asText();}
 Map<String,Object> postingProof(JsonNode p){return new LinkedHashMap<>(Map.of("expectedPostingVersion",p.path("rowVersion").asLong(),"basePostingRevisionId",p.path("postingRevisionId").asText()));}
 Map<String,Object> editBody(JsonNode p){var b=postingProof(p);b.put("title",p.path("title").asText()+" 수정");b.put("brief","메뉴·예약 조건을 최신 내용으로 수정합니다.");b.put("items",p.path("items").valueStream().map(i->Map.of("itemKey",i.path("itemKey").asText(),"kind",i.path("kind").asText(),"audience",i.path("audience").asText(),"title",i.path("title").asText(),"text",i.path("text").asText(),"state",i.path("state").asText())).toList());b.put("budgetMode","NEGOTIABLE");b.put("budgetAmountWon",null);b.put("deadlineMode","NEGOTIABLE");b.put("desiredCompletionDate",null);return b;}
 JsonNode edit(Case c,JsonNode p)throws Exception{var r=c.owner().call("POST",pp(p)+"/revisions",editBody(p),key(),true);assertEquals(201,r.statusCode(),r.body());return data(r);}
 JsonNode cancel(Case c,JsonNode p)throws Exception{var r=c.owner().call("POST",pp(p)+"/cancel",postingProof(p),key(),true);ok(r);return data(r);}
 Map<String,Object> reopenBody(JsonNode p){var b=postingProof(p);b.put("recruitDeadline",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(12).toString());return b;}
 JsonNode reopen(Case c,JsonNode p)throws Exception{var r=c.owner().call("POST",pp(p)+"/reopen",reopenBody(p),key(),true);ok(r);return data(r);}
 JsonNode currentApp(Case c)throws Exception{var r=c.owner().call("GET",ap(c.application()),null,null,false);ok(r);return data(r);}
 Map<String,Object> editAppBody(JsonNode a,JsonNode p){var b=proposal(p,null);b.remove("invitationId");b.put("expectedApplicationVersion",a.path("rowVersion").asLong());b.put("baseApplicationRevisionId",a.path("applicationRevisionId").asText());b.put("confirmCurrentPosting",true);b.put("quoteAmountWon",3100000L);return b;}
 JsonNode revise(Case c,JsonNode a,JsonNode p)throws Exception{var r=c.dev().call("POST",ap(a)+"/revisions",editAppBody(a,p),key(),true);assertEquals(201,r.statusCode(),r.body());return data(r);}
 Map<String,Object> withdrawBody(JsonNode a){return Map.of("expectedApplicationVersion",a.path("rowVersion").asLong(),"baseApplicationRevisionId",a.path("applicationRevisionId").asText(),"reason","합성 검증: 참여 일정이 맞지 않습니다.");}
 Map<String,Object> offerBody(JsonNode p,JsonNode a){return Map.of("applicationId",a.path("applicationId").asText(),"postingRevisionId",p.path("postingRevisionId").asText(),"applicationRevisionId",a.path("applicationRevisionId").asText(),"expectedApplicationVersion",a.path("rowVersion").asLong(),"expectedPostingVersion",p.path("rowVersion").asLong(),"expiresAt",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(1).toString());}
 JsonNode offer(Case c)throws Exception{var x=c.owner().call("POST",pp(c.posting())+"/selection-offers",offerBody(c.posting(),c.application()),key(),true);assertEquals(201,x.statusCode(),x.body());return data(x);}
 long recommend(Case c,JsonNode p)throws Exception{TARGET.put(p.path("postingRevisionId").asLong(),c.dev().id);var x=c.owner().call("POST",pp(p)+"/recommendations",Map.of("expectedVersion",p.path("rowVersion").asLong(),"allowAiUse",true,"consentVersion","recommend-dev-v1"),key(),true);assertEquals(202,x.statusCode(),x.body());long id=data(x).path("aiRunId").asLong();await(c.owner(),id,"SUCCEEDED");return id;}
 long compare(Case c,JsonNode a)throws Exception{var x=c.owner().call("POST",ap(a)+"/analyses",Map.of("postingRevisionId",a.path("postingRevisionId").asText(),"applicationRevisionId",a.path("applicationRevisionId").asText(),"expectedVersion",a.path("rowVersion").asLong(),"allowAiUse",true,"consentVersion","compare-dev-v1"),key(),true);assertEquals(202,x.statusCode(),x.body());long id=data(x).path("aiRunId").asLong();await(c.owner(),id,"SUCCEEDED");return id;}
 void export(String prefix,long run)throws Exception{var out=Path.of("target/lifecycle-contract-fixtures");Files.createDirectories(out);String request=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,run);Files.write(out.resolve(prefix+"_request.json"),REQUESTS.get(request));Files.write(out.resolve(prefix+"_response.json"),RESPONSES.get(request));}
 @Test void savingIdenticalPostingKeepsApplicationsAndPendingInvitations() throws Exception {
  var c = scenario(true);
  var posting = c.posting();
  var otherDeveloper = member();
  profile(otherDeveloper, true);
  var invitation = invite(c.owner(), otherDeveloper, posting, null);
  long comparison = compare(c, c.application());
  var body = editBody(posting);
  body.put("title", posting.path("title").asText());
  body.put("brief", posting.path("brief").asText());
  String requestKey = key();
  String revisionPath = pp(posting) + "/revisions";

  var response = c.owner().call("POST", revisionPath, body, requestKey, true);
  ok(response);
  assertEquals(posting, data(response));
  var replay = c.owner().call("POST", revisionPath, body, requestKey, true);
  ok(replay);
  assertEquals(posting, data(replay));
  assertEquals(1, data(c.owner().call("GET", revisionPath, null, null, false)).path("items").size());
  assertEquals(c.application(), currentApp(c));
  assertEquals("PENDING", data(c.owner().call("GET", "/support-invitations/" + invitation.path("invitationId").asText(),
          null, null, false)).path("status").asText());
  assertEquals("SUCCEEDED", data(c.owner().call("GET", "/ai-runs/" + comparison, null, null, false)).path("status").asText());
 }
 @Test void resubmissionNotifiesTheOwnerAndKeepsTheExactSubmittedRevision() throws Exception {
  var c = scenario(true);
  var outsider = member();
  var posting = edit(c, c.posting());
  var initial = c.application();
  var previous = currentApp(c);
  assertEquals("RECONFIRM", previous.path("status").asText());
  String path = ap(initial) + "/revisions";
  var body = editAppBody(previous, posting);
  String commandKey = key();
  var resubmitted = c.dev().call("POST", path, body, commandKey, true);
  assertEquals(201, resubmitted.statusCode(), resubmitted.body());
  var second = data(resubmitted);
  assertEquals(second, data(c.dev().call("POST", path, body, commandKey, true)));
  var newer = revise(c, second, posting);
  assertNotEquals(second.path("applicationRevisionId"), newer.path("applicationRevisionId"));

  String revision = second.path("applicationRevisionId").asText();
  String event = "APPLICATION_REVISED:" + revision;
  var notices = data(c.owner().call("GET", "/notifications", null, null, false)).path("items");
  var matches = notices.valueStream().filter(row -> event.equals(row.path("eventKey").asText())).toList();
  assertEquals(1, matches.size());
  assertEquals("APPLICATION", matches.getFirst().path("targetKind").asText());
  assertEquals(initial.path("applicationId"), matches.getFirst().path("targetId"));
  for (var viewer : List.of(c.dev(), outsider)) {
   var notifications = data(viewer.call("GET", "/notifications", null, null, false)).path("items");
   assertTrue(notifications.valueStream().noneMatch(row -> event.equals(row.path("eventKey").asText())));
  }

  for (var viewer : List.of(c.dev(), c.owner())) {
   var page = viewer.call("GET", path + "?revisionId=" + revision, null, null, false);
   ok(page);
   assertEquals(1, data(page).path("items").size());
   var selected = data(page).path("items").get(0);
   assertFalse(selected.path("current").asBoolean());
   assertEquals(second.path("snapshotHash"), selected.path("snapshotHash"));
   assertEquals(second.path("itemTitles"), selected.path("itemTitles"));
  }
  var unrelated = scenario(true).application();
  error(c.owner().call("GET", path + "?revisionId=" + unrelated.path("applicationRevisionId").asText(),
      null, null, false), 404, "RESOURCE_NOT_FOUND");
  error(outsider.call("GET", path + "?revisionId=" + revision, null, null, false), 404, "RESOURCE_NOT_FOUND");
 }
 @Test void budgetReconfirmationBelongsToEachApplicantAndDoesNotOverwriteTheOtherQuote() throws Exception {
  var first=scenario(true);
  var peer=member();profile(peer,true);
  var previous=first.posting();
  var bid=proposal(previous,null);bid.put("quoteAmountWon",2750000L);
  var response=apply(peer,previous,bid,key());
  assertEquals(201,response.statusCode(),response.body());
  var second=new Case(first.owner(),peer,previous,data(response));
  var changes=editBody(previous);
  changes.put("title",previous.path("title").asText());
  changes.put("brief",previous.path("brief").asText());
  changes.put("budgetMode","AMOUNT");changes.put("budgetAmountWon",4600000L);
  var revised=first.owner().call("POST",pp(previous)+"/revisions",changes,key(),true);
  assertEquals(201,revised.statusCode(),revised.body());
  var post=data(revised);
  assertEquals(2,post.path("revisionNo").asInt());
  for(var applicant:List.of(first,second)) {
   var old=currentApp(applicant);
   assertEquals("RECONFIRM",old.path("status").asText());
   assertEquals(previous.path("postingRevisionId"),old.path("postingRevisionId"));
   assertEquals(applicant.application().path("quoteAmountWon"),old.path("quoteAmountWon"));
   assertEquals(4600000L,data(applicant.dev().call("GET",pp(post),null,null,false)).path("budgetAmountWon").asLong());
   error(first.owner().call("POST",pp(post)+"/selection-offers",offerBody(post,old),key(),true),409,"STALE_REVISION");
   assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM notifications WHERE recipient_id=? AND target_id=? AND event_key LIKE 'POSTING_REVISED:%'",Integer.class,applicant.dev().id,post.path("postingId").asLong()));
  }
  var untouched=currentApp(second);
  var accepted=revise(first,currentApp(first),post);
  assertEquals("SUBMITTED",accepted.path("status").asText());
  assertEquals(post.path("postingRevisionId"),accepted.path("postingRevisionId"));
  assertEquals(untouched,currentApp(second));
  error(first.owner().call("POST",pp(post)+"/selection-offers",offerBody(post,untouched),key(),true),409,"STALE_REVISION");
  assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM selection_offers WHERE posting_id=?",Integer.class,post.path("postingId").asLong()));
  offer(new Case(first.owner(),first.dev(),post,accepted));
  assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM selection_offers WHERE posting_id=?",Integer.class,post.path("postingId").asLong()));
 }
 @Test void postingRevisionRequiresReconfirmationAndPreservesBothImmutableVersions()throws Exception{var c=scenario(true);String old=c.posting().path("postingRevisionId").asText();var p=edit(c,c.posting());assertEquals(2,p.path("revisionNo").asInt());assertNotEquals(old,p.path("postingRevisionId").asText());assertEquals("RECONFIRM",currentApp(c).path("status").asText());assertEquals(old,currentApp(c).path("postingRevisionId").asText());var h=data(c.owner().call("GET",pp(p)+"/revisions",null,null,false));assertEquals(2,h.path("items").size());assertFalse(h.path("items").get(1).path("current").asBoolean());assertEquals(c.posting().path("snapshotHash"),h.path("items").get(1).path("snapshotHash"));error(c.owner().call("POST",pp(p)+"/selection-offers",offerBody(p,currentApp(c)),key(),true),409,"STALE_REVISION");}
 @Test void changedPostingCancelsOldInvitationsAndStalesBothAiTasks()throws Exception{var c=scenario(false);long run=recommend(c,c.posting());var invitation=invite(c.owner(),c.dev(),c.posting(),run);var x=apply(c.dev(),c.posting(),proposal(c.posting(),invitation),key());assertEquals(201,x.statusCode(),x.body());c=new Case(c.owner(),c.dev(),c.posting(),data(x));long analysis=compare(c,c.application());export("COMPARE_invalidated_by_posting",analysis);var other=member();profile(other,true);var pending=invite(c.owner(),other,c.posting(),null);var p=edit(c,c.posting());assertTrue(await(c.owner(),run,"STALE").path("result").isNull());assertTrue(await(c.owner(),analysis,"STALE").path("result").isNull());assertEquals("CANCELED",data(c.owner().call("GET","/support-invitations/"+pending.path("invitationId").asText(),null,null,false)).path("status").asText());error(c.owner().call("POST",pp(p)+"/support-invitations",inviteBody(p,other,run),key(),true),409,"STALE_REVISION");}
 @Test void newApplicationRevisionUsesNewPostingItemsAndNewCompareContext()throws Exception{var c=scenario(true);long first=compare(c,c.application());export("COMPARE_before",first);var p=edit(c,c.posting());var a=revise(c,currentApp(c),p);assertEquals("SUBMITTED",a.path("status").asText());assertNotEquals(c.application().path("applicationRevisionId"),a.path("applicationRevisionId"));assertEquals(p.path("postingRevisionId"),a.path("postingRevisionId"));assertEquals(3100000,a.path("quoteAmountWon").asLong());assertEquals(p.path("items").get(0).path("itemId"),a.path("answers").get(0).path("itemId"));long latest=compare(c,a);export("COMPARE_after",latest);assertTrue(await(c.owner(),first,"STALE").path("result").isNull());assertEquals(a,data(c.owner().call("GET",ap(a),null,null,false)));var h=data(c.dev().call("GET",ap(a)+"/revisions",null,null,false));assertEquals(2,h.path("items").size());assertEquals(3000000,h.path("items").get(1).path("quoteAmountWon").asLong());}
 @Test void applicationEditStalesPriorRecommendationsAndAnalysis()throws Exception{var c=scenario(false);long rec=recommend(c,c.posting());var x=apply(c.dev(),c.posting(),proposal(c.posting(),null),key());assertEquals(201,x.statusCode(),x.body());c=new Case(c.owner(),c.dev(),c.posting(),data(x));long analysis=compare(c,c.application());revise(c,c.application(),c.posting());assertTrue(await(c.owner(),rec,"STALE").path("result").isNull());assertTrue(await(c.owner(),analysis,"STALE").path("result").isNull());}
 @Test void cancellationClosesApplicationsAndReopenRequiresExplicitNewSubmission() throws Exception {
  var c = scenario(true);
  var canceled = cancel(c, c.posting());
  assertEquals("CANCELED", canceled.path("status").asText());
  assertEquals("CLOSED", currentApp(c).path("status").asText());
  var p = reopen(c, canceled);
  assertEquals("OPEN", p.path("status").asText());
  assertNotEquals(c.posting().path("postingRevisionId"), p.path("postingRevisionId"));
  assertEquals("RECONFIRM", currentApp(c).path("status").asText());
  var notices = data(c.dev().call("GET", "/notifications", null, null, false)).path("items");
  assertTrue(notices.valueStream().anyMatch(notice ->
          notice.path("eventKey").asText().startsWith("APPLICATION_RECONFIRM_REQUIRED:")
                  && notice.path("targetId").equals(c.application().path("applicationId"))));
  var a = revise(c, currentApp(c), p);
  assertEquals("SUBMITTED", a.path("status").asText());
 }
 @Test void expiredPostEditDoesNotReopenAndNewDeadlineIsRequired()throws Exception{var c=scenario(false);jdbc.update("UPDATE postings SET recruit_deadline=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 DAY) WHERE id=?",c.posting().path("postingId").asLong());var p=edit(c,c.posting());assertEquals("EXPIRED",p.path("status").asText());error(apply(c.dev(),p,proposal(p,null),key()),409,"POSTING_NOT_OPEN");var b=reopenBody(p);b.put("recruitDeadline",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).minusDays(1).toString());error(c.owner().call("POST",pp(p)+"/reopen",b,key(),true),400,"VALIDATION_FAILED");assertEquals("OPEN",reopen(c,p).path("status").asText());}
 @Test void pausedAndCanceledContentEditsNeverActivateRecruitment()throws Exception{var c=scenario(false);jdbc.update("UPDATE postings SET status='PAUSED' WHERE id=?",c.posting().path("postingId").asLong());var paused=edit(c,c.posting());assertEquals("PAUSED",paused.path("status").asText());var canceled=cancel(c,paused);assertEquals("CANCELED",edit(c,canceled).path("status").asText());}
 @Test void pendingSelectionBlocksPostingAndApplicantChangesUntilResolved()throws Exception{var c=scenario(true);var selected=offer(c);error(c.owner().call("POST",pp(c.posting())+"/revisions",editBody(c.posting()),key(),true),409,"STATE_CONFLICT");error(c.owner().call("POST",pp(c.posting())+"/cancel",postingProof(c.posting()),key(),true),409,"STATE_CONFLICT");error(c.dev().call("POST",ap(c.application())+"/revisions",editAppBody(c.application(),c.posting()),key(),true),409,"STATE_CONFLICT");error(c.dev().call("POST",ap(c.application())+"/withdraw",withdrawBody(c.application()),key(),true),409,"STATE_CONFLICT");ok(c.owner().call("POST","/selection-offers/"+selected.path("offerId").asText()+"/cancel",null,key(),true));assertEquals(2,edit(c,c.posting()).path("revisionNo").asInt());}
 @Test void acceptedWorkspaceCannotBeChangedByRecruitmentApis()throws Exception{var c=scenario(true);var o=offer(c);ok(c.dev().call("POST","/selection-offers/"+o.path("offerId").asText()+"/accept",Map.of("postingRevisionId",c.posting().path("postingRevisionId").asText(),"applicationRevisionId",c.application().path("applicationRevisionId").asText(),"expectedApplicationVersion",c.application().path("rowVersion").asLong()),key(),true));var p=data(c.owner().call("GET",pp(c.posting()),null,null,false));error(c.owner().call("POST",pp(p)+"/cancel",postingProof(p),key(),true),409,"STATE_CONFLICT");error(c.owner().call("POST",pp(p)+"/revisions",editBody(p),key(),true),409,"STATE_CONFLICT");var app=currentApp(c);error(c.dev().call("POST",ap(app)+"/withdraw",withdrawBody(app),key(),true),409,"STATE_CONFLICT");}
 @Test void withdrawalIsTerminalAndRetainsRevisionHistory()throws Exception{var c=scenario(true);long run=compare(c,c.application());var x=c.dev().call("POST",ap(c.application())+"/withdraw",withdrawBody(c.application()),key(),true);ok(x);var a=data(x);assertEquals("WITHDRAWN",a.path("status").asText());assertEquals(c.application().path("snapshotHash"),a.path("snapshotHash"));assertTrue(await(c.owner(),run,"STALE").path("result").isNull());error(c.dev().call("POST",ap(a)+"/revisions",editAppBody(a,c.posting()),key(),true),409,"STATE_CONFLICT");assertEquals(1,data(c.owner().call("GET",ap(a)+"/revisions",null,null,false)).path("items").size());}
 @Test void stalePostingAndApplicationProofsRejectWithoutNewRows()throws Exception{var c=scenario(true);var p=edit(c,c.posting());error(c.owner().call("POST",pp(p)+"/revisions",editBody(c.posting()),key(),true),409,"STALE_REVISION");var a=revise(c,currentApp(c),p);error(c.dev().call("POST",ap(a)+"/revisions",editAppBody(c.application(),p),key(),true),409,"STALE_REVISION");error(c.dev().call("POST",ap(a)+"/withdraw",withdrawBody(c.application()),key(),true),409,"STALE_REVISION");}
 @Test void wrongPostingRevisionAndOldAnswerItemIdsCannotBeResubmitted()throws Exception{var c=scenario(true);var p=edit(c,c.posting());var a=currentApp(c);error(c.dev().call("POST",ap(a)+"/revisions",editAppBody(a,c.posting()),key(),true),409,"STALE_REVISION");var b=editAppBody(a,p);b.put("answers",proposal(c.posting(),null).get("answers"));error(c.dev().call("POST",ap(a)+"/revisions",b,key(),true),400,"VALIDATION_FAILED");}
 @Test void rolesPrivacyAndCsrfApplyToEveryChangeAndHistory()throws Exception{var c=scenario(true);var other=member();error(c.dev().call("POST",pp(c.posting())+"/revisions",editBody(c.posting()),key(),true),404,"RESOURCE_NOT_FOUND");error(c.owner().call("POST",ap(c.application())+"/revisions",editAppBody(c.application(),c.posting()),key(),true),404,"RESOURCE_NOT_FOUND");error(other.call("GET",ap(c.application())+"/revisions",null,null,false),404,"RESOURCE_NOT_FOUND");error(c.dev().call("GET",pp(c.posting())+"/revisions",null,null,false),404,"RESOURCE_NOT_FOUND");error(c.owner().call("POST",pp(c.posting())+"/cancel",postingProof(c.posting()),key(),false),403,"CSRF_INVALID");}
 @Test void budgetDateDuplicateKeysAndEmptyFeaturesAreValidatedAtomically()throws Exception{var c=scenario(false);var b=editBody(c.posting());b.put("budgetMode","AMOUNT");error(c.owner().call("POST",pp(c.posting())+"/revisions",b,key(),true),400,"VALIDATION_FAILED");b=editBody(c.posting());b.put("deadlineMode","DATE");error(c.owner().call("POST",pp(c.posting())+"/revisions",b,key(),true),400,"VALIDATION_FAILED");b=editBody(c.posting());b.put("items",List.of(((List<?>)b.get("items")).get(0),((List<?>)b.get("items")).get(0)));error(c.owner().call("POST",pp(c.posting())+"/revisions",b,key(),true),400,"VALIDATION_FAILED");assertEquals(1,data(c.owner().call("GET",pp(c.posting())+"/revisions",null,null,false)).path("items").size());}
 @Test void idempotentChangesDoNotDuplicateRevisionsOrVersionTransitions()throws Exception{var c=scenario(true);String k=key();var b=editBody(c.posting());var x=c.owner().call("POST",pp(c.posting())+"/revisions",b,k,true);assertEquals(201,x.statusCode(),x.body());assertEquals(data(x),data(c.owner().call("POST",pp(c.posting())+"/revisions",b,k,true)));var p=data(x);var a=currentApp(c);k=key();var body=editAppBody(a,p);var y=c.dev().call("POST",ap(a)+"/revisions",body,k,true);assertEquals(201,y.statusCode(),y.body());assertEquals(data(y),data(c.dev().call("POST",ap(a)+"/revisions",body,k,true)));}
 @Test void concurrentPostingEditsOnlyPublishOneRevision()throws Exception{var c=scenario(false);var b=editBody(c.posting());var gate=new CountDownLatch(1);var pool=Executors.newFixedThreadPool(2);try{var x=pool.submit(()->{gate.await();return c.owner().call("POST",pp(c.posting())+"/revisions",b,key(),true);});var y=pool.submit(()->{gate.await();return c.owner().call("POST",pp(c.posting())+"/revisions",b,key(),true);});gate.countDown();var statuses=List.of(x.get().statusCode(),y.get().statusCode());assertTrue(statuses.contains(201)&&statuses.contains(409));}finally{pool.shutdownNow();}}
 @Test void lateRecommendationCannotBecomeUsableAfterPostingEdit()throws Exception{var c=scenario(false);MODES.put(c.posting().path("postingRevisionId").asLong(),"BLOCK");TARGET.put(c.posting().path("postingRevisionId").asLong(),c.dev().id);long run=start(c.owner(),c.posting(),key());assertTrue(entered.await(3,TimeUnit.SECONDS));edit(c,c.posting());release.countDown();assertTrue(await(c.owner(),run,"STALE").path("result").isNull());}
 @Test void lateCompareCannotBecomeUsableAfterApplicationEdit()throws Exception{var c=scenario(true);MODES.put(c.posting().path("postingRevisionId").asLong(),"BLOCK");var x=c.owner().call("POST",ap(c.application())+"/analyses",Map.of("postingRevisionId",c.application().path("postingRevisionId").asText(),"applicationRevisionId",c.application().path("applicationRevisionId").asText(),"expectedVersion",1,"allowAiUse",true,"consentVersion","compare-dev-v1"),key(),true);assertEquals(202,x.statusCode(),x.body());long run=data(x).path("aiRunId").asLong();assertTrue(entered.await(3,TimeUnit.SECONDS));revise(c,c.application(),c.posting());release.countDown();assertTrue(await(c.owner(),run,"STALE").path("result").isNull());}
 @Test void reopeningDoesNotReviveOldRecommendationEvenWithSameContentHash()throws Exception{var c=scenario(false);long old=recommend(c,c.posting());export("RECOMMEND_before",old);var p=reopen(c,cancel(c,c.posting()));assertEquals(c.posting().path("snapshotHash"),p.path("snapshotHash"));assertNotEquals(c.posting().path("postingRevisionId"),p.path("postingRevisionId"));assertTrue(await(c.owner(),old,"STALE").path("result").isNull());long fresh=recommend(c,p);export("RECOMMEND_after",fresh);}
 @Test void allThreeApplicationRoutesKeepTheirOriginalOriginAfterEditing()throws Exception{for(String route:List.of("DIRECT_APPLICATION","DIRECT_INVITE","AI_RECOMMENDATION_INVITE")){var c=scenario(false);JsonNode invitation=route.equals("DIRECT_APPLICATION")?null:invite(c.owner(),c.dev(),c.posting(),route.equals("AI_RECOMMENDATION_INVITE")?recommend(c,c.posting()):null);var x=apply(c.dev(),c.posting(),proposal(c.posting(),invitation),key());assertEquals(201,x.statusCode(),x.body());var a=data(x);c=new Case(c.owner(),c.dev(),c.posting(),a);var newer=revise(c,a,c.posting());assertEquals(route,newer.path("route").asText());assertEquals(a.path("invitationId"),newer.path("invitationId"));}}
 @Test void expiredPostingAllowsWithdrawalButNotApplicationEdit()throws Exception{var c=scenario(true);jdbc.update("UPDATE postings SET recruit_deadline=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 DAY) WHERE id=?",c.posting().path("postingId").asLong());error(c.dev().call("POST",ap(c.application())+"/revisions",editAppBody(c.application(),c.posting()),key(),true),409,"POSTING_NOT_OPEN");ok(c.dev().call("POST",ap(c.application())+"/withdraw",withdrawBody(c.application()),key(),true));}
 @Test void canceledPostingCannotReceiveApplicationsAndWithdrawnApplicationsStayWithdrawnOnReopen()throws Exception{var c=scenario(true);ok(c.dev().call("POST",ap(c.application())+"/withdraw",withdrawBody(c.application()),key(),true));var p=cancel(c,c.posting());var other=member();profile(other,true);error(apply(other,p,proposal(p,null),key()),409,"POSTING_NOT_OPEN");reopen(c,p);assertEquals("WITHDRAWN",currentApp(c).path("status").asText());}
 @Test void oldSnapshotsAndAnswersCannotBeOverwritten()throws Exception{var c=scenario(true);revise(c,c.application(),c.posting());assertThrows(Exception.class,()->jdbc.update("UPDATE application_revisions SET quote_amount=1 WHERE id=?",c.application().path("applicationRevisionId").asLong()));assertThrows(Exception.class,()->jdbc.update("UPDATE posting_items SET title='changed' WHERE posting_revision_id=?",c.posting().path("postingRevisionId").asLong()));}
 @Test void postingDeleteHidesAnUnusedPostingAndRetainsApplicationsWhenRecruitmentIsCanceled()throws Exception{
   var unused=scenario(false);
   var request=new HashMap<>(postingProof(unused.posting()));
   request.put("confirmDeletion",true);
   error(unused.dev().call("DELETE",pp(unused.posting()),request,key(),true),404,"RESOURCE_NOT_FOUND");
   var deleted=unused.owner().call("DELETE",pp(unused.posting()),request,key(),true);
   ok(deleted);
   assertEquals("DELETED",data(deleted).path("outcome").asText());
   error(unused.owner().call("GET",pp(unused.posting()),null,null,false),404,"RESOURCE_NOT_FOUND");
   var used=scenario(true);
   var cancel=new HashMap<>(postingProof(used.posting()));
   cancel.put("confirmDeletion",true);
   var canceled=used.owner().call("DELETE",pp(used.posting()),cancel,key(),true);
   ok(canceled);
   assertEquals("CANCELED",data(canceled).path("outcome").asText());
   ok(used.owner().call("GET",ap(used.application()),null,null,false));
   assertEquals("CANCELED",data(used.owner().call("GET",pp(used.posting()),null,null,false)).path("status").asText());
 }
 @Test void historyPaginationAndExplicitConfirmationAreValidated()throws Exception{var c=scenario(true);var p=edit(c,c.posting());var a=currentApp(c);var b=editAppBody(a,p);b.put("confirmCurrentPosting",false);error(c.dev().call("POST",ap(a)+"/revisions",b,key(),true),400,"VALIDATION_FAILED");var h=data(c.owner().call("GET",pp(p)+"/revisions?limit=1",null,null,false));assertEquals(1,h.path("items").size());assertFalse(h.path("nextCursor").isNull());error(c.dev().call("GET",ap(a)+"/revisions?limit=51",null,null,false),400,"VALIDATION_FAILED");}

 @Test void coreBudgetChangeNotifiesEachApplicantOnceAndPreservesOriginalVersion()throws Exception{var c=scenario(true);var body=editBody(c.posting());body.put("budgetMode","AMOUNT");body.put("budgetAmountWon",4200000L);String k=key();var r=c.owner().call("POST",pp(c.posting())+"/revisions",body,k,true);assertEquals(201,r.statusCode(),r.body());assertEquals(data(r),data(c.owner().call("POST",pp(c.posting())+"/revisions",body,k,true)));assertEquals(c.posting().path("postingRevisionId"),currentApp(c).path("postingRevisionId"));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM notifications WHERE recipient_id=? AND target_id=?",Integer.class,c.dev().id,c.posting().path("postingId").asLong()));var list=c.dev().call("GET","/notifications",null,null,false);ok(list);var n=data(list).path("items").get(0);assertTrue(n.path("eventKey").asText().startsWith("POSTING_REVISED:"));error(c.owner().call("POST","/notifications/"+n.path("id").asText()+"/read",null,null,true),404,"RESOURCE_NOT_FOUND");ok(c.dev().call("POST","/notifications/"+n.path("id").asText()+"/read",null,null,true));}
 @Test void descriptionOnlyEditNotifiesApplicantsWhoMustReconfirm() throws Exception {
  var c = scenario(true);
  var withdrawn = member();
  profile(withdrawn, true);
  var submitted = apply(withdrawn, c.posting(), proposal(c.posting(), null), key());
  assertEquals(201, submitted.statusCode(), submitted.body());
  var withdrawnApplication = data(submitted);
  ok(withdrawn.call("POST", ap(withdrawnApplication) + "/withdraw", withdrawBody(withdrawnApplication), key(), true));

  var updated = edit(c, c.posting());
  assertEquals("RECONFIRM", currentApp(c).path("status").asText());
  var items = data(c.dev().call("GET", "/notifications", null, null, false)).path("items");
  assertEquals(1, items.size());
  var notice = items.get(0);
  assertEquals("APPLICATION_RECONFIRM_REQUIRED:" + updated.path("postingId").asText()
          + ":" + updated.path("postingRevisionId").asText(), notice.path("eventKey").asText());
  assertEquals("APPLICATION", notice.path("targetKind").asText());
  assertEquals(c.application().path("applicationId"), notice.path("targetId"));
  assertEquals(0, data(withdrawn.call("GET", "/notifications", null, null, false)).path("items").size());
 }
 Map<String,Object> deleteBody(JsonNode p){var b=postingProof(p);b.put("confirmDeletion",true);return b;}
 @Test void deletionWithoutApplicationHistoryIsReplayableAndHiddenFromListAndDetail()throws Exception{var c=scenario(false);String k=key();var b=deleteBody(c.posting());var r=c.owner().call("DELETE",pp(c.posting()),b,k,true);ok(r);assertEquals("DELETED",data(r).path("outcome").asText());assertEquals(data(r),data(c.owner().call("DELETE",pp(c.posting()),b,k,true)));error(new Browser().call("GET",pp(c.posting()),null,null,false),404,"RESOURCE_NOT_FOUND");assertFalse(data(c.owner().call("GET","/members/me/postings",null,null,false)).path("items").valueStream().anyMatch(x->x.path("postingId").equals(c.posting().path("postingId"))));error(apply(c.dev(),c.posting(),proposal(c.posting(),null),key()),404,"RESOURCE_NOT_FOUND");assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM posting_revisions WHERE posting_id=?",Integer.class,c.posting().path("postingId").asLong()));}
 @Test void deletionWithActiveOrWithdrawnHistoryCancelsWithoutErasingVersions()throws Exception{for(boolean withdrawn:List.of(false,true)){var c=scenario(true);if(withdrawn)ok(c.dev().call("POST",ap(c.application())+"/withdraw",withdrawBody(c.application()),key(),true));var r=c.owner().call("DELETE",pp(c.posting()),deleteBody(c.posting()),key(),true);ok(r);assertEquals("CANCELED",data(r).path("outcome").asText());assertEquals(withdrawn?"WITHDRAWN":"CLOSED",currentApp(c).path("status").asText());assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM application_revisions WHERE application_id=?",Integer.class,c.application().path("applicationId").asLong()));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM notifications WHERE recipient_id=? AND target_id=?",Integer.class,c.dev().id,c.posting().path("postingId").asLong()));}}
 @Test void deletionRequiresOwnerCsrfConfirmationAndCurrentProof()throws Exception{var c=scenario(false);error(c.dev().call("DELETE",pp(c.posting()),deleteBody(c.posting()),key(),true),404,"RESOURCE_NOT_FOUND");error(c.owner().call("DELETE",pp(c.posting()),deleteBody(c.posting()),key(),false),403,"CSRF_INVALID");var b=deleteBody(c.posting());b.put("confirmDeletion",false);error(c.owner().call("DELETE",pp(c.posting()),b,key(),true),400,"VALIDATION_FAILED");var newer=edit(c,c.posting());error(c.owner().call("DELETE",pp(newer),deleteBody(c.posting()),key(),true),409,"STALE_REVISION");}
 @Test void applyAndDeleteRaceNeverLeavesApplicationOnDeletedPosting()throws Exception{for(int attempt=0;attempt<3;attempt++){var c=scenario(false);var gate=new CountDownLatch(1);var pool=Executors.newFixedThreadPool(2);try{var a=pool.submit(()->{gate.await();return apply(c.dev(),c.posting(),proposal(c.posting(),null),key());});var b=pool.submit(()->{gate.await();return c.owner().call("DELETE",pp(c.posting()),deleteBody(c.posting()),key(),true);});gate.countDown();var ar=a.get();var br=b.get();ok(br);if(ar.statusCode()==201){assertEquals("CANCELED",data(br).path("outcome").asText());assertEquals(1,apps(c.posting()));}else{assertEquals(404,ar.statusCode(),ar.body());assertEquals("DELETED",data(br).path("outcome").asText());assertEquals(0,apps(c.posting()));}}finally{pool.shutdownNow();}}}

}
