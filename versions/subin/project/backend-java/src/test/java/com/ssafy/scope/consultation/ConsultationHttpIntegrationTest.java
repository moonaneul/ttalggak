package com.ssafy.scope.consultation;
import com.ssafy.scope.auth.SessionActor;
import com.ssafy.scope.common.ApiException;
import com.sun.net.httpserver.HttpServer;
import java.net.*;
import java.net.http.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.*;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_CONSULTATION_INTEGRATION",matches="true")
class ConsultationHttpIntegrationTest {
    static final JsonMapper JSON=JsonMapper.builder().build();
    static final ConcurrentMap<String,byte[]> RECEIVED=new ConcurrentHashMap<>();
    static final ConcurrentMap<String,Integer> CALLS=new ConcurrentHashMap<>();
    static volatile CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);
    static final Path SNAPSHOTS;
    static final HttpServer AI;
    static {
        try{
            SNAPSHOTS=Files.createTempDirectory("consult-snapshots-test-");AI=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);AI.setExecutor(Executors.newCachedThreadPool(r->{var t=new Thread(r);t.setDaemon(true);return t;}));
            AI.createContext("/internal/v3/analyses",exchange->{
                byte[] raw=exchange.getRequestBody().readAllBytes();var q=JSON.readTree(raw);String request=q.path("request_id").asText();RECEIVED.put(request,raw);CALLS.merge(request,1,Integer::sum);
                try{
                    assertEquals("synthetic-internal-token",exchange.getRequestHeaders().getFirst("X-Internal-Token"));assertEquals(sha(raw),exchange.getRequestHeaders().getFirst("X-Request-SHA256"));
                    String mode=q.path("payload").path("brief").asText();
                    if(mode.equals("BLOCK")){entered.countDown();release.await(8,TimeUnit.SECONDS);}
                    if(mode.equals("TIMEOUT"))Thread.sleep(1600);
                    var response=new LinkedHashMap<String,Object>();response.put("schema_version",q.path("schema_version").asText());response.put("request_id",request);response.put("task","CONSULT");response.put("context_echo",JSON.convertValue(q.path("context"),Object.class));response.put("status","OK");response.put("error",null);response.put("warnings",List.of("합성 테스트 응답"));
                    String source=q.path("sources").get(0).path("source_id").asText();response.put("used_source_ids",List.of(source));
                    Map<String,Object> suggested=Map.of("item_id","ai-proposed-item","item_key","booking","kind","FEATURE","title","예약 접수","text","사장님 요청에 따른 제안","state","UNDECIDED","source_ids",List.of(source));
                    response.put("result",Map.of("suggested_items",List.of(suggested),"excluded_item_keys",List.of(),"questions",List.of(Map.of("question_id","q-1","related_item_ids",List.of("ai-proposed-item"),"question","예약 간격은 어떻게 할까요?","reason","초안에 없습니다.")),"unresolved_topics",List.of("예약 간격")));
                    if(mode.equals("CHOICES")){
                        var choices=new ArrayList<Object>();choices.add(suggested);choices.add(Map.of("item_id","not-selected","item_key","menu","kind","FEATURE","title","메뉴 소개","text","선택하지 않은 항목","state","KNOWN","source_ids",List.of(source)));
                        for(var existing:q.path("payload").path("known_items")){var changed=new HashMap<String,Object>(JSON.convertValue(existing,Map.class));changed.put("text","AI 제안 수정 내용");changed.put("source_ids",List.of(source));choices.add(changed);}
                        response.put("result",Map.of("suggested_items",choices,"excluded_item_keys",List.of(),"questions",List.of(Map.of("question_id","q-1","related_item_ids",List.of("ai-proposed-item"),"question","예약 간격?","reason","확인 필요"),Map.of("question_id","q-2","related_item_ids",List.of("ai-proposed-item"),"question","예약금?","reason","확인 필요")),"unresolved_topics",List.of()));
                    }
                    if (mode.equals("LEGACY_REPLIES")) {
                        var choices = new ArrayList<Object>();
                        choices.add(suggested);
                        for (String reply : List.of("네", "네 그랬으면 좋겠어요", "얼마정도 드나요 이정도 만들려면?",
                                "3달 내에 되었으면 좋겠어요", "세 달", "최대 2개월", "다음 달까지", "일정 협의 가능")) {
                            int index = choices.size();
                            choices.add(Map.of("item_id", "old-" + index, "item_key", "old_" + index, "kind", "FEATURE",
                                "title", index == 2 ? "추가 요청" : reply, "text", index == 3 ? "비용 문의" : reply,
                                "state", "KNOWN", "source_ids", List.of(source)));
                        }
                        choices.add(Map.of("item_id", "refund", "item_key", "refund", "kind", "CONDITION",
                            "title", "환불 가능 기간", "text", "3개월 이내에 환불할 수 있습니다.",
                            "state", "KNOWN", "source_ids", List.of(source)));
                        choices.add(Map.of("item_id", "like", "item_key", "like", "kind", "FEATURE",
                            "title", "좋아요", "text", "후기에 좋아요를 표시합니다.",
                            "state", "KNOWN", "source_ids", List.of(source)));
                        choices.add(Map.of("item_id", "internal", "item_key", "internal", "kind", "FEATURE",
                            "title", "q-delivery_date", "text", "희망 일정",
                            "state", "KNOWN", "source_ids", List.of(source)));
                        choices.add(Map.of("item_id", "no-source", "item_key", "missing", "kind", "FEATURE",
                            "title", "검색", "text", "출처 없는 항목",
                            "state", "KNOWN", "source_ids", List.of()));
                        response.put("result", Map.of("suggested_items", choices, "excluded_item_keys", List.of(),
                            "questions", List.of(), "unresolved_topics", List.of()));
                    }
                    int status=200;
                    if(mode.equals("BAD_CONTEXT")){var c=new HashMap<>(JSON.convertValue(q.path("context"),Map.class));c.put("scope_hash","0".repeat(64));response.put("context_echo",c);}
                    if(mode.equals("BAD_SOURCE"))response.put("used_source_ids",List.of("not-in-request"));
                    if(mode.equals("ERROR")){status=503;response.put("status","ERROR");response.put("result",null);response.put("error",Map.of("code","MODEL_NOT_CONFIGURED","message","private-provider-detail","retryable",false));}
                    if(mode.equals("GATEWAY_TIMEOUT")||mode.equals("INVALID_OUTPUT")){
                        status=mode.equals("GATEWAY_TIMEOUT")?504:502;
                        response.put("status","ERROR");response.put("result",null);response.put("error",Map.of(
                            "code",status==504?"MODEL_TIMEOUT":"OUTPUT_INVALID","message","synthetic gateway error","retryable",status==504));
                    }
                    if(mode.equals("LARGE"))response.put("warnings",List.of("x".repeat(300000)));
                    byte[] body=JSON.writeValueAsBytes(response);exchange.getResponseHeaders().set("Content-Type","application/json");exchange.sendResponseHeaders(status,body.length);exchange.getResponseBody().write(body);
                }catch(Exception|AssertionError ignored){}finally{exchange.close();}
            });AI.start();
        }catch(Exception e){throw new ExceptionInInitializerError(e);}
    }
    @DynamicPropertySource static void properties(DynamicPropertyRegistry r){r.add("app.ai.recommend-worker.enabled",()->false);r.add("app.ai.compare-worker.enabled",()->false);r.add("app.ai.base-url",()->"http://127.0.0.1:"+AI.getAddress().getPort());r.add("app.ai.service-token",()->"synthetic-internal-token");r.add("app.ai.worker.enabled",()->true);r.add("app.ai.dispatch-delay-ms",()->30);r.add("app.ai.worker-initial-delay-ms",()->50);r.add("app.ai.timeout-seconds",()->1);r.add("app.ai.daily-consultation-limit",()->2);r.add("app.ai.snapshot-directory",()->SNAPSHOTS.toString());}
    static String sha(byte[] b){try{return HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(b));}catch(Exception e){throw new RuntimeException(e);}}
    @Value("${local.server.port}")int port;@Autowired JdbcTemplate jdbc;@Autowired JsonMapper json;@Autowired ConsultationTransactions transactions;@Autowired ConsultationWorker worker;@Autowired AiSnapshotStore store;@Autowired TransactionTemplate transaction;
    @BeforeEach void setup(){assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));entered=new CountDownLatch(1);release=new CountDownLatch(1);}
    @AfterEach void cleanup(){release.countDown();ReflectionTestUtils.setField(worker,"ready",true);SecurityContextHolder.clearContext();}
    class Browser{
        final HttpClient client=HttpClient.newBuilder().cookieHandler(new CookieManager(null,CookiePolicy.ACCEPT_ALL)).build();String token,login;long id;
        HttpResponse<String> call(String method,String path,Object body,String key,boolean csrf)throws Exception{
            var b=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1"+path)).timeout(java.time.Duration.ofSeconds(15)).header("Content-Type","application/json");if(csrf&&token!=null)b.header("X-CSRF-TOKEN",token);if(key!=null)b.header("Idempotency-Key",key);
            return client.send(b.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body))).build(),HttpResponse.BodyHandlers.ofString());
        }
        void token()throws Exception{token=data(call("GET","/csrf",null,null,false)).path("token").asText();}
    }
    JsonNode data(HttpResponse<String> r){return json.readTree(r.body()).path("data");}
    void ok(HttpResponse<String> r){assertEquals(200,r.statusCode(),r.body());}
    void error(HttpResponse<String> r,int status,String code){assertEquals(status,r.statusCode(),r.body());assertEquals(code,json.readTree(r.body()).path("error").path("code").asText());}
    String key(){return UUID.randomUUID().toString();}
    Browser member()throws Exception{var b=new Browser();b.token();b.login="c_"+UUID.randomUUID().toString().replace("-","").substring(0,12);var r=b.call("POST","/members",Map.of("loginId",b.login,"nickname",b.login,"password","Synthetic-consult-password!","termsVersion","dev-v1","privacyVersion","dev-v3"),null,true);ok(r);b.id=data(r).path("memberId").asLong();login(b);return b;}
    void login(Browser b)throws Exception{b.token();ok(b.call("POST","/sessions",Map.of("loginId",b.login,"password","Synthetic-consult-password!"),null,true));b.token();}
    long draft(Browser b,String mode)throws Exception{var input=new LinkedHashMap<String,Object>();input.put("title","합성 상담 테스트");input.put("brief",mode);input.put("items",List.of());input.put("budgetMode","NEGOTIABLE");input.put("budgetAmountWon",null);input.put("deadlineMode","NEGOTIABLE");input.put("desiredCompletionDate",null);var r=b.call("POST","/drafts",input,key(),true);ok(r);return data(r).path("draftId").asLong();}
    Map<String,Object> input(long version){return Map.of("expectedVersion",version,"allowAiUse",true,"consentVersion","consult-dev-v1");}
    HttpResponse<String> start(Browser b,long draft,long version,String key)throws Exception{return b.call("POST","/drafts/"+draft+"/consultations",input(version),key,true);}
    long accepted(HttpResponse<String> r){assertEquals(202,r.statusCode(),r.body());long id=data(r).path("aiRunId").asLong();assertEquals("/api/v1/ai-runs/"+id,r.headers().firstValue("Location").orElseThrow());return id;}
    JsonNode await(Browser b,long id,String status)throws Exception{for(int i=0;i<120;i++){var r=b.call("GET","/ai-runs/"+id,null,null,false);ok(r);var d=data(r);if(d.path("status").asText().equals(status))return d;Thread.sleep(50);}fail("Job did not reach "+status);return null;}
    void actor(Browser b){SecurityContextHolder.getContext().setAuthentication(UsernamePasswordAuthenticationToken.authenticated(new SessionActor(b.id,0,"USER"),null,List.of()));}
    void edit(Browser b,long id,long version)throws Exception{var r=b.call("GET","/drafts/"+id,null,null,false);ok(r);var d=data(r);var p=new LinkedHashMap<String,Object>();for(String k:List.of("title","brief","items","budgetMode","budgetAmountWon","deadlineMode","desiredCompletionDate"))p.put(k,json.convertValue(d.path(k),Object.class));p.put("expectedVersion",version);p.put("brief","수정된 초안");ok(b.call("PATCH","/drafts/"+id,p,key(),true));}
    int calls(long id){String req=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,id);return CALLS.getOrDefault(req,0);}

    @Test void acceptedWorkStoresExactImmutableRequestAndReturnsOnlyValidatedResult()throws Exception{
        var b=member();long d=draft(b,"VALID"),id=accepted(start(b,d,1,key()));var result=await(b,id,"SUCCEEDED");assertEquals("예약 접수",result.path("result").path("suggested_items").get(0).path("title").asText());assertTrue(result.path("error").isNull());
        var row=jdbc.queryForMap("SELECT request_id,request_hash,request_object_key FROM ai_request_snapshots WHERE ai_run_id=?",id);byte[] raw=Files.readAllBytes(SNAPSHOTS.resolve((String)row.get("request_object_key")));assertArrayEquals(raw,RECEIVED.get(row.get("request_id")));assertEquals(sha(raw),row.get("request_hash"));
        var exported=Path.of("target/consultation-contract-fixtures");Files.createDirectories(exported);Files.write(exported.resolve("request.json"),raw);Files.writeString(exported.resolve("response.json"),jdbc.queryForObject("SELECT result_json FROM ai_runs WHERE id=?",String.class,id));
        assertEquals(1,calls(id));assertEquals(2,jdbc.queryForObject("SELECT COUNT(*) FROM consultation_turns WHERE ai_run_id=?",Integer.class,id));assertEquals(1,jdbc.queryForObject("SELECT used_count FROM request_quotas WHERE member_id=? AND operation='AI_CONSULT'",Integer.class,b.id));
        assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("UPDATE ai_request_snapshots SET request_hash=? WHERE ai_run_id=?","0".repeat(64),id));
        assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("DELETE FROM consultation_turns WHERE ai_run_id=?",id));
        var other=member();error(other.call("GET","/ai-runs/"+id,null,null,false),404,"RESOURCE_NOT_FOUND");error(other.call("GET","/drafts/"+d+"/consultations",null,null,false),404,"RESOURCE_NOT_FOUND");
        var publicResult=b.call("GET","/ai-runs/"+id,null,null,false);assertFalse(publicResult.body().contains("request_object_key"));assertFalse(publicResult.body().contains("synthetic-internal-token"));
        actor(b);assertNotNull(transaction.execute(s->transactions.requireApplicable(id,1)));
    }
    @Test void replayAndInProgressConflictNeverDuplicateTheModelCall()throws Exception{
        var b=member();long d=draft(b,"BLOCK");String key=key();long id=accepted(start(b,d,1,key));assertTrue(entered.await(5,TimeUnit.SECONDS));
        assertEquals(id,accepted(start(b,d,1,key)));error(start(b,d,2,key),409,"IDEMPOTENCY_CONFLICT");error(start(b,d,1,key()),409,"AI_ALREADY_RUNNING");
        release.countDown();await(b,id,"SUCCEEDED");assertEquals(1,calls(id));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM ai_request_snapshots WHERE ai_run_id=?",Integer.class,id));
    }
    @Test void consentVersionCsrfAndOwnerChecksHappenBeforeAnyQueueWrite()throws Exception{
        var b=member();long d=draft(b,"VALID");var other=member();ok(b.call("GET","/ai-consultation-policy",null,null,false));
        error(b.call("POST","/drafts/"+d+"/consultations",input(1),key(),false),403,"CSRF_INVALID");
        error(b.call("POST","/drafts/"+d+"/consultations",Map.of("expectedVersion",1,"allowAiUse",false,"consentVersion","consult-dev-v1"),key(),true),400,"VALIDATION_FAILED");
        error(b.call("POST","/drafts/"+d+"/consultations",Map.of("expectedVersion",1,"allowAiUse",true,"consentVersion","old"),key(),true),409,"POLICY_CHANGED");
        error(start(other,d,1,key()),404,"RESOURCE_NOT_FOUND");error(start(b,d,999,key()),409,"STALE_REVISION");
        assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM ai_runs WHERE requested_by=?",Integer.class,b.id));
    }
    @Test void editWhileQueuedPreventsProviderCall()throws Exception{
        ReflectionTestUtils.setField(worker,"ready",false);var b=member();long d=draft(b,"VALID"),id=accepted(start(b,d,1,key()));edit(b,d,1);assertEquals("STALE",jdbc.queryForObject("SELECT status FROM ai_runs WHERE id=?",String.class,id));
        ReflectionTestUtils.setField(worker,"ready",true);var r=await(b,id,"STALE");assertTrue(r.path("result").isNull());assertEquals(0,calls(id));
    }
    @Test void editDuringHttpDoesNotBlockDraftSaveOrPublishOldResult()throws Exception{
        var b=member();long d=draft(b,"BLOCK"),id=accepted(start(b,d,1,key()));assertTrue(entered.await(5,TimeUnit.SECONDS));edit(b,d,1);release.countDown();var r=await(b,id,"STALE");assertTrue(r.path("result").isNull());
        actor(b);assertEquals(409,assertThrows(ApiException.class,()->transaction.execute(s->transactions.requireApplicable(id,2))).status);
        assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM consultation_turns WHERE ai_run_id=? AND turn_kind='AI_SUGGESTION'",Integer.class,id));
    }
    @Test void successfulResultBecomesStaleImmediatelyWhenDraftChanges()throws Exception{
        var b=member();long d=draft(b,"VALID"),id=accepted(start(b,d,1,key()));await(b,id,"SUCCEEDED");edit(b,d,1);assertEquals("STALE",jdbc.queryForObject("SELECT status FROM ai_runs WHERE id=?",String.class,id));assertTrue(await(b,id,"STALE").path("result").isNull());
        var list=b.call("GET","/drafts/"+d+"/consultations",null,null,false);ok(list);assertEquals("STALE",data(list).path("items").get(0).path("status").asText());
    }
    @Test void consentWithdrawalAndAuthenticationChangesHidePriorResults()throws Exception{
        var b=member();long d=draft(b,"VALID"),id=accepted(start(b,d,1,key()));await(b,id,"SUCCEEDED");String k=key();ok(b.call("DELETE","/ai-runs/"+id+"/consent",null,k,true));ok(b.call("DELETE","/ai-runs/"+id+"/consent",null,k,true));assertTrue(await(b,id,"STALE").path("result").isNull());
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM consent_events WHERE member_id=? AND purpose=? AND granted=0",Integer.class,b.id,"AI_CONSULT:"+id));
        long next=accepted(start(b,d,1,key()));await(b,next,"SUCCEEDED");jdbc.update("UPDATE members SET auth_version=auth_version+1 WHERE id=?",b.id);error(b.call("GET","/ai-runs/"+next,null,null,false),401,"AUTHENTICATION_REQUIRED");
        var again=new Browser();again.login=b.login;again.id=b.id;login(again);assertTrue(await(again,next,"STALE").path("result").isNull());
    }
    @Test void providerFailureTimeoutAndInvalidOutputAreTerminalAndSanitized()throws Exception{
        for(var mode:List.of("ERROR","TIMEOUT","GATEWAY_TIMEOUT","INVALID_OUTPUT","BAD_CONTEXT","BAD_SOURCE","LARGE")){
            var b=member();long d=draft(b,mode),id=accepted(start(b,d,1,key()));var result=await(b,id,"FAILED");assertTrue(result.path("result").isNull());assertEquals(1,calls(id));
            String code=result.path("error").path("code").asText();assertEquals(mode.equals("ERROR")?"MODEL_NOT_CONFIGURED":(mode.equals("TIMEOUT")||mode.equals("GATEWAY_TIMEOUT"))?"MODEL_TIMEOUT":"AI_OUTPUT_INVALID",code);
            assertFalse(result.toString().contains("private-provider-detail"));assertFalse(result.toString().contains("synthetic-internal-token"));
        }
    }
    @Test void quotaAndCorruptSnapshotsFailWithoutExtraProviderCalls()throws Exception{
        var b=member();long d=draft(b,"VALID");long first=accepted(start(b,d,1,key()));await(b,first,"SUCCEEDED");long second=accepted(start(b,d,1,key()));await(b,second,"SUCCEEDED");error(start(b,d,1,key()),429,"RATE_LIMITED");
        ReflectionTestUtils.setField(worker,"ready",false);var other=member();long od=draft(other,"VALID"),id=accepted(start(other,od,1,key()));String file=jdbc.queryForObject("SELECT request_object_key FROM ai_request_snapshots WHERE ai_run_id=?",String.class,id);Files.writeString(SNAPSHOTS.resolve(file),"{}");
        ReflectionTestUtils.setField(worker,"ready",true);assertEquals("AI_REQUEST_UNAVAILABLE",await(other,id,"FAILED").path("error").path("code").asText());assertEquals(0,calls(id));
    }
    @Test void restartRecoveryDoesNotReplayAmbiguousCallsAndRollbackRemovesNewFile()throws Exception{
        ReflectionTestUtils.setField(worker,"ready",false);var b=member();long d=draft(b,"VALID"),id=accepted(start(b,d,1,key()));jdbc.update("UPDATE ai_runs SET status='RUNNING' WHERE id=?",id);transactions.recoverInterrupted();assertEquals("AI_EXECUTION_INTERRUPTED",await(b,id,"FAILED").path("error").path("code").asText());assertEquals(0,calls(id));
        String request=UUID.randomUUID().toString();assertThrows(IllegalStateException.class,()->transaction.execute(s->{store.write(request,"{}".getBytes());throw new IllegalStateException("rollback");}));assertFalse(Files.exists(SNAPSHOTS.resolve("consult/"+request+".json")));
    }
    String answersPath(long d){return "/drafts/"+d+"/consultation-answers";}
    String applyPath(long d){return "/drafts/"+d+"/consultation-results/apply";}
    Map<String,Object> answers(long run,long version,Object values){return Map.of("aiRunId",Long.toString(run),"expectedDraftVersion",version,"answers",values);}
    Map<String,Object> answer(String q,String text){return Map.of("questionId",q,"answerText",text);}
    Map<String,Object> apply(long run,long version,Object values){return Map.of("aiRunId",Long.toString(run),"expectedDraftVersion",version,"selectedItems",values);}
    Map<String,Object> selection(String id){return Map.of("itemId",id,"audience","CUSTOMER");}
    long succeeded(Browser b,long d,long version)throws Exception{long id=accepted(start(b,d,version,key()));await(b,id,"SUCCEEDED");return id;}
    JsonNode current(Browser b,long d)throws Exception{return data(b.call("GET","/drafts/"+d,null,null,false));}
    long addExisting(Browser b,long d,long version,String title)throws Exception{
        var r=b.call("POST","/drafts/"+d+"/items",Map.of("expectedVersion",version,"item",Map.of("kind","CONDITION","audience","OWNER","title",title,"text","original","state","KNOWN")),key(),true);ok(r);return data(r).path("rowVersion").asLong();
    }
    @Test void answerBatchIncrementsVersionAndReconsultIncludesExactAnswersAndSources()throws Exception{
        var b=member();long d=draft(b,"CHOICES"),id=succeeded(b,d,1);
        var body=answers(id,1,List.of(answer("q-1","30분 간격 😀"),answer("q-2","예약금 없음")));
        var saved=b.call("POST",answersPath(d),body,key(),true);ok(saved);assertEquals(2,data(saved).path("rowVersion").asLong());assertEquals(2,data(saved).path("consultationAnswers").size());assertEquals("STALE",await(b,id,"STALE").path("status").asText());
        long next=succeeded(b,d,2);String req=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,next);var raw=RECEIVED.get(req);var q=json.readTree(raw);assertEquals(2,q.path("payload").path("answers").size());assertEquals("30분 간격 😀",q.path("payload").path("answers").get(0).path("answer_text").asText());
        assertTrue(q.path("sources").valueStream().anyMatch(s->s.path("text").asText().contains("예약금 없음")));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM consultation_turns WHERE ai_run_id=? AND turn_kind='OWNER_ANSWER'",Integer.class,id));
        var f=Path.of("target/consultation-contract-fixtures");Files.createDirectories(f);Files.write(f.resolve("answered_request.json"),raw);Files.writeString(f.resolve("answered_response.json"),jdbc.queryForObject("SELECT result_json FROM ai_runs WHERE id=?",String.class,next));
    }
    @Test void invalidAnswersAndForeignDraftCannotWriteHistory()throws Exception{
        var b=member();long d=draft(b,"CHOICES"),id=succeeded(b,d,1);var other=member();long otherDraft=draft(b,"CHOICES");
        error(b.call("POST",answersPath(d),answers(id,1,List.of(answer("invented","text"))),key(),true),400,"VALIDATION_FAILED");
        error(b.call("POST",answersPath(d),answers(id,1,List.of(answer("q-1","x"),answer("q-1","y"))),key(),true),400,"VALIDATION_FAILED");
        error(b.call("POST",answersPath(d),answers(id,1,List.of(answer("q-1","x".repeat(2001)))),key(),true),400,"VALIDATION_FAILED");
        error(b.call("POST",answersPath(d),answers(id,1,List.of(answer("q-1","x"))),key(),false),403,"CSRF_INVALID");
        error(other.call("POST",answersPath(d),answers(id,1,List.of(answer("q-1","x"))),key(),true),404,"RESOURCE_NOT_FOUND");
        error(b.call("POST",answersPath(otherDraft),answers(id,1,List.of(answer("q-1","x"))),key(),true),404,"RESOURCE_NOT_FOUND");assertEquals(1,current(b,d).path("rowVersion").asLong());
    }
    @Test void repeatedRepliesStayBoundToTheirOriginAndQuestion() throws Exception {
        var b = member();
        long d = draft(b, "CHOICES"), first = succeeded(b, d, 1);
        ok(b.call("POST", answersPath(d), answers(first, 1, List.of(answer("q-1", "네"), answer("q-2", "네"))), key(), true));
        long next = succeeded(b, d, 2);
        String request = jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?", String.class, next);
        var sources = json.readTree(RECEIVED.get(request)).path("sources");
        for (var question : Map.of("q-1", "예약 간격?", "q-2", "예약금?").entrySet()) {
            String id = "answer-" + sha((first + ":" + question.getKey()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            var evidence = sources.valueStream().filter(s -> s.path("source_id").asText().equals(id)).toList();
            assertEquals(1, evidence.size());
            assertEquals("[사장님 상담 답변 / 원 상담 " + first + " / 질문 " + question.getKey() + "]\n"
                + question.getValue() + "\n답변: 네", evidence.getFirst().path("text").asText());
        }
        ok(b.call("POST", answersPath(d), answers(next, 2, List.of(answer("q-1", "30분"))), key(), true));
        var active = current(b, d).path("consultationAnswers");
        assertEquals(2, active.size());
        for (var answer : active) {
            boolean changed = answer.path("questionId").asText().equals("q-1");
            assertEquals(changed ? next : first, answer.path("aiRunId").asLong());
            assertEquals(changed ? "30분" : "네", answer.path("answerText").asText());
        }
        assertEquals(2, jdbc.queryForObject(
            "SELECT COUNT(*) FROM consultation_turns WHERE draft_id=? AND turn_kind='OWNER_ANSWER'", Integer.class, d));
    }
    @Test void legacyRepliesCannotBeAppliedByIdAndValidSiblingsRemainUsable() throws Exception {
        var b = member();
        long d = draft(b, "LEGACY_REPLIES"), run = succeeded(b, d, 1);
        var before = current(b, d);
        for (String id : List.of("old-1", "old-2", "old-3", "old-4", "old-5", "old-6", "old-7", "old-8", "internal", "no-source")) {
            var mixed = List.of(selection("ai-proposed-item"), selection(id));
            var rejected = b.call("POST", applyPath(d), apply(run, 1, mixed), key(), true);
            error(rejected, 400, "VALIDATION_FAILED");
            assertTrue(json.readTree(rejected.body()).path("error").path("message").asText().contains("다시 상담"));
        }
        assertEquals(before, current(b, d));
        assertEquals(0, jdbc.queryForObject(
            "SELECT COUNT(*) FROM consultation_turns WHERE ai_run_id=? AND turn_kind='OWNER_APPLY'", Integer.class, run));
        var valid = List.of(selection("ai-proposed-item"), selection("refund"), selection("like"));
        ok(b.call("POST", applyPath(d), apply(run, 1, valid), key(), true));
        var saved = current(b, d);
        assertEquals(2, saved.path("rowVersion").asLong());
        assertEquals(3, saved.path("items").size());
        assertEquals("3개월 이내에 환불할 수 있습니다.", saved.path("items").get(1).path("text").asText());
        assertEquals("좋아요", saved.path("items").get(2).path("title").asText());
    }
    @Test void answerReplayIsSafeAndAnotherActionCannotReuseOldResult()throws Exception{
        var b=member();long d=draft(b,"CHOICES"),id=succeeded(b,d,1);String k=key();var body=answers(id,1,List.of(answer("q-1","30분")));
        var r=b.call("POST",answersPath(d),body,k,true);ok(r);var replay=b.call("POST",answersPath(d),body,k,true);ok(replay);assertEquals(data(r),data(replay));
        error(b.call("POST",answersPath(d),answers(id,1,List.of(answer("q-1","60분"))),k,true),409,"IDEMPOTENCY_CONFLICT");
        error(b.call("POST",answersPath(d),body,key(),true),409,"STALE_REVISION");error(b.call("POST",applyPath(d),apply(id,2,List.of(selection("ai-proposed-item"))),key(),true),409,"STALE_REVISION");assertEquals(2,current(b,d).path("rowVersion").asLong());
    }
    @Test void appliesOnlySelectedStoredProposalAndPreservesUnselectedData()throws Exception{
        var b=member();long d=draft(b,"CHOICES");addExisting(b,d,1,"기존 조건");var before=current(b,d);long id=succeeded(b,d,2);String k=key();var body=apply(id,2,List.of(selection("ai-proposed-item")));
        var r=b.call("POST",applyPath(d),body,k,true);ok(r);var after=data(r).path("draft");assertEquals(3,after.path("rowVersion").asLong());assertEquals(2,after.path("items").size());assertEquals(before.path("items").get(0),after.path("items").get(0));assertEquals(before.path("budgetMode"),after.path("budgetMode"));assertEquals(before.path("desiredCompletionDate"),after.path("desiredCompletionDate"));
        assertEquals("예약 접수",after.path("items").get(1).path("title").asText());assertEquals("UNDECIDED",after.path("items").get(1).path("state").asText());assertNotEquals("ai-proposed-item",after.path("items").get(1).path("itemId").asText());assertEquals(after.path("items").get(1).path("itemId"),data(r).path("appliedItems").get(0).path("draftItemId"));
        var replay=b.call("POST",applyPath(d),body,k,true);ok(replay);assertEquals(data(r),data(replay));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM consultation_turns WHERE ai_run_id=? AND turn_kind='OWNER_APPLY'",Integer.class,id));error(b.call("POST",applyPath(d),body,key(),true),409,"STALE_REVISION");
    }
    @Test void existingItemKeepsIdentityWhileOnlySelectedTextIsUpdated()throws Exception{
        var b=member();long d=draft(b,"CHOICES");addExisting(b,d,1,"기존 조건");var old=current(b,d).path("items").get(0);long id=succeeded(b,d,2);
        var r=b.call("POST",applyPath(d),apply(id,2,List.of(selection(old.path("itemId").asText()))),key(),true);ok(r);var item=data(r).path("draft").path("items").get(0);assertEquals(old.path("itemId"),item.path("itemId"));assertEquals(old.path("itemKey"),item.path("itemKey"));assertEquals("AI 제안 수정 내용",item.path("text").asText());assertEquals(1,data(r).path("draft").path("items").size());
    }
    @Test void emptyDuplicateInventedAndForgedSelectionsAreRejected()throws Exception{
        var b=member();long d=draft(b,"CHOICES"),id=succeeded(b,d,1);var cases=List.of(List.of(),List.of(selection("invented")),List.of(selection("ai-proposed-item"),selection("ai-proposed-item")),List.of(Map.of("itemId","ai-proposed-item","audience","CUSTOMER","text","forged")));
        for(var values:cases)error(b.call("POST",applyPath(d),apply(id,1,values),key(),true),400,"VALIDATION_FAILED");
        var other=member();error(other.call("POST",applyPath(d),apply(id,1,List.of(selection("ai-proposed-item"))),key(),true),404,"RESOURCE_NOT_FOUND");
        long another=draft(b,"CHOICES");error(b.call("POST",applyPath(another),apply(id,1,List.of(selection("ai-proposed-item"))),key(),true),404,"RESOURCE_NOT_FOUND");assertEquals(1,current(b,d).path("rowVersion").asLong());
    }
    @Test void manualDraftChangeBlocksBothAnswerAndApplyAndClearsCurrentAnswers()throws Exception{
        var b=member();long d=draft(b,"CHOICES"),id=succeeded(b,d,1);ok(b.call("POST",answersPath(d),answers(id,1,List.of(answer("q-1","30분"))),key(),true));long next=succeeded(b,d,2);edit(b,d,2);
        assertTrue(current(b,d).path("consultationAnswers").isEmpty());error(b.call("POST",answersPath(d),answers(next,3,List.of(answer("q-1","60분"))),key(),true),409,"STALE_REVISION");error(b.call("POST",applyPath(d),apply(next,3,List.of(selection("ai-proposed-item"))),key(),true),409,"STALE_REVISION");
    }
    @Test void pendingAndWithdrawnConsentCannotBeApplied()throws Exception{
        var b=member();long d=draft(b,"BLOCK"),id=accepted(start(b,d,1,key()));assertTrue(entered.await(5,TimeUnit.SECONDS));error(b.call("POST",applyPath(d),apply(id,1,List.of(selection("ai-proposed-item"))),key(),true),409,"AI_NOT_READY");release.countDown();await(b,id,"SUCCEEDED");ok(b.call("DELETE","/ai-runs/"+id+"/consent",null,key(),true));error(b.call("POST",applyPath(d),apply(id,1,List.of(selection("ai-proposed-item"))),key(),true),409,"STALE_REVISION");
    }
    @Test void concurrentApplicationsChangeDraftOnce()throws Exception{
        var b=member();long d=draft(b,"CHOICES"),id=succeeded(b,d,1);var body=apply(id,1,List.of(selection("ai-proposed-item")));var pool=Executors.newFixedThreadPool(2);
        try{var a=pool.submit(()->b.call("POST",applyPath(d),body,key(),true));var c=pool.submit(()->b.call("POST",applyPath(d),body,key(),true));var statuses=List.of(a.get().statusCode(),c.get().statusCode());assertTrue(statuses.contains(200)&&statuses.contains(409));assertEquals(2,current(b,d).path("rowVersion").asLong());assertEquals(1,current(b,d).path("items").size());}finally{pool.shutdownNow();}
    }
    @Test void itemLimitFailureRollsBackWholeApplicationAndAudit()throws Exception{
        var b=member();long d=draft(b,"CHOICES");var old=current(b,d);var input=new LinkedHashMap<>(json.convertValue(old,Map.class));input.remove("draftId");input.remove("rowVersion");input.remove("scopeHash");input.remove("archived");input.remove("editable");input.remove("consultationAnswers");input.put("expectedVersion",1);
        var items=new ArrayList<>();for(int n=0;n<50;n++)items.add(Map.of("kind","FEATURE","audience","COMMON","title","기존"+n,"text","원래 내용","state","KNOWN"));input.put("items",items);ok(b.call("PATCH","/drafts/"+d,input,key(),true));long id=succeeded(b,d,2);var before=current(b,d);String first=before.path("items").get(0).path("itemId").asText();
        error(b.call("POST",applyPath(d),apply(id,2,List.of(selection(first),selection("ai-proposed-item"))),key(),true),400,"VALIDATION_FAILED");assertEquals(before,current(b,d));assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM consultation_turns WHERE ai_run_id=? AND turn_kind='OWNER_APPLY'",Integer.class,id));assertEquals("SUCCEEDED",await(b,id,"SUCCEEDED").path("status").asText());
    }

    @Test void selectedConsultationItemsPublishWithoutLeakingAnswersOrChangingConditions()throws Exception{
        var b=member();long d=draft(b,"CHOICES"),first=succeeded(b,d,1);ok(b.call("POST",answersPath(d),answers(first,1,List.of(answer("q-1","private-owner-answer"))),key(),true));long run=succeeded(b,d,2);
        var applied=b.call("POST",applyPath(d),apply(run,2,List.of(selection("ai-proposed-item"))),key(),true);ok(applied);var selected=data(applied).path("draft").path("items").get(0);
        var posted=b.call("POST","/postings",Map.of("draftId",Long.toString(d),"expectedDraftVersion",3,"recruitDeadline",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(1).toString(),"confirmPublicContent",true),key(),true);assertEquals(201,posted.statusCode(),posted.body());var p=data(posted);assertEquals(1,p.path("items").size());var item=p.path("items").get(0);for(String field:List.of("itemKey","kind","audience","title","text","state"))assertEquals(selected.path(field),item.path(field));assertFalse(posted.body().contains("private-owner-answer"));assertFalse(posted.body().contains("consultationAnswers"));assertEquals(3,p.path("matchingRoutes").size());
        assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM ai_runs WHERE posting_revision_id=?",Integer.class,p.path("postingRevisionId").asText()));
        verifyProposalAndContract(b,p);
    }

    @Test void directProjectsPreserveTwoOrThreeFeaturesAudienceExclusionsAndBudgetThroughContract() throws Exception {
        var features=List.of(
            Map.of("kind","FEATURE","audience","CUSTOMER","title","도서 검색","text","독자가 제목을 입력하면 일치하는 도서가 표시됩니다.","state","KNOWN"),
            Map.of("kind","FEATURE","audience","OWNER","title","대출 처리","text","사서가 대출을 승인하면 해당 도서가 대출 중으로 바뀝니다.","state","KNOWN"),
            Map.of("kind","FEATURE","audience","CUSTOMER","title","반납 알림","text","반납 예정일에 독자에게 알림을 발송합니다.","state","EXCLUDED"));
        for (int count:List.of(2,3)) {
            var owner=member();
            var input=Map.of("title","작은 도서관 대출 관리","brief","독자의 도서 검색과 사서의 대출 승인을 구분합니다.",
                    "items",features.subList(0,count),"budgetMode","AMOUNT","budgetAmountWon",2840000,
                    "deadlineMode","DATE","desiredCompletionDate","2028-02-29");
            var saved=owner.call("POST","/drafts",input,key(),true);
            ok(saved);
            var created=data(saved);
            var response=owner.call("POST","/postings",Map.of("draftId",created.path("draftId").asText(),
                    "expectedDraftVersion",created.path("rowVersion").asLong(),"confirmPublicContent",true,
                    "recruitDeadline",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(7).toString()),key(),true);
            assertEquals(201,response.statusCode(),response.body());
            var posting=data(response);
            assertEquals(count,posting.path("items").size());
            assertEquals("2028-02-29",posting.path("desiredCompletionDate").asText());
            assertEquals(2840000,posting.path("budgetAmountWon").asLong());
            for (int n=0;n<count;n++) {
                var item=posting.path("items").get(n);
                for(var field:features.get(n).keySet()) assertEquals(features.get(n).get(field),item.path(field).asText());
            }
            verifyProposalAndContract(owner,posting);
        }
    }

    private void verifyProposalAndContract(Browser owner,JsonNode posting) throws Exception {
        var developer=member();
        var profile=Map.of("headline","업무 시스템 개발","bio","운영자 화면과 고객 화면을 구현합니다.","field","WEB",
                "skills",List.of(),"matchingOptIn",false,"isPublic",false,"availableForNewWork",false,
                "expectedRowVersion",0,"consentVersion","profile-dev-v1");
        ok(developer.call("PUT","/members/me/profile",profile,key(),true));
        String path="/postings/"+posting.path("postingId").asText();
        var publicRead=developer.call("GET",path,null,null,false);
        ok(publicRead);assertEquals(posting,data(publicRead));
        var answers=new ArrayList<Map<String,String>>();
        for(var row:posting.path("items")) {
            String state=switch(row.path("state").asText()) {
                case "KNOWN" -> "INCLUDED";
                case "EXCLUDED" -> "EXCLUDED";
                default -> "DISCUSS";
            };
            answers.add(Map.of("itemId",row.path("itemId").asText(),"state",state,"text",row.path("title").asText()+" 항목의 처리 범위를 명시합니다."));
        }
        String revision=posting.path("postingRevisionId").asText();
        var application=developer.call("POST",path+"/applications",Map.of("postingRevisionId",revision,
                "quoteAmountWon",2390000,"durationDays",18,"answers",answers,"workPlan","사용자별 화면을 나누어 개발합니다.",
                "additionalCosts","별도 비용은 없습니다."),key(),true);
        assertEquals(201,application.statusCode(),application.body());
        var submitted=data(application);
        String applicationPath="/applications/"+submitted.path("applicationId").asText();
        assertEquals(submitted,data(owner.call("GET",applicationPath,null,null,false)));
        assertEquals(answers.size(),submitted.path("answers").size());
        var proof=new LinkedHashMap<String,Object>();
        proof.put("postingRevisionId",revision);
        proof.put("applicationRevisionId",submitted.path("applicationRevisionId").asText());
        proof.put("expectedApplicationVersion",submitted.path("rowVersion").asLong());
        var request=new LinkedHashMap<>(proof);
        request.put("expectedPostingVersion",posting.path("rowVersion").asLong());
        request.put("applicationId",submitted.path("applicationId").asText());
        request.put("expiresAt",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusHours(6).toString());
        var offer=owner.call("POST",path+"/selection-offers",request,key(),true);
        assertEquals(201,offer.statusCode(),offer.body());
        var accepted=developer.call("POST","/selection-offers/"+data(offer).path("offerId").asText()+"/accept",proof,key(),true);
        ok(accepted);
        var latest=owner.call("GET",applicationPath,null,null,false);
        ok(latest);
        proof.put("expectedApplicationVersion",data(latest).path("rowVersion").asLong());
        proof.put("expectedEpoch",1);
        String revisions="/workspaces/"+data(accepted).path("workspaceId").asText()+"/revisions";
        var created=owner.call("POST",revisions,proof,key(),true);
        assertEquals(201,created.statusCode(),created.body());
        var contract=data(created);
        assertEquals("DRAFT",contract.path("status").asText());
        assertEquals(2390000,contract.path("totalAmountWon").asLong());
        assertEquals(18,contract.path("durationDays").asInt());
        assertEquals(answers.size(),contract.path("items").size());
        assertFalse(created.body().contains("private-owner-answer"));
        for(var actor:List.of(owner,developer)) {
            var loaded=actor.call("GET",revisions+"/"+contract.path("revisionId").asText(),null,null,false);
            ok(loaded);assertEquals(contract,data(loaded));
        }
        for(int index=0;index<answers.size();index++) {
            var item=posting.path("items").get(index);
            var term=contract.path("items").get(index);
            assertEquals(item.path("itemId"),term.path("postingItemId"));
            assertEquals(item.path("title"),term.path("title"));
            assertEquals(answers.get(index).get("state"),term.path("originalAnswerState").asText());
            String state=item.path("state").asText();
            assertEquals(state.equals("KNOWN")?"INCLUDED":state.equals("EXCLUDED")?"EXCLUDED":"DEFERRED",term.path("scopeType").asText());
            if(!item.path("text").asText().isBlank())assertEquals(item.path("text"),term.path("text"));
            var details=jdbc.queryForObject("SELECT details_json FROM revision_requirements WHERE revision_id=? AND requirement_id=?",
                    String.class,contract.path("revisionId").asLong(),term.path("requirementId").asLong());
            assertEquals(item.path("audience"),json.readTree(details).path("audience"));
        }
    }
    @AfterAll static void stop(){AI.stop(0);}
}
