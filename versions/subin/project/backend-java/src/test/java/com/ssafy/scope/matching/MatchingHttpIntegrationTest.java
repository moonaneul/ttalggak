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
@EnabledIfEnvironmentVariable(named="RUN_MATCHING_INTEGRATION",matches="true")
class MatchingHttpIntegrationTest {
    static final JsonMapper JSON=JsonMapper.builder().build();static final HttpServer AI;static final Path SNAPSHOTS;
    static final Map<String,byte[]> REQUESTS=new ConcurrentHashMap<>(),RESPONSES=new ConcurrentHashMap<>();static final Map<String,Integer> CALLS=new ConcurrentHashMap<>();static final Map<Long,String> MODES=new ConcurrentHashMap<>();static final Map<Long,Long> TARGET=new ConcurrentHashMap<>();
    static volatile CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);
    static {try{SNAPSHOTS=Files.createTempDirectory("matching-synthetic-snapshots-");AI=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);AI.setExecutor(Executors.newCachedThreadPool());AI.createContext("/internal/v3/analyses",exchange->{
        try{byte[] raw=exchange.getRequestBody().readAllBytes();assertEquals("synthetic-matching-token",exchange.getRequestHeaders().getFirst("X-Internal-Token"));assertEquals(sha(raw),exchange.getRequestHeaders().getFirst("X-Request-SHA256"));var q=JSON.readTree(raw);assertEquals("RECOMMEND",q.path("task").asText());String request=q.path("request_id").asText();REQUESTS.put(request,raw);CALLS.merge(request,1,Integer::sum);long revision=q.path("context").path("posting_revision_id").asLong();String mode=MODES.getOrDefault(revision,"VALID");if(mode.equals("BLOCK")){entered.countDown();release.await(6,TimeUnit.SECONDS);}if(mode.equals("TIMEOUT"))Thread.sleep(3400);
            long target=TARGET.getOrDefault(revision,q.path("payload").path("candidates").get(0).path("member_id").asLong());String source="profile-"+target;String item=q.path("payload").path("posting").path("items").get(0).path("item_id").asText();
            var match=Map.of("member_id",mode.equals("BAD_ID")?"999999999":Long.toString(target),"matched_item_ids",List.of(item),"unverified_item_ids",List.of(),"reasons",List.of("합성 검증: 메뉴·예약 구현 경험"),"source_ids",List.of(source));
            var r=new LinkedHashMap<String,Object>();r.put("schema_version",q.path("schema_version").asText());r.put("request_id",request);r.put("task","RECOMMEND");r.put("context_echo",JSON.convertValue(q.path("context"),Object.class));r.put("used_source_ids",List.of(source));r.put("warnings",List.of("SYNTHETIC_INTEGRATION_TEST"));r.put("status","OK");r.put("error",null);r.put("result",Map.of("outcome",mode.equals("NO_MATCH")?"NO_CANDIDATES":"CANDIDATES","candidates",mode.equals("NO_MATCH")?List.of():List.of(match)));int status=200;
            if(mode.equals("BAD_CONTEXT")){var c=new LinkedHashMap<>(JSON.convertValue(q.path("context"),Map.class));c.put("scope_hash","0".repeat(64));r.put("context_echo",c);}
            if(mode.equals("FAIL")){status=503;r.put("status","ERROR");r.put("result",null);r.put("error",Map.of("code","MODEL_NOT_CONFIGURED","message","private-provider-detail","retryable",false));}
            byte[] response=JSON.writeValueAsBytes(r);RESPONSES.put(request,response);exchange.getResponseHeaders().set("Content-Type","application/json");exchange.sendResponseHeaders(status,response.length);exchange.getResponseBody().write(response);
        }catch(Exception|AssertionError ignored){}finally{exchange.close();}});AI.start();}catch(Exception ex){throw new ExceptionInInitializerError(ex);}}
    @DynamicPropertySource static void props(DynamicPropertyRegistry r){r.add("app.ai.review-guide-worker.enabled",()->false);r.add("app.ai.change-worker.enabled",()->false);r.add("app.ai.compare-worker.enabled",()->false);r.add("app.ai.base-url",()->"http://127.0.0.1:"+AI.getAddress().getPort());r.add("app.ai.service-token",()->"synthetic-matching-token");r.add("app.ai.worker.enabled",()->true);r.add("app.ai.consult-worker.enabled",()->false);r.add("app.ai.recommend-worker.enabled",()->true);r.add("app.ai.dispatch-delay-ms",()->30);r.add("app.ai.worker-initial-delay-ms",()->50);r.add("app.ai.timeout-seconds",()->3);r.add("app.ai.snapshot-directory",()->SNAPSHOTS.toString());r.add("app.ai.daily-recommendation-limit",()->2);r.add("app.matching.worker.enabled",()->true);r.add("app.matching.expiry-delay-ms",()->40);}
    @Value("${local.server.port}")int port;@Autowired JdbcTemplate jdbc;@Autowired JsonMapper json;@Autowired RecommendationWorker worker;
    @Autowired MatchingService matchingService;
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
    JsonNode notices(Browser member) throws Exception {
        var response = member.call("GET", "/notifications", null, null, false);
        ok(response);
        return data(response).path("items");
    }
    @AfterAll static void stop(){AI.stop(0);}
    @Test void recommendationsAndSupportRequestsNotifyOnlyTheRecipientWithoutDuplicates() throws Exception {
        var owner = member();
        var developer = member();
        var other = member();
        profile(developer, true);
        profile(other, true);
        var posting = posting(owner);
        String postingId = posting.path("postingId").asText();
        success(owner, developer, posting);
        var recommended = notices(developer).get(0);
        assertEquals("AI_RECOMMENDED:" + postingId, recommended.path("eventKey").asText());
        assertEquals("POSTING", recommended.path("targetKind").asText());
        assertEquals(postingId, recommended.path("targetId").asText());
        assertTrue(notices(other).isEmpty());
        assertTrue(notices(owner).isEmpty());

        String readPath = "/notifications/" + recommended.path("id").asText() + "/read";
        error(other.call("POST", readPath, null, null, true), 404, "RESOURCE_NOT_FOUND");
        ok(developer.call("POST", readPath, null, null, true));
        long run = success(owner, developer, posting);
        var afterRepeat = notices(developer);
        assertEquals(1, afterRepeat.size());
        assertEquals(recommended.path("id"), afterRepeat.get(0).path("id"));
        assertFalse(afterRepeat.get(0).path("readAt").isNull());

        String path = "/postings/" + postingId + "/support-invitations";
        var body = inviteBody(posting, developer, run);
        String requestKey = key();
        var request = owner.call("POST", path, body, requestKey, true);
        assertEquals(201, request.statusCode(), request.body());
        assertEquals(data(request), data(owner.call("POST", path, body, requestKey, true)));
        var received = notices(developer);
        assertEquals(2, received.size());
        assertEquals("SUPPORT_INVITATION_RECEIVED:" + data(request).path("invitationId").asText(),
                received.get(0).path("eventKey").asText());
        assertEquals(postingId, received.get(0).path("targetId").asText());
        assertEquals(0, apps(posting));
    }
    @Test void recommendationStoresExactWireAndShowsEligibleDeveloperWithReasons()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var hidden=member();profile(hidden,false);var p=posting(owner);long id=success(owner,dev,p);
        var view=owner.call("GET","/postings/"+p.path("postingId").asText()+"/recommendations",null,null,false);ok(view);assertEquals(1,data(view).path("developers").size());assertEquals(Long.toString(dev.id),data(view).path("developers").get(0).path("memberId").asText());assertFalse(data(view).path("developers").get(0).path("reasons").isEmpty());
        String request=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,id);var snap=jdbc.queryForMap("SELECT request_hash,request_object_key FROM ai_request_snapshots WHERE ai_run_id=?",id);byte[] raw=Files.readAllBytes(SNAPSHOTS.resolve((String)snap.get("request_object_key")));assertArrayEquals(raw,REQUESTS.get(request));assertEquals(sha(raw),snap.get("request_hash"));assertEquals(1,CALLS.get(request));assertEquals(1,json.readTree(raw).path("payload").path("candidates").size());assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM recommendation_candidates WHERE ai_run_id=?",Integer.class,id));
        var out=Path.of("target/matching-contract-fixtures");Files.createDirectories(out);Files.write(out.resolve("RECOMMEND_request.json"),raw);Files.write(out.resolve("RECOMMEND_response.json"),RESPONSES.get(request));assertFalse(view.body().contains("synthetic-matching-token"));
    }
    @Test void recommendationOverlayUsesLatestRequestAndActualApplicationForThisPosting() throws Exception {
        var owner = member();
        var developer = member();
        profile(developer, true);
        var p = posting(owner);
        long run = success(owner, developer, p);
        String path = "/postings/" + p.path("postingId").asText() + "/recommendations";
        var separate = posting(owner);
        invite(owner, developer, separate, null);
        assertTrue(firstRecommended(owner, path).path("supportRequest").isNull());

        var first = invite(owner, developer, p, run);
        var active = firstRecommended(owner, path);
        assertEquals(first.path("invitationId"), active.path("supportRequest").path("invitationId"));
        assertEquals("PENDING", active.path("supportRequest").path("status").asText());
        assertTrue(active.path("application").isNull());
        String decline = "/support-invitations/" + first.path("invitationId").asText() + "/decline";
        ok(developer.call("POST", decline, Map.of("expectedVersion", first.path("rowVersion").asLong()), key(), true));
        assertEquals("DECLINED", firstRecommended(owner, path).path("supportRequest").path("status").asText());

        var second = invite(owner, developer, p, run);
        assertEquals(second.path("invitationId"), firstRecommended(owner, path).path("supportRequest").path("invitationId"));
        var submitted = apply(developer, p, proposal(p, second), key());
        assertEquals(201, submitted.statusCode(), submitted.body());
        var applied = firstRecommended(owner, path);
        assertEquals("APPLIED", applied.path("supportRequest").path("status").asText());
        assertEquals("SUBMITTED", applied.path("application").path("status").asText());
        assertEquals(data(submitted).path("applicationId"), applied.path("application").path("applicationId"));
        error(developer.call("GET", path, null, null, false), 404, "RESOURCE_NOT_FOUND");
    }

    private JsonNode firstRecommended(Browser owner, String path) throws Exception {
        var view = owner.call("GET", path, null, null, false);
        ok(view);
        assertEquals("SUCCEEDED", data(view).path("job").path("status").asText());
        assertEquals(1, data(view).path("developers").size());
        return data(view).path("developers").get(0);
    }
    @Test void recommendationPolicyOwnerVersionAndCsrfAreChecked()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var stranger=member();var p=posting(owner);String path="/postings/"+p.path("postingId").asText()+"/recommendations";
        ok(owner.call("GET","/ai-recommendation-policy",null,null,false));error(owner.call("POST",path,recommendInput(),key(),false),403,"CSRF_INVALID");error(stranger.call("POST",path,recommendInput(),key(),true),404,"RESOURCE_NOT_FOUND");error(owner.call("POST",path,Map.of("expectedVersion",99,"allowAiUse",true,"consentVersion","recommend-dev-v1"),key(),true),409,"STALE_REVISION");error(owner.call("POST",path,Map.of("expectedVersion",1,"allowAiUse",true,"consentVersion","old"),key(),true),409,"POLICY_CHANGED");assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM ai_runs WHERE requested_by=?",Integer.class,owner.id));
    }
    @Test void recommendationReplayAndPendingConflictDoNotDuplicateModelCall()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);long revision=p.path("postingRevisionId").asLong();MODES.put(revision,"BLOCK");TARGET.put(revision,dev.id);String k=key();long id=start(owner,p,k);assertTrue(entered.await(4,TimeUnit.SECONDS));assertEquals(id,start(owner,p,k));error(owner.call("POST","/postings/"+p.path("postingId").asText()+"/recommendations",recommendInput(),key(),true),409,"AI_ALREADY_RUNNING");release.countDown();await(owner,id,"SUCCEEDED");String request=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,id);assertEquals(1,CALLS.get(request));var other=member();error(other.call("GET","/ai-runs/"+id,null,null,false),404,"RESOURCE_NOT_FOUND");
    }
    @Test void profileOptOutDuringModelCallMakesResultStale()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);MODES.put(p.path("postingRevisionId").asLong(),"BLOCK");TARGET.put(p.path("postingRevisionId").asLong(),dev.id);long id=start(owner,p,key());assertTrue(entered.await(4,TimeUnit.SECONDS));ok(dev.call("PUT","/members/me/profile",profile(3,false),key(),true));release.countDown();assertTrue(await(owner,id,"STALE").path("result").isNull());assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM recommendation_candidates WHERE ai_run_id=?",Integer.class,id));
        assertTrue(notices(dev).isEmpty());
    }
    @Test void unpublishingAloneHidesTheOldRecommendationEvenAfterReplay()throws Exception{
        var owner=member();var developer=member();String original=key();
        profile(developer,false);
        publishProfile(developer,original);
        var post=posting(owner);
        long id=success(owner,developer,post);
        var privateProfile=profile(3,true);
        privateProfile.put("isPublic",false);
        ok(developer.call("PUT","/members/me/profile",privateProfile,key(),true));
        ok(developer.call("PUT","/members/me/profile",profile(2,true),original,true));
        var view=owner.call("GET","/postings/"+post.path("postingId").asText()+"/recommendations",null,null,false);
        ok(view);
        assertTrue(data(view).path("developers").isArray());
        assertTrue(data(view).path("developers").isEmpty());
        assertEquals(id,data(view).path("job").path("aiRunId").asLong());
        assertEquals("STALE",data(view).path("job").path("status").asText());
        assertTrue(data(view).path("job").path("result").isNull());
        assertEquals(0,jdbc.queryForObject("SELECT is_public FROM developer_profiles WHERE member_id=?",Integer.class,developer.id));
        error(owner.call("GET","/developer-profiles/"+developer.id,null,null,false),404,"RESOURCE_NOT_FOUND");
    }
    @Test void staleSuccessfulRecommendationCannotInviteChangedProfile()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);long id=success(owner,dev,p);var changed=profile(3,true);changed.put("headline","변경한 경험 소개");ok(dev.call("PUT","/members/me/profile",changed,key(),true));assertTrue(await(owner,id,"STALE").path("result").isNull());error(owner.call("POST","/postings/"+p.path("postingId").asText()+"/support-invitations",inviteBody(p,dev,id),key(),true),409,"STALE_REVISION");
    }
    @Test void malformedUnavailableAndTimeoutResponsesNeverBecomeRecommendations()throws Exception{
        for(String mode:List.of("BAD_ID","BAD_CONTEXT","FAIL","TIMEOUT")){
            var owner=member();var dev=member();profile(dev,true);var p=posting(owner);MODES.put(p.path("postingRevisionId").asLong(),mode);TARGET.put(p.path("postingRevisionId").asLong(),dev.id);long id=start(owner,p,key());var result=await(owner,id,"FAILED");assertEquals(mode.equals("FAIL")?"MODEL_NOT_CONFIGURED":mode.equals("TIMEOUT")?"MODEL_TIMEOUT":"AI_OUTPUT_INVALID",result.path("error").path("code").asText());assertFalse(result.toString().contains("private-provider-detail"));assertTrue(result.path("result").isNull());assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM recommendation_candidates WHERE ai_run_id=?",Integer.class,id));String request=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,id);assertEquals(1,CALLS.get(request));
        }
    }
    @Test void noEligibleProfilesAndNoAiMatchesAreDifferentStates()throws Exception{
        var owner=member();var p=posting(owner);error(owner.call("POST","/postings/"+p.path("postingId").asText()+"/recommendations",recommendInput(),key(),true),409,"NO_ELIGIBLE_CANDIDATES");var dev=member();profile(dev,true);MODES.put(p.path("postingRevisionId").asLong(),"NO_MATCH");long id=start(owner,p,key());var result=await(owner,id,"SUCCEEDED");assertEquals("NO_CANDIDATES",result.path("result").path("outcome").asText());assertTrue(result.path("result").path("candidates").isEmpty());
    }
    @Test void recommendationConsentWithdrawalHidesResultAndBlocksUse()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);long id=success(owner,dev,p);String k=key();ok(owner.call("DELETE","/ai-runs/"+id+"/consent",null,k,true));ok(owner.call("DELETE","/ai-runs/"+id+"/consent",null,k,true));assertTrue(await(owner,id,"STALE").path("result").isNull());error(owner.call("POST","/postings/"+p.path("postingId").asText()+"/support-invitations",inviteBody(p,dev,id),key(),true),409,"STALE_REVISION");
    }
    @Test void invitationDefaultsTo48HoursAndCanBeAdjustedWithoutCreatingApplication()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);var before=java.time.Instant.now();var inv=invite(owner,dev,p,null);var expiry=java.time.OffsetDateTime.parse(inv.path("expiresAt").asText()).toInstant();assertTrue(expiry.isAfter(before.plusSeconds(47*3600))&&expiry.isBefore(before.plusSeconds(49*3600)));assertEquals(48,inv.path("responseHours").asInt());assertEquals("DIRECT_INVITE",inv.path("route").asText());assertEquals(0,apps(p));
        String path="/support-invitations/"+inv.path("invitationId").asText(),k=key();var body=Map.of("expectedVersion",1,"responseHours",72);var r=owner.call("PATCH",path,body,k,true);ok(r);assertEquals(2,data(r).path("rowVersion").asLong());assertEquals(72,data(r).path("responseHours").asInt());assertEquals(data(r),data(owner.call("PATCH",path,body,k,true)));error(dev.call("PATCH",path,Map.of("expectedVersion",2,"responseHours",24),key(),true),403,"ACTION_NOT_ALLOWED");
        assertEquals(0,data(owner.call("GET","/postings/"+p.path("postingId").asText()+"/applications",null,null,false)).path("items").size());
    }
    @Test void invitationDeadlineIsCappedAtRecruitmentDeadlineAndInvalidTargetsFail()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);jdbc.update("UPDATE postings SET recruit_deadline=DATE_ADD(UTC_TIMESTAMP(6),INTERVAL 2 HOUR) WHERE id=?",p.path("postingId").asLong());var inv=invite(owner,dev,p,null);assertTrue(java.time.OffsetDateTime.parse(inv.path("expiresAt").asText()).toInstant().isBefore(java.time.Instant.now().plusSeconds(3*3600)));var stranger=member();error(stranger.call("POST","/postings/"+p.path("postingId").asText()+"/support-invitations",inviteBody(p,dev,null),key(),true),404,"RESOURCE_NOT_FOUND");var self=inviteBody(p,owner,null);error(owner.call("POST","/postings/"+p.path("postingId").asText()+"/support-invitations",self,key(),true),400,"VALIDATION_FAILED");error(owner.call("POST","/postings/"+p.path("postingId").asText()+"/support-invitations",inviteBody(p,dev,null),key(),true),409,"INVITATION_ALREADY_PENDING");
    }
    @Test void schedulerExpiresRequestWithoutAcceptanceAndAllowsNewRequest()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);var inv=invite(owner,dev,p,null);long id=inv.path("invitationId").asLong();jdbc.update("UPDATE invitations SET expires_at=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 SECOND) WHERE id=?",id);for(int n=0;n<100;n++){if(jdbc.queryForObject("SELECT status FROM invitations WHERE id=?",String.class,id).equals("EXPIRED"))break;Thread.sleep(20);}assertEquals("EXPIRED",jdbc.queryForObject("SELECT status FROM invitations WHERE id=?",String.class,id));assertEquals(0,apps(p));error(owner.call("PATCH","/support-invitations/"+id,Map.of("expectedVersion",2,"responseHours",48),key(),true),409,"INVITATION_NOT_PENDING");var again=invite(owner,dev,p,null);assertNotEquals(inv.path("invitationId"),again.path("invitationId"));
    }
    @Test void onlyRecipientDeclinesAndOnlySenderCancels() throws Exception {
        var owner = member();
        var developer = member();
        var outsider = member();
        profile(developer, true);
        var posting = posting(owner);
        var otherPosting = posting(owner);
        invite(owner, developer, otherPosting, null);
        var first = invite(owner, developer, posting, null);
        String period = "?box=SENT&postingId=" + posting.path("postingId").asText();
        var pending = data(owner.call("GET", "/members/me/support-invitations" + period, null, null, false));
        assertEquals(1, pending.path("items").size());
        assertEquals(first.path("invitationId"), pending.path("items").get(0).path("invitationId"));
        assertEquals(first.path("recipientNickname"), pending.path("items").get(0).path("recipientNickname"));
        assertFalse(first.path("recipientNickname").asText().isBlank());
        assertTrue(data(outsider.call("GET", "/members/me/support-invitations" + period, null, null, false))
                .path("items").isEmpty());

        String firstId = first.path("invitationId").asText();
        String declinePath = "/support-invitations/" + firstId + "/decline";
        var decision = Map.of("expectedVersion", 1);
        String declineKey = key();
        error(owner.call("POST", declinePath, decision, key(), true), 403, "ACTION_NOT_ALLOWED");
        var declined = developer.call("POST", declinePath, decision, declineKey, true);
        ok(declined);
        assertEquals("DECLINED", data(declined).path("status").asText());
        assertEquals(data(declined), data(developer.call("POST", declinePath, decision, declineKey, true)));
        assertSupportNotice(owner, developer, outsider, "SUPPORT_INVITATION_DECLINED:" + firstId, posting);

        var second = invite(owner, developer, posting, null);
        String secondId = second.path("invitationId").asText();
        String cancelPath = "/support-invitations/" + secondId + "/cancel";
        String cancelKey = key();
        error(developer.call("POST", cancelPath, decision, key(), true), 403, "ACTION_NOT_ALLOWED");
        var canceled = owner.call("POST", cancelPath, decision, cancelKey, true);
        ok(canceled);
        assertEquals("CANCELED", data(canceled).path("status").asText());
        assertEquals(data(canceled), data(owner.call("POST", cancelPath, decision, cancelKey, true)));
        assertSupportNotice(developer, owner, outsider, "SUPPORT_INVITATION_CANCELED:" + secondId, posting);

        var sent = data(owner.call("GET", "/members/me/support-invitations" + period, null, null, false));
        assertEquals(List.of("CANCELED", "DECLINED"),
                sent.path("items").valueStream().map(row -> row.path("status").asText()).toList());
        error(outsider.call("GET", "/support-invitations/" + firstId, null, null, false), 404, "RESOURCE_NOT_FOUND");
        assertEquals(0, apps(posting));
    }

    private void assertSupportNotice(Browser recipient, Browser actor, Browser outsider, String event, JsonNode posting)
            throws Exception {
        var matches = notices(recipient).valueStream().filter(row -> event.equals(row.path("eventKey").asText())).toList();
        assertEquals(1, matches.size(), event);
        assertEquals("POSTING", matches.getFirst().path("targetKind").asText());
        assertEquals(posting.path("postingId"), matches.getFirst().path("targetId"));
        for (var viewer : List.of(actor, outsider))
            assertTrue(notices(viewer).valueStream().noneMatch(row -> event.equals(row.path("eventKey").asText())), event);
    }
    @Test void directApplicationWorksWithoutAiOptInAndMissingAnswersStayUnanswered()throws Exception{
        var owner=member();var dev=member();profile(dev,false);var p=posting(owner);var r=apply(dev,p,proposal(p,null),key());assertEquals(201,r.statusCode(),r.body());var app=data(r);assertEquals("DIRECT_APPLICATION",app.path("route").asText());assertEquals("SUBMITTED",app.path("status").asText());assertEquals(3000000,app.path("quoteAmountWon").asLong());assertEquals("UNANSWERED",app.path("answers").get(1).path("state").asText());assertTrue(app.path("answers").get(1).path("text").isNull());assertFalse(app.path("profileSnapshot").isNull());ok(owner.call("GET","/applications/"+app.path("applicationId").asText(),null,null,false));
        var out=Path.of("target/matching-contract-fixtures");Files.createDirectories(out);Files.write(out.resolve("application.json"),json.writeValueAsBytes(app));
    }
    @Test void directInvitationBecomesAppliedOnlyAfterActualSubmissionAndReplayIsSafe()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);var inv=invite(owner,dev,p,null);var body=proposal(p,inv);String k=key();var r=apply(dev,p,body,k);assertEquals(201,r.statusCode(),r.body());assertEquals("DIRECT_INVITE",data(r).path("route").asText());assertEquals(inv.path("invitationId"),data(r).path("invitationId"));assertEquals(data(r),data(apply(dev,p,body,k)));assertEquals("APPLIED",data(dev.call("GET","/support-invitations/"+inv.path("invitationId").asText(),null,null,false)).path("status").asText());error(apply(dev,p,body,key()),409,"APPLICATION_EXISTS");assertEquals(1,apps(p));
    }
    @Test void aiInvitationPathListsOnlyRealSubmittedApplication()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var second=member();profile(second,true);var p=posting(owner);long run=success(owner,dev,p);var inv=invite(owner,dev,p,run);invite(owner,second,p,null);assertEquals(0,apps(p));var r=apply(dev,p,proposal(p,inv),key());assertEquals(201,r.statusCode(),r.body());assertEquals("AI_RECOMMENDATION_INVITE",data(r).path("route").asText());var received=owner.call("GET","/postings/"+p.path("postingId").asText()+"/applications",null,null,false);ok(received);assertEquals(1,data(received).path("items").size());assertEquals(Long.toString(dev.id),data(received).path("items").get(0).path("applicantId").asText());
    }
    @Test void expiredInvitationDoesNotAutoAcceptButPublicDirectApplyIsStillPossible()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);var inv=invite(owner,dev,p,null);jdbc.update("UPDATE invitations SET expires_at=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 SECOND) WHERE id=?",inv.path("invitationId").asLong());String retryKey=key();var expired=apply(dev,p,proposal(p,inv),retryKey); // The expiry scheduler can cause a transient lock conflict; retry the same idempotent action.
        for(int retry=0;expired.statusCode()==503&&retry<3;retry++){Thread.sleep(50);expired=apply(dev,p,proposal(p,inv),retryKey);}error(expired,409,"INVITATION_NOT_PENDING");assertEquals(0,apps(p));
        // Wait for the existing scheduler transition before exercising the independent public path.
        long invitationId=inv.path("invitationId").asLong();
        for(int attempt=0;attempt<100;attempt++){
            if("EXPIRED".equals(jdbc.queryForObject("SELECT status FROM invitations WHERE id=?",String.class,invitationId)))break;
            Thread.sleep(20);
        }
        assertEquals("EXPIRED",jdbc.queryForObject("SELECT status FROM invitations WHERE id=?",String.class,invitationId));
        var direct=apply(dev,p,proposal(p,null),key());assertEquals(201,direct.statusCode(),direct.body());assertEquals("DIRECT_APPLICATION",data(direct).path("route").asText());
    }
    @Test void wrongPostingVersionAndExpiredPostingBlockInvitationAndApplication()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);var invBody=inviteBody(p,dev,null);invBody.put("postingRevisionId","99999999");error(owner.call("POST","/postings/"+p.path("postingId").asText()+"/support-invitations",invBody,key(),true),409,"STALE_REVISION");var app=proposal(p,null);app.put("postingRevisionId","99999999");error(apply(dev,p,app,key()),409,"STALE_REVISION");jdbc.update("UPDATE postings SET recruit_deadline=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 SECOND) WHERE id=?",p.path("postingId").asLong());error(apply(dev,p,proposal(p,null),key()),409,"POSTING_NOT_OPEN");assertEquals(0,apps(p));
    }
    @Test void invalidAnswerIdsAndBodiesLeaveNoApplicationOrAppliedInvitation()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);var inv=invite(owner,dev,p,null);var body=proposal(p,inv);var first=(Map<?,?>)((List<?>)body.get("answers")).get(0);body.put("answers",List.of(first,first));error(apply(dev,p,body,key()),400,"VALIDATION_FAILED");body.put("answers",List.of(Map.of("itemId","999999","state","INCLUDED","text","허위")));error(apply(dev,p,body,key()),400,"VALIDATION_FAILED");body.put("answers",List.of(Map.of("itemId",p.path("items").get(0).path("itemId").asText(),"state","INCLUDED","text","x".repeat(2001))));error(apply(dev,p,body,key()),400,"VALIDATION_FAILED");assertEquals(0,apps(p));assertEquals("PENDING",jdbc.queryForObject("SELECT status FROM invitations WHERE id=?",String.class,inv.path("invitationId").asLong()));
    }
    @Test void incompletePrivateSnapshotIsRejectedWithoutReturningAnInternalError() {
        for(String scope:List.of("{}","[]","null")) {
            var row=new MatchingMapper.ApplicationRow(11,12,13,14,15,null,"DIRECT_APPLICATION","SUBMITTED",1,
                1900000,14,null,scope,"{}","b".repeat(64),java.time.LocalDateTime.now(),"합성 개발자",null);
            var failure=assertThrows(com.ssafy.scope.common.ApiException.class,()->matchingService.decodeSnapshot(row));
            assertEquals(409,failure.status);
            assertEquals("APPLICATION_CONTENT_UNSUPPORTED",failure.code);
        }
    }

    private JsonNode received(Browser owner,JsonNode posting,int count)throws Exception {
        var response=owner.call("GET","/postings/"+posting.path("postingId").asText()+"/applications",null,null,false);
        ok(response);
        var rows=data(response).path("items");
        assertEquals(count,rows.size());
        assertEquals(count,apps(posting));
        return rows;
    }

    @Test void proposalsProgressFromZeroToOneToOneToTwoAndStayPrivate() throws Exception {
        var client=member();var first=member();var second=member();
        profile(first,true);profile(second,true);
        var post=posting(client);
        var invitation=invite(client,first,post,null);
        received(client,post,0);
        error(apply(second,post,proposal(post,invitation),key()),404,"RESOURCE_NOT_FOUND");
        received(client,post,0);
        var one=apply(first,post,proposal(post,invitation),key());
        assertEquals(201,one.statusCode(),one.body());
        var firstRow=received(client,post,1).get(0);
        assertEquals("DIRECT_INVITE",firstRow.path("route").asText());
        var next=invite(client,second,post,null);
        assertEquals(firstRow,received(client,post,1).get(0));
        var other=proposal(post,next);
        other.put("quoteAmountWon",1965000L);
        other.put("durationDays",16);
        other.put("additionalCosts","도메인 갱신 비용만 별도입니다.");
        var two=apply(second,post,other,key());
        assertEquals(201,two.statusCode(),two.body());
        var both=received(client,post,2);
        for(var submitted:List.of(data(one),data(two))) {
            var row=both.valueStream().filter(r->r.path("applicationId").equals(submitted.path("applicationId"))).findFirst().orElseThrow();
            for(var field:List.of("applicantId","applicationRevisionId","route","durationDays","quoteAmountWon"))
                assertEquals(submitted.path(field),row.path(field),field);
            var path="/applications/"+submitted.path("applicationId").asText();
            var mine=submitted.path("applicantId").asLong()==first.id?first:second;
            var competitor=mine==first?second:first;
            assertEquals(submitted,data(client.call("GET",path,null,null,false)));
            assertEquals(submitted,data(mine.call("GET",path,null,null,false)));
            error(competitor.call("GET",path,null,null,false),404,"RESOURCE_NOT_FOUND");
        }
        var guest=new Browser().call("GET","/postings/"+post.path("postingId").asText(),null,null,false);
        ok(guest);
        assertFalse(guest.body().contains("1965000"));
        assertFalse(guest.body().contains("도메인 갱신 비용"));
    }

    @Test void restrictedDeveloperCannotSubmitEvenWithAPreviousInvitation() throws Exception {
        var owner=member();var developer=member();profile(developer,true);
        var post=posting(owner);var request=invite(owner,developer,post,null);
        jdbc.update("UPDATE members SET status='RESTRICTED' WHERE id=?",developer.id);
        error(apply(developer,post,proposal(post,request),key()),403,"NEW_TRADE_NOT_ALLOWED");
        error(apply(developer,post,proposal(post,null),key()),403,"NEW_TRADE_NOT_ALLOWED");
        received(owner,post,0);
        assertEquals("PENDING",jdbc.queryForObject("SELECT status FROM invitations WHERE id=?",String.class,request.path("invitationId").asLong()));
    }

    @Test void proposalAndInvitationArePrivateToTheirParties()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var stranger=member();var p=posting(owner);var inv=invite(owner,dev,p,null);var app=apply(dev,p,proposal(p,inv),key());assertEquals(201,app.statusCode(),app.body());String appId=data(app).path("applicationId").asText();error(stranger.call("GET","/applications/"+appId,null,null,false),404,"RESOURCE_NOT_FOUND");error(stranger.call("GET","/support-invitations/"+inv.path("invitationId").asText(),null,null,false),404,"RESOURCE_NOT_FOUND");error(stranger.call("GET","/postings/"+p.path("postingId").asText()+"/applications",null,null,false),404,"RESOURCE_NOT_FOUND");assertEquals(1,data(dev.call("GET","/members/me/applications",null,null,false)).path("items").size());assertEquals(0,data(stranger.call("GET","/members/me/applications",null,null,false)).path("items").size());ok(dev.call("GET","/members/me/support-invitations?box=RECEIVED",null,null,false));
    }
    @Test void concurrentApplicationsCreateOneSubmittedRevision()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);var body=proposal(p,null);var pool=Executors.newFixedThreadPool(2);try{var a=pool.submit(()->apply(dev,p,body,key()));var b=pool.submit(()->apply(dev,p,body,key()));var codes=List.of(a.get().statusCode(),b.get().statusCode());assertTrue(codes.contains(201)&&codes.contains(409));assertEquals(1,apps(p));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM application_revisions WHERE posting_id=?",Integer.class,p.path("postingId").asLong()));}finally{pool.shutdownNow();}
    }
    @Test void corruptRequestSnapshotFailsBeforeModelCall()throws Exception{
        var owner=member();var dev=member();profile(dev,true);var p=posting(owner);ReflectionTestUtils.setField(worker,"ready",false);long id=start(owner,p,key());String object=jdbc.queryForObject("SELECT request_object_key FROM ai_request_snapshots WHERE ai_run_id=?",String.class,id);Files.writeString(SNAPSHOTS.resolve(object),"{}");ReflectionTestUtils.setField(worker,"ready",true);assertEquals("AI_REQUEST_UNAVAILABLE",await(owner,id,"FAILED").path("error").path("code").asText());String request=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,id);assertFalse(CALLS.containsKey(request));
    }
}
