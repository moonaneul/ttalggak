package com.ssafy.scope.agreement;
import com.sun.net.httpserver.HttpServer;import java.net.*;import java.net.http.*;import java.nio.file.*;import java.util.*;import java.util.concurrent.*;
import org.junit.jupiter.api.*;import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;import org.springframework.beans.factory.annotation.*;import org.springframework.boot.test.context.SpringBootTest;import org.springframework.jdbc.core.JdbcTemplate;import org.springframework.test.context.DynamicPropertyRegistry;import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_CHANGE_INTEGRATION",matches="true")
class ChangeHttpIntegrationTest {
 static final JsonMapper JSON=JsonMapper.builder().build();static final Map<String,byte[]> REQUESTS=new ConcurrentHashMap<>(),RESPONSES=new ConcurrentHashMap<>();static final Map<Long,String> MODES=new ConcurrentHashMap<>();static final Path SNAPSHOTS;static final HttpServer AI;static volatile CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);
 static{try{SNAPSHOTS=Files.createTempDirectory("change-synthetic-snapshots-");AI=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);AI.setExecutor(Executors.newCachedThreadPool());AI.createContext("/internal/v3/analyses",e->{try{byte[] raw=e.getRequestBody().readAllBytes();assertEquals(HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(raw)),e.getRequestHeaders().getFirst("X-Request-SHA256"));assertEquals("synthetic-change-token",e.getRequestHeaders().getFirst("X-Internal-Token"));var q=JSON.readTree(raw);assertEquals("CHANGE",q.path("task").asText());String id=q.path("request_id").asText();REQUESTS.put(id,raw);String mode=MODES.getOrDefault(q.path("context").path("work_request_id").asLong(),"VALID");if(mode.equals("BLOCK")){entered.countDown();release.await(8,TimeUnit.SECONDS);}if(mode.equals("TIMEOUT"))Thread.sleep(3400);var result=new LinkedHashMap<String,Object>();result.put("classification_candidate","CONTRACT_CHANGE_CANDIDATE");result.put("related_requirement_ids",List.of(q.path("payload").path("agreement").path("items").get(0).path("item_id").asText()));result.put("explanation","합성 검증: 기존 계약에 없는 자동 알림 범위입니다.");result.put("questions",List.of("알림 시각과 대상을 확인해 주세요."));result.put("price_delta",null);result.put("source_ids",List.of(q.path("sources").get(0).path("source_id").asText()));if(mode.equals("BAD_PRICE"))result.put("price_delta",200000);if(mode.equals("UNKNOWN_REQUIREMENT"))result.put("related_requirement_ids",List.of("999999999"));if(mode.equals("UNKNOWN_SOURCE"))result.put("source_ids",List.of("invented"));var response=new LinkedHashMap<String,Object>();response.put("schema_version",q.path("schema_version").asText());response.put("request_id",id);response.put("task","CHANGE");response.put("context_echo",JSON.convertValue(q.path("context"),Map.class));response.put("status","OK");response.put("result",result);response.put("error",null);response.put("used_source_ids",q.path("sources").valueStream().map(x->x.path("source_id").asText()).toList());response.put("warnings",List.of("SYNTHETIC_INTEGRATION_TEST"));if(mode.equals("BAD_CONTEXT")){var c=new LinkedHashMap<>(JSON.convertValue(q.path("context"),Map.class));c.put("agreement_revision_id","999999999");response.put("context_echo",c);}int code=200;if(mode.equals("FAIL")){code=503;response.put("status","ERROR");response.put("result",null);response.put("error",Map.of("code","MODEL_NOT_CONFIGURED","message","private-provider-detail","retryable",false));}byte[] bytes=JSON.writeValueAsBytes(response);RESPONSES.put(id,bytes);e.getResponseHeaders().set("Content-Type","application/json");e.sendResponseHeaders(code,bytes.length);e.getResponseBody().write(bytes);}catch(Exception|AssertionError ignored){}finally{e.close();}});AI.start();}catch(Exception ex){throw new ExceptionInInitializerError(ex);}}
 @DynamicPropertySource static void props(DynamicPropertyRegistry r){r.add("app.ai.review-guide-worker.enabled",()->false);r.add("app.ai.base-url",()->System.getenv().getOrDefault("CHANGE_TEST_AI_URL","http://127.0.0.1:"+AI.getAddress().getPort()));r.add("app.ai.service-token",()->System.getenv().getOrDefault("CHANGE_TEST_AI_TOKEN","synthetic-change-token"));r.add("app.ai.worker.enabled",()->true);r.add("app.ai.consult-worker.enabled",()->false);r.add("app.ai.recommend-worker.enabled",()->false);r.add("app.ai.compare-worker.enabled",()->false);r.add("app.ai.change-worker.enabled",()->true);r.add("app.ai.snapshot-directory",()->SNAPSHOTS.toString());r.add("app.ai.timeout-seconds",()->System.getenv("CHANGE_TEST_AI_URL")==null?3:30);r.add("app.ai.dispatch-delay-ms",()->30);r.add("app.ai.worker-initial-delay-ms",()->50);}
 @Value("${local.server.port}")int port;@Autowired JdbcTemplate jdbc;@Autowired JsonMapper json;@Autowired ConfirmedAgreementAiScope aiScope;final List<Long> created=new ArrayList<>();
 @BeforeEach void setup(){entered=new CountDownLatch(1);release=new CountDownLatch(1);assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));}
 @AfterEach void cleanup(){release.countDown();for(long id:created)jdbc.update("UPDATE members SET status='WITHDRAWN',auth_version=auth_version+1 WHERE id=?",id);}
    class Browser {final HttpClient http=HttpClient.newBuilder().cookieHandler(new CookieManager(null,CookiePolicy.ACCEPT_ALL)).build();String token,loginId;long id;
        HttpResponse<String> call(String method,String path,Object body,String key,boolean csrf)throws Exception{var b=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1"+path)).timeout(java.time.Duration.ofSeconds(20)).header("Content-Type","application/json");if(key!=null)b.header("Idempotency-Key",key);if(csrf&&token!=null)b.header("X-CSRF-TOKEN",token);return http.send(b.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body))).build(),HttpResponse.BodyHandlers.ofString());}
        void token()throws Exception{token=data(call("GET","/csrf",null,null,false)).path("token").asText();}}
    Browser member()throws Exception{var b=new Browser();String login="m_"+UUID.randomUUID().toString().replace("-","").substring(0,12);b.loginId=login;b.token();var r=b.call("POST","/members",Map.of("loginId",login,"nickname",login,"password","Synthetic-matching-password!","termsVersion","dev-v1","privacyVersion","dev-v3"),null,true);ok(r);b.id=data(r).path("memberId").asLong();created.add(b.id);ok(b.call("POST","/sessions",Map.of("loginId",login,"password","Synthetic-matching-password!"),null,true));b.token();return b;}
    JsonNode data(HttpResponse<String> r){return json.readTree(r.body()).path("data");}void ok(HttpResponse<String> r){assertEquals(200,r.statusCode(),r.body());}void error(HttpResponse<String> r,int status,String code){assertEquals(status,r.statusCode(),r.body());assertEquals(code,json.readTree(r.body()).path("error").path("code").asText());}String key(){return UUID.randomUUID().toString();}
    Map<String,Object> profile(long version,boolean publicFlag){return new LinkedHashMap<>(Map.of("headline","메뉴·예약 웹 개발","bio","합성 검증용 프로필","field","WEB","skills",List.of(),"matchingOptIn",publicFlag,"isPublic",publicFlag,"availableForNewWork",publicFlag,"expectedRowVersion",version,"consentVersion","profile-dev-v1"));}
    void profile(Browser b,boolean publicFlag)throws Exception{ok(b.call("PUT","/members/me/profile",profile(0,publicFlag),key(),true));}
    JsonNode posting(Browser owner,String menuClause)throws Exception{var body=new LinkedHashMap<String,Object>();body.put("title","합성 매칭 검증 "+key());body.put("brief","손님용 메뉴·예약 웹사이트 의뢰");body.put("items",List.of(Map.of("kind","FEATURE","audience","CUSTOMER","title",menuClause.startsWith("로그인한 회원만")?"강의 정보":"메뉴 소개","text",menuClause,"state","KNOWN"),Map.of("kind","CONDITION","audience","OWNER","title","예약 간격","text","","state","UNDECIDED")));body.put("budgetMode","NEGOTIABLE");body.put("budgetAmountWon",null);body.put("deadlineMode","NEGOTIABLE");body.put("desiredCompletionDate",null);var d=owner.call("POST","/drafts",body,key(),true);ok(d);var p=owner.call("POST","/postings",Map.of("draftId",data(d).path("draftId").asText(),"expectedDraftVersion",1,"recruitDeadline",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(10).toString(),"confirmPublicContent",true),key(),true);assertEquals(201,p.statusCode(),p.body());return data(p);}
    Map<String,Object> proposal(JsonNode p,JsonNode invitation){var x=new LinkedHashMap<String,Object>();x.put("postingRevisionId",p.path("postingRevisionId").asText());x.put("invitationId",invitation==null?null:invitation.path("invitationId").asText());x.put("quoteAmountWon",3000000L);x.put("durationDays",21);x.put("availableStartDate",null);x.put("answers",List.of(Map.of("itemId",p.path("items").get(0).path("itemId").asText(),"state","INCLUDED","text","메뉴·가격을 보여주는 화면을 구현합니다.")));x.put("workPlan","메뉴 화면과 사장님 관리 화면을 순서대로 개발합니다.");x.put("additionalCosts","문자·도메인·서버 비용은 별도입니다.");return x;}
    HttpResponse<String> apply(Browser dev,JsonNode p,Map<String,Object> body,String k)throws Exception{return dev.call("POST","/postings/"+p.path("postingId").asText()+"/applications",body,k,true);}
    record Case(Browser owner,Browser developer,JsonNode posting,JsonNode application) {}
    Case scenario(String menuClause)throws Exception{var owner=member();var developer=member();profile(developer,false);var p=posting(owner,menuClause);var r=apply(developer,p,proposal(p,null),key());assertEquals(201,r.statusCode(),r.body());return new Case(owner,developer,p,data(r));}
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

 record Flow(Case c,JsonNode offer,JsonNode draft) {}
 Flow flow()throws Exception{return flow("메뉴와 가격 표시");}
 Flow flow(String menuClause)throws Exception{var c=scenario(menuClause);var a=answered(c,ask(c,null),10000,2);var o=accepted(refresh(c));return new Flow(c,o,applySet(c,o,draft(c,o),List.of(selection(a))));}
 Map<String,Object> supplementBody(Flow f){var c=f.c();var d=f.draft();var b=new LinkedHashMap<String,Object>(createBody(c,d.path("stateEpoch").asLong()));b.put("expectedApplicationVersion",d.path("applicationVersion").asLong());b.put("expectedDraftVersion",d.path("rowVersion").asLong());b.put("taxType","INCLUDED");b.put("startMode","AGREED_START");b.put("startDate",null);b.put("reviewDays",3);b.put("recheckDays",2);b.put("reviewStartRule","SUBMISSION");b.put("explicitReviewDate",null);b.put("paymentClause","검수 완료 후 계약 총액을 외부 이체하고 지급 기록을 남깁니다.");b.put("paymentDueDate",null);b.put("additionalCosts","문자 발송·서버 사용료는 별도 협의합니다.");b.put("sourceCodeClause","소스코드와 설치·운영 안내를 전달합니다.");b.put("defectSupportClause","납품 기능 오류를30일간 수정합니다.");b.put("cancellationClause","중도 종료는 진행 범위와 지급액을 양측이 별도 합의합니다.");var criteria=new ArrayList<Object>();for(var i:d.path("items"))criteria.add(Map.of("requirementId",i.path("requirementId").asText(),"inspectorType","CLIENT","method","검수용 사이트에서 해당 기능을 실행합니다.","expectedResult",i.path("text").asText(),"environmentNote","PC와 휴대폰의 테스트 사이트"));b.put("criteria",criteria);return b;}
 Flow complete(Flow f)throws Exception{var r=f.c().owner().call("PATCH",draftPath(f.draft()),supplementBody(f),key(),true);ok(r);return new Flow(f.c(),f.offer(),data(r));}
 JsonNode proposal(Flow f)throws Exception{var d=f.draft();var r=f.c().owner().call("POST",space(f.offer())+"/proposals",Map.of("candidateRevisionId",d.path("revisionId").asText(),"expectedDraftVersion",d.path("rowVersion").asLong(),"expectedEpoch",d.path("stateEpoch").asLong(),"expectedPreviewHash",d.path("snapshotHash").asText()),key(),true);assertEquals(201,r.statusCode(),r.body());return data(r);}
 Map<String,Object> submitBody(JsonNode p){return new LinkedHashMap<>(Map.of("expectedCandidateRevisionId",p.path("revisionId").asText(),"expectedCandidateRowVersion",p.path("candidateRowVersion").asLong(),"expectedEpoch",p.path("stateEpoch").asLong(),"expectedPreviewHash",p.path("snapshotHash").asText(),"confirmAgreement",true,"expiresAt",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(2).toString()));}
 String pp(JsonNode p){return "/proposals/"+p.path("proposalId").asText();}
 JsonNode submit(Flow f,JsonNode p)throws Exception{var r=f.c().owner().call("POST",pp(p)+"/submit",submitBody(p),key(),true);ok(r);return data(r);}
 Map<String,Object> decision(JsonNode p){return new LinkedHashMap<>(Map.of("snapshotHash",p.path("snapshotHash").asText(),"expectedEpoch",p.path("stateEpoch").asLong(),"confirmAgreement",true));}
 JsonNode currentDraft(Flow f)throws Exception{var r=f.c().owner().call("GET",draftPath(f.draft()),null,null,false);ok(r);return data(r);}

 record Active(Flow flow,JsonNode agreement,long epoch) {}
 Active active()throws Exception{return active("메뉴와 가격 표시");}
 Active active(String menuClause)throws Exception{var f=complete(flow(menuClause));var p=submit(f,proposal(f));ok(f.c().developer().call("POST",pp(p)+"/accept",decision(p),key(),true));return current(new Active(f,data(f.c().owner().call("GET",space(f.offer())+"/agreement",null,null,false)),0));}
 Active current(Active a)throws Exception{return new Active(a.flow(),data(a.flow().c().owner().call("GET",space(a.flow().offer())+"/agreement",null,null,false)),data(a.flow().c().owner().call("GET",space(a.flow().offer()),null,null,false)).path("stateEpoch").asLong());}
 Map<String,Object> requestBody(Active a){return Map.of("baseRevisionId",a.agreement().path("revisionId").asText(),"expectedEpoch",a.epoch(),"description","예약 전날 손님에게 자동 알림을 보내 주세요. 😀","targetRequirementIds",List.of(a.agreement().path("contract").path("items").get(0).path("requirementId").asText()));}
 JsonNode request(Active a)throws Exception{var r=a.flow().c().owner().call("POST",space(a.flow().offer())+"/work-requests",requestBody(a),key(),true);assertEquals(201,r.statusCode(),r.body());return data(r);}
 String rp(JsonNode r){return "/work-requests/"+r.path("workRequestId").asText();}
 Map<String,Object> analysisBody(Active a,JsonNode r){return Map.of("expectedVersion",r.path("rowVersion").asLong(),"expectedEpoch",a.epoch(),"baseRevisionId",a.agreement().path("revisionId").asText(),"allowAiUse",true,"consentVersion","change-dev-v1");}
 long analyze(Active a,JsonNode r)throws Exception{var x=a.flow().c().owner().call("POST",rp(r)+"/analyses",analysisBody(a,r),key(),true);assertEquals(202,x.statusCode(),x.body());return data(x).path("aiRunId").asLong();}
 JsonNode await(Active a,long run,String status)throws Exception{for(int i=0;i<180;i++){var x=a.flow().c().owner().call("GET","/ai-runs/"+run,null,null,false);ok(x);if(data(x).path("status").asText().equals(status))return data(x);Thread.sleep(40);}throw new AssertionError("Change status not reached: "+status);}
 Map<String,Object> newPatch(){return Map.of("title","예약 전날 자동 알림","text","확정 예약 손님에게 방문 전날 알림을 한 번 보냅니다.","kind","FUNCTION","scopeType","INCLUDED","criteria",List.of(Map.of("inspectorType","CLIENT","method","검수용 예약을 만들고 알림 시각을 확인합니다.","expectedResult","정해진 손님에게 알림이 한 번 전송됩니다.","environmentNote","검수용 문자 계정")));}
 Map<String,Object> draftBody(Active a,JsonNode r,long delta,int days){var b=new LinkedHashMap<String,Object>();b.put("expectedRequestVersion",r.path("rowVersion").asLong());b.put("expectedEpoch",a.epoch());b.put("baseRevisionId",a.agreement().path("revisionId").asText());b.put("requestKind","CHANGE");b.put("classificationReason","원계약에 없는 예약 전날 자동 알림을 추가합니다.");b.put("amountDeltaWon",delta);b.put("durationDeltaDays",days);b.put("patches",List.of(newPatch()));return b;}
 JsonNode changeDraft(Active a,JsonNode r,long delta,int days)throws Exception{var x=a.flow().c().developer().call("POST",rp(r)+"/change-drafts",draftBody(a,r,delta,days),key(),true);assertEquals(201,x.statusCode(),x.body());return data(x);}
 JsonNode sendChange(Active a,JsonNode p)throws Exception{var x=a.flow().c().developer().call("POST",pp(p)+"/submit",submitBody(p),key(),true);ok(x);return data(x);}
 JsonNode approve(Active a,JsonNode p)throws Exception{var x=a.flow().c().owner().call("POST",pp(p)+"/accept",decision(p),key(),true);ok(x);return data(x);}
 JsonNode edit(Active a,JsonNode r)throws Exception{var b=new LinkedHashMap<String,Object>(requestBody(a));b.put("expectedVersion",r.path("rowVersion").asLong());b.put("description","예약2시간 전 자동 알림으로 바꿔 주세요.");var x=a.flow().c().owner().call("PATCH",rp(r),b,key(),true);ok(x);return data(x);}
 @Test void requestIsVersionedPrivateAndOnlyClientCanCreateOrEdit()throws Exception{var a=active();var r=request(a);assertEquals(1,r.path("rowVersion").asInt());error(a.flow().c().developer().call("POST",space(a.flow().offer())+"/work-requests",requestBody(a),key(),true),403,"ACTION_NOT_ALLOWED");error(member().call("GET",rp(r),null,null,false),404,"RESOURCE_NOT_FOUND");assertEquals(2,edit(a,r).path("rowVersion").asInt());error(a.flow().c().owner().call("PATCH",rp(r),new LinkedHashMap<>(Map.of("expectedVersion",1,"baseRevisionId",a.agreement().path("revisionId").asText(),"expectedEpoch",a.epoch(),"description","오래된 요청","targetRequirementIds",List.of())),key(),true),409,"STALE_REVISION");}
 @Test
 @EnabledIfEnvironmentVariable(named="RUN_CHANGE_REAL_MODEL",matches="true")
 void realModelStoresAndReturnsChangeAnalysis() throws Exception {
    assertNotNull(System.getenv("CHANGE_TEST_AI_URL"));
    var active = active();
    var owner = active.flow().c().owner();
    var body = new LinkedHashMap<>(requestBody(active));
    body.put("description", "손님용 화면에 합의한 메뉴와 가격이 표시되지 않아요. 이 문제를 수정해 주세요.");
    var created = owner.call("POST", space(active.flow().offer()) + "/work-requests", body, key(), true);
    assertEquals(201, created.statusCode());
    long run = analyze(active, data(created));
    JsonNode job = null;
    for (int i = 0; i < 150; i++) {
        var response = owner.call("GET", "/ai-runs/" + run, null, null, false);
        ok(response);
        job = data(response);
        if (!Set.of("PENDING", "RUNNING").contains(job.path("status").asText())) break;
        Thread.sleep(200);
    }
    assertNotNull(job);
    assertEquals("SUCCEEDED", job.path("status").asText(), job.path("error").path("code").asText());
    var result = job.path("result");
    assertEquals("IN_SCOPE_CORRECTION_CANDIDATE", result.path("classification_candidate").asText());
    assertFalse(result.path("source_ids").isEmpty());
    assertTrue(result.path("price_delta").isNull());
    var saved = jdbc.queryForObject("SELECT result_json FROM ai_runs WHERE id=?", String.class, run);
    var envelope = json.readTree(saved);
    assertEquals(result, envelope.path("result"));
    assertEquals(active.agreement().path("revisionId"), envelope.path("context_echo").path("agreement_revision_id"));
    assertEquals(active.agreement().path("snapshotHash"), envelope.path("context_echo").path("scope_hash"));
    assertFalse(REQUESTS.containsKey(envelope.path("request_id").asText()), "Peer stub received the actual run");
    System.out.println("CHANGE_DISPLAY_SCOPE_PASS existing agreed menu fields remain in scope with evidence");
    ok(active.flow().c().developer().call("GET", "/ai-runs/" + run, null, null, false));
    error(member().call("GET", "/ai-runs/" + run, null, null, false), 404, "RESOURCE_NOT_FOUND");
    ok(owner.call("DELETE", "/ai-runs/" + run + "/consent", null, key(), true));
    assertTrue(await(active, run, "STALE").path("result").isNull());
    assertEquals(active.agreement(), current(active).agreement());

    var restricted = active("로그인한 회원만 과정 이름과 정원을 표시한다.");
    var restrictedRequest = new LinkedHashMap<>(requestBody(restricted));
    restrictedRequest.put("description", "과정 이름과 정원이 보이지 않아요. 수정해 주세요.");
    var restrictedOwner = restricted.flow().c().owner();
    var pending = restrictedOwner.call("POST", space(restricted.flow().offer()) + "/work-requests", restrictedRequest, key(), true);
    assertEquals(201, pending.statusCode(), pending.body());
    long restrictedRun = analyze(restricted, data(pending));
    var restrictedJob = await(restricted, restrictedRun, "SUCCEEDED").path("result");
    assertEquals("NEEDS_CLARIFICATION", restrictedJob.path("classification_candidate").asText());
    assertFalse(restrictedJob.path("source_ids").isEmpty());
    assertEquals(restricted.agreement(), current(restricted).agreement());
    System.out.println("CHANGE_PREREQUISITE_PASS confirmed login clause stays provisional with evidence");

    var variant = active("로그인한 경우 메뉴와 가격을 표시한다.");
    var variantResult = reportDisplayDefect(variant, "손님용 화면에 합의한 메뉴와 가격이 표시되지 않아요. 이 문제를 수정해 주세요.");
    assertEquals("NEEDS_CLARIFICATION", variantResult.path("classification_candidate").asText());
    var afterLogin = active("로그인한 회원만 공고명과 접수 기간을 표시한다.");
    var afterLoginResult = reportDisplayDefect(afterLogin, "회원으로 로그인한 상태에서 공고명과 접수 기간이 보이지 않아요. 수정해 주세요.");
    assertEquals("IN_SCOPE_CORRECTION_CANDIDATE", afterLoginResult.path("classification_candidate").asText());
    System.out.println("CHANGE_FINAL_VARIANT " + json.writeValueAsString(Map.of(
      "expected", "NEEDS_CLARIFICATION", "observed", variantResult.path("classification_candidate").asText(),
      "revision", variant.agreement().path("revisionId").asText(), "snapshotHash", variant.agreement().path("snapshotHash").asText(),
      "evidence", variantResult.path("source_ids"), "satisfied", afterLoginResult.path("classification_candidate").asText())));

    var supplemental = current(active);
    long modelRun = analyze(supplemental, request(supplemental));
    JsonNode modelJob = null;
    for (int i = 0; i < 150; i++) {
        var response = owner.call("GET", "/ai-runs/" + modelRun, null, null, false);
        ok(response);
        modelJob = data(response);
        if (!Set.of("PENDING", "RUNNING").contains(modelJob.path("status").asText())) break;
        Thread.sleep(200);
    }
    assertNotNull(modelJob);
    assertEquals("SUCCEEDED", modelJob.path("status").asText(), modelJob.path("error").path("code").asText());
    assertTrue(Set.of("CONTRACT_CHANGE_CANDIDATE", "NEEDS_CLARIFICATION")
        .contains(modelJob.path("result").path("classification_candidate").asText()));
    var proposalAnalysis = json.readTree(jdbc.queryForObject("SELECT result_json FROM ai_runs WHERE id=?",
        String.class, modelRun));
    assertEquals(modelJob.path("result"), proposalAnalysis.path("result"));
    assertEquals(active.agreement(), current(active).agreement());
    System.out.println("CHANGE_REAL_MODEL request_id=" + proposalAnalysis.path("request_id").asText() + " persisted=true");

    if ("true".equals(System.getenv("RUN_CHANGE_CHROME"))) {
        var frontend = Path.of("..", "frontend-vue");
        var chrome = new ProcessBuilder("node", "tests/change-live.mjs")
          .directory(frontend.toFile()).redirectErrorStream(true).start();
        try {
            try (var input = chrome.getOutputStream()) {
                input.write(json.writeValueAsBytes(Map.of("javaOrigin", "http://127.0.0.1:" + port,
                  "loginId", variant.flow().c().owner().loginId, "password", "Synthetic-matching-password!",
                  "workspaceId", variant.flow().offer().path("workspaceId").asText(), "expectPrerequisite", true)));
            }
            assertTrue(chrome.waitFor(65, TimeUnit.SECONDS), "Vue automation timed out");
            var output = new String(chrome.getInputStream().readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
            assertEquals(0, chrome.exitValue(), output);
            assertTrue(output.contains("TEAM_CHANGE_CHROME_PASS"));
            System.out.println(output.strip());
        } finally {
            if (chrome.isAlive()) chrome.destroyForcibly();
        }
    }
 }

 private JsonNode reportDisplayDefect(Active basis, String description) throws Exception {
    var body = new LinkedHashMap<>(requestBody(basis));
    body.put("description", description);
    var created = basis.flow().c().owner().call("POST", space(basis.flow().offer()) + "/work-requests", body, key(), true);
    assertEquals(201, created.statusCode(), created.body());
    var run = analyze(basis, data(created));
    var result = await(basis, run, "SUCCEEDED").path("result");
    assertFalse(result.path("source_ids").isEmpty());
    assertEquals(basis.agreement(), current(basis).agreement());
    return result;
 }

 private final HttpClient relayClient = HttpClient.newHttpClient();

 private JsonNode relay(String method, String path) throws Exception {
    var input = HttpRequest.newBuilder(URI.create(System.getenv("TEST_MODEL_RELAY_URL")+path))
        .timeout(java.time.Duration.ofSeconds(40))
        .header("Authorization", "Bearer "+System.getenv("TEST_MODEL_RELAY_TOKEN"))
        .method(method, HttpRequest.BodyPublishers.noBody()).build();
    var response = relayClient.send(input, HttpResponse.BodyHandlers.ofString());
    assertEquals(200, response.statusCode());
    return json.readTree(response.body());
 }

 private JsonNode awaitRelay(String field) throws Exception {
    for (int i = 0; i < 400; i++) {
        var state = relay("GET", "/state");
        if (state.path(field).asLong() > 0) return state;
        Thread.sleep(12);
    }
    throw new AssertionError("Real model relay did not report " + field);
 }

 private void assertRealOverlap(Active basis, long run, String label) throws Exception {
    relay("POST", "/mutation");
    var state = awaitRelay("stream_read_finished");
    long first = state.path("first_token").asLong();
    long mutation = state.path("mutation").asLong();
    long finished = state.path("stream_read_finished").asLong();
    assertTrue(first < mutation && mutation < finished, state.toString());
    var stale = await(basis, run, "STALE");
    assertTrue(stale.path("result").isNull());
    assertNull(jdbc.queryForObject("SELECT result_json FROM ai_runs WHERE id=?", String.class, run));
    String id = jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?", String.class, run);
    System.out.println(label + " request_id=" + id + " " + state);
 }

 @Test
 @EnabledIfEnvironmentVariable(named="RUN_CHANGE_MODEL_RACES",matches="true")
 void realModelRaceWhenContractVersionChanges() throws Exception {
    var original = active();
    var target = request(original);
    var second = request(original);
    var proposal = sendChange(original, changeDraft(original, second, 200000, 3));
    var basis = current(original);
    relay("POST", "/arm/race");
    long run = analyze(basis, target);
    awaitRelay("first_token");
    assertEquals("APPROVED", approve(basis, proposal).path("status").asText());
    assertRealOverlap(basis, run, "REAL_RACE_VERSION");
    assertEquals(2, current(basis).agreement().path("versionNo").asInt());
 }

 @Test
 @EnabledIfEnvironmentVariable(named="RUN_CHANGE_MODEL_RACES",matches="true")
 void realModelRaceWhenConsentIsRevoked() throws Exception {
    var basis = active();
    var request = request(basis);
    relay("POST", "/arm/race");
    long run = analyze(basis, request);
    awaitRelay("first_token");
    ok(basis.flow().c().owner().call("DELETE","/ai-runs/"+run+"/consent",null,key(),true));
    assertRealOverlap(basis, run, "REAL_RACE_CONSENT");
    var other = basis.flow().c().developer().call("GET","/ai-runs/"+run,null,null,false);
    ok(other);
    assertTrue(data(other).path("result").isNull());
 }

 @Test
 @EnabledIfEnvironmentVariable(named="RUN_CHANGE_MODEL_RACES",matches="true")
 void realModelRaceWhenServerStopsAndRestarts() throws Exception {
    var basis = active();
    var request = request(basis);
    relay("POST", "/arm/kill");
    long failed = analyze(basis, request);
    var state = awaitRelay("killed");
    assertTrue(state.path("first_token").asLong() < state.path("killed").asLong());
    assertEquals("MODEL_UNAVAILABLE", await(basis, failed, "FAILED").path("error").path("code").asText());
    assertNull(jdbc.queryForObject("SELECT result_json FROM ai_runs WHERE id=?", String.class, failed));
    ok(basis.flow().c().developer().call("GET",rp(request),null,null,false));
    relay("POST", "/restart");
    long next = analyze(basis, request);
    assertNotEquals(failed, next);
    await(basis, next, "SUCCEEDED");
    var manual = changeDraft(basis, request, 200000, 3);
    assertEquals("DRAFT", manual.path("status").asText());
    if ("true".equals(System.getenv("RUN_CHANGE_FAILURE_CHROME"))) {
        relay("POST", "/arm/kill");
        var chrome = new ProcessBuilder("node", "tests/change-live.mjs")
            .directory(Path.of("..", "frontend-vue").toFile()).redirectErrorStream(true).start();
        try {
            try (var input = chrome.getOutputStream()) {
                input.write(json.writeValueAsBytes(Map.of("javaOrigin", "http://127.0.0.1:" + port,
                    "loginId", basis.flow().c().owner().loginId, "password", "Synthetic-matching-password!",
                    "workspaceId", basis.flow().offer().path("workspaceId").asText(), "expectFailure", true)));
            }
            assertTrue(chrome.waitFor(60, TimeUnit.SECONDS), "Vue failure feedback timed out");
            var output = new String(chrome.getInputStream().readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
            assertEquals(0, chrome.exitValue(), output);
            assertTrue(output.contains("TEAM_CHANGE_FAILURE_CHROME_PASS"));
            System.out.println(output.strip());
        } finally {
            if (chrome.isAlive()) chrome.destroyForcibly();
            relay("POST", "/restart");
        }
    }
    System.out.println("REAL_RACE_KILL_RETRY " + state);
 }

 @Test
 @EnabledIfEnvironmentVariable(named="RUN_CHANGE_MODEL_RACES",matches="true")
 void realModelRaceTimeoutAfterFirstToken() throws Exception {
    var basis = active();
    var request = request(basis);
    relay("POST", "/arm/timeout");
    long run = analyze(basis, request);
    var stream = awaitRelay("first_token");
    try {
        JsonNode response = null;
        for (int i = 0; i < 100; i++) {
            var http = basis.flow().c().owner().call("GET","/ai-runs/"+run,null,null,false);
            ok(http);
            response = data(http);
            if ("FAILED".equals(response.path("status").asText())) break;
            Thread.sleep(120);
        }
        assertNotNull(response);
        assertEquals("MODEL_TIMEOUT", response.path("error").path("code").asText());
        assertTrue(response.path("result").isNull());
        System.out.println("REAL_RACE_TIMEOUT " + stream);
    } finally {
        relay("POST", "/mutation");
    }
 }

 @Test void currentConfirmedAgreementIsComparedWithRealStoredRequestWire()throws Exception{var a=active();var r=request(a);long id=analyze(a,r);var result=await(a,id,"SUCCEEDED");assertTrue(result.path("result").path("price_delta").isNull());String requestId=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,id);var q=json.readTree(REQUESTS.get(requestId));assertEquals(a.agreement().path("snapshotHash").asText(),q.path("context").path("scope_hash").asText());assertEquals(3010000,q.path("payload").path("agreement").path("total_amount_won").asLong());assertEquals(r.path("description").asText(),q.path("payload").path("request_text").asText());var out=Path.of("target/change-contract-fixtures");Files.createDirectories(out);Files.write(out.resolve("CHANGE_request.json"),REQUESTS.get(requestId));Files.write(out.resolve("CHANGE_response.json"),RESPONSES.get(requestId));ok(a.flow().c().developer().call("GET","/ai-runs/"+id,null,null,false));}
 @Test void aiCannotInventPriceRequirementContextOrSources()throws Exception{for(String mode:List.of("BAD_PRICE","UNKNOWN_REQUIREMENT","BAD_CONTEXT","UNKNOWN_SOURCE")){var a=active();var r=request(a);MODES.put(r.path("workRequestId").asLong(),mode);assertEquals("AI_OUTPUT_INVALID",await(a,analyze(a,r),"FAILED").path("error").path("code").asText());}}
 @Test void aiFailureTimeoutAndConsentRevocationAreVisible()throws Exception{for(String mode:List.of("FAIL","TIMEOUT")){var a=active();var r=request(a);MODES.put(r.path("workRequestId").asLong(),mode);var result=await(a,analyze(a,r),"FAILED");assertEquals(mode.equals("FAIL")?"MODEL_NOT_CONFIGURED":"MODEL_TIMEOUT",result.path("error").path("code").asText());assertFalse(result.toString().contains("private-provider-detail"));}var a=active();var r=request(a);long run=analyze(a,r);await(a,run,"SUCCEEDED");ok(a.flow().c().owner().call("DELETE","/ai-runs/"+run+"/consent",null,key(),true));assertTrue(await(a,run,"STALE").path("result").isNull());}
 @Test void editedRequestInvalidatesCompletedAndInFlightComparison()throws Exception{var a=active();var r=request(a);long run=analyze(a,r);await(a,run,"SUCCEEDED");edit(a,r);await(a,run,"STALE");var b=active();var rr=request(b);MODES.put(rr.path("workRequestId").asLong(),"BLOCK");long running=analyze(b,rr);assertTrue(entered.await(4,TimeUnit.SECONDS));edit(b,rr);release.countDown();assertTrue(await(b,running,"STALE").path("result").isNull());}
 @Test void analysisAndDraftReplaysDoNotDuplicateJobsOrPrice()throws Exception{var a=active();var r=request(a);String k=key();var x=a.flow().c().owner().call("POST",rp(r)+"/analyses",analysisBody(a,r),k,true);assertEquals(202,x.statusCode());assertEquals(data(x),data(a.flow().c().owner().call("POST",rp(r)+"/analyses",analysisBody(a,r),k,true)));await(a,data(x).path("aiRunId").asLong(),"SUCCEEDED");k=key();var body=draftBody(a,r,200000,3);var d=a.flow().c().developer().call("POST",rp(r)+"/change-drafts",body,k,true);assertEquals(201,d.statusCode(),d.body());assertEquals(data(d),data(a.flow().c().developer().call("POST",rp(r)+"/change-drafts",body,k,true)));assertEquals(3210000,data(d).path("contract").path("amountWon").asLong());}
 @Test void exactChangePlanNeedsTwoDifferentActorsAndBecomesVersionTwo()throws Exception{var a=active();var r=request(a);var d=changeDraft(a,r,200000,3);assertEquals(3210000,d.path("contract").path("amountWon").asLong());assertEquals(26,d.path("contract").path("durationDays").asInt());assertEquals(3,d.path("contract").path("items").size());var p=sendChange(a,d);assertEquals(1,p.path("decisions").size());assertEquals(a.agreement(),data(a.flow().c().owner().call("GET",space(a.flow().offer())+"/agreement",null,null,false)));var approved=approve(a,p);assertEquals("APPROVED",approved.path("status").asText());var after=current(a);assertEquals(2,after.agreement().path("versionNo").asInt());assertEquals(p.path("snapshotHash"),after.agreement().path("snapshotHash"));assertEquals(2,after.agreement().path("decisions").size());assertEquals("IN_PROGRESS",data(a.flow().c().owner().call("GET",rp(r),null,null,false)).path("status").asText());assertEquals("CONFIRMED",jdbc.queryForObject("SELECT status FROM agreement_revisions WHERE id=?",String.class,a.agreement().path("revisionId").asLong()));var out=Path.of("target/change-contract-fixtures");Files.createDirectories(out);Files.writeString(out.resolve("changed-agreement.json"),json.writeValueAsString(after.agreement()));Files.writeString(out.resolve("changed-ai-basis.json"),json.writeValueAsString(aiScope.prepare(json.treeToValue(after.agreement(),AgreementDtos.Confirmed.class))));}
 @Test void changeNotificationsReachTheReceivingPartyAtEachTransition() throws Exception {
  var a = active();
  var owner = a.flow().c().owner();
  var developer = a.flow().c().developer();
  var outsider = member();
  var workspaceId = a.flow().offer().path("workspaceId");
  var r = request(a);
  String requestEvent = "WORK_REQUEST_RECEIVED:" + r.path("workRequestId").asText();
  assertNotice(developer, requestEvent, workspaceId);
  assertTrue(notices(owner, requestEvent).isEmpty());
  assertTrue(notices(outsider, requestEvent).isEmpty());

  var draft = changeDraft(a, r, 200000, 3);
  String proposalId = draft.path("proposalId").asText();
  String submitted = "CHANGE_PROPOSAL_SUBMITTED:" + proposalId;
  String confirmed = "CHANGE_AGREEMENT_CONFIRMED:" + proposalId;
  assertTrue(notices(owner, submitted).isEmpty());
  var pending = sendChange(a, draft);
  assertNotice(owner, submitted, workspaceId);
  assertTrue(notices(developer, submitted).isEmpty());
  assertTrue(notices(outsider, submitted).isEmpty());
  assertTrue(notices(developer, confirmed).isEmpty());

  String acceptKey = key();
  var first = owner.call("POST", pp(pending) + "/accept", decision(pending), acceptKey, true);
  ok(first);
  var replay = owner.call("POST", pp(pending) + "/accept", decision(pending), acceptKey, true);
  ok(replay);
  assertEquals(data(first), data(replay));
  assertNotice(developer, confirmed, workspaceId);
  assertTrue(notices(owner, confirmed).isEmpty());
  assertTrue(notices(outsider, confirmed).isEmpty());
 }
 private List<JsonNode> notices(Browser browser, String event) throws Exception {
  var response = browser.call("GET", "/notifications", null, null, false);
  ok(response);
  return data(response).path("items").valueStream().filter(n -> event.equals(n.path("eventKey").asText())).toList();
 }
 private void assertNotice(Browser browser, String event, JsonNode workspaceId) throws Exception {
  var candidates = notices(browser, event);
  assertEquals(1, candidates.size());
  assertEquals("WORKSPACE", candidates.getFirst().path("targetKind").asText());
  assertEquals(workspaceId, candidates.getFirst().path("targetId"));
 }
 @Test void successiveChangesUseLatestConfirmedTotalAndDuration()throws Exception{var a=active();var r=request(a);approve(a,sendChange(a,changeDraft(a,r,200000,3)));var next=current(a);var second=request(next);long run=analyze(next,second);await(next,run,"SUCCEEDED");String rid=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,run);var q=json.readTree(REQUESTS.get(rid));assertEquals(3210000,q.path("payload").path("agreement").path("total_amount_won").asLong());assertEquals(next.agreement().path("revisionId").asText(),q.path("context").path("agreement_revision_id").asText());var out=Path.of("target/change-contract-fixtures");Files.createDirectories(out);Files.write(out.resolve("CHANGE_latest_request.json"),REQUESTS.get(rid));Files.write(out.resolve("CHANGE_latest_response.json"),RESPONSES.get(rid));var d=changeDraft(next,second,50000,2);assertEquals(3260000,d.path("contract").path("amountWon").asLong());assertEquals(28,d.path("contract").path("durationDays").asInt());approve(next,sendChange(next,d));assertEquals(3,current(next).agreement().path("versionNo").asInt());}
 @Test void aReplacementDraftUsesBaseRatherThanPreviousUnapprovedDraft()throws Exception{var a=active();var r=request(a);var first=changeDraft(a,r,200000,3);var next=current(a);var second=changeDraft(next,r,50000,1);assertEquals(3060000,second.path("contract").path("amountWon").asLong());assertEquals(24,second.path("contract").path("durationDays").asInt());error(a.flow().c().developer().call("POST",pp(first)+"/submit",submitBody(first),key(),true),409,"STALE_REVISION");}
 @Test void changedRequestOrNewDraftCannotReuseOldChangeConsent()throws Exception{var a=active();var r=request(a);var p=sendChange(a,changeDraft(a,r,200000,3));var now=current(a);var edited=edit(now,r);assertEquals("STALE",data(a.flow().c().owner().call("GET",pp(p),null,null,false)).path("status").asText());error(a.flow().c().owner().call("POST",pp(p)+"/accept",decision(p),key(),true),409,"STATE_CONFLICT");var newer=sendChange(now,changeDraft(now,edited,50000,1));assertNotEquals(p.path("snapshotHash"),newer.path("snapshotHash"));assertEquals(1,newer.path("decisions").size());approve(now,newer);}
 @Test void wrongHashEpochSelfApprovalOrOutsiderCannotApplyChange()throws Exception{var a=active();var p=sendChange(a,changeDraft(a,request(a),200000,3));var bad=decision(p);bad.put("snapshotHash","0".repeat(64));error(a.flow().c().owner().call("POST",pp(p)+"/accept",bad,key(),true),409,"STATE_CONFLICT");bad=decision(p);bad.put("expectedEpoch",0);error(a.flow().c().owner().call("POST",pp(p)+"/accept",bad,key(),true),409,"STALE_REVISION");error(a.flow().c().developer().call("POST",pp(p)+"/accept",decision(p),key(),true),403,"ACTION_NOT_ALLOWED");error(member().call("GET",pp(p),null,null,false),404,"RESOURCE_NOT_FOUND");}
 @Test void correctionsHaveNoAdditionalChargeAndCannotAddNewScope()throws Exception{var a=active();var r=request(a);var body=draftBody(a,r,1000,0);body.put("requestKind","CORRECTION");error(a.flow().c().developer().call("POST",rp(r)+"/change-drafts",body,key(),true),400,"VALIDATION_FAILED");body=draftBody(a,r,0,0);body.put("requestKind","CORRECTION");body.put("patches",List.of());var response=a.flow().c().developer().call("POST",rp(r)+"/change-drafts",body,key(),true);assertEquals(201,response.statusCode(),response.body());assertEquals(3010000,data(response).path("contract").path("amountWon").asLong());}
 @Test void cancelBlocksPendingComparisonAndChangeAgreement()throws Exception{var a=active();var r=request(a);var p=sendChange(a,changeDraft(a,r,200000,3));ok(a.flow().c().owner().call("POST",rp(r)+"/cancel",Map.of("expectedVersion",1),key(),true));assertEquals("STALE",data(a.flow().c().owner().call("GET",pp(p),null,null,false)).path("status").asText());error(a.flow().c().owner().call("POST",pp(p)+"/accept",decision(p),key(),true),409,"STATE_CONFLICT");}
 @Test void anotherConfirmedChangeInvalidatesOtherRequestsAndAi()throws Exception{var a=active();var oldRequest=request(a);long run=analyze(a,oldRequest);await(a,run,"SUCCEEDED");var other=request(a);approve(a,sendChange(a,changeDraft(a,other,200000,3)));await(a,run,"STALE");assertFalse(data(a.flow().c().owner().call("GET",rp(oldRequest),null,null,false)).path("basisCurrent").asBoolean());error(a.flow().c().developer().call("POST",rp(oldRequest)+"/change-drafts",draftBody(current(a),oldRequest,100,1),key(),true),409,"STALE_REVISION");}
 @Test void approvedChangePreservesOriginsAndRequiresIncludedItemCriteria()throws Exception{var a=active();var r=request(a);var body=draftBody(a,r,200000,3);var patch=new LinkedHashMap<String,Object>(newPatch());patch.put("criteria",List.of());body.put("patches",List.of(patch));error(a.flow().c().developer().call("POST",rp(r)+"/change-drafts",body,key(),true),400,"VALIDATION_FAILED");var p=sendChange(a,changeDraft(a,r,200000,3));approve(a,p);long revision=p.path("revisionId").asLong();assertEquals(3,jdbc.queryForObject("SELECT COUNT(*) FROM revision_item_origins WHERE revision_id=?",Integer.class,revision));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM revision_item_origins WHERE revision_id=? AND posting_item_id IS NULL",Integer.class,revision));assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("UPDATE revision_requirements SET description='changed' WHERE revision_id=?",revision));}
 @Test void moneyAndDurationMayDecreaseButCannotOverflowOrBecomeNonPositive()throws Exception{var a=active();var r=request(a);error(a.flow().c().developer().call("POST",rp(r)+"/change-drafts",draftBody(a,r,-3010000,0),key(),true),400,"VALIDATION_FAILED");error(a.flow().c().developer().call("POST",rp(r)+"/change-drafts",draftBody(a,r,999999999999999L,0),key(),true),400,"VALIDATION_FAILED");error(a.flow().c().developer().call("POST",rp(r)+"/change-drafts",draftBody(a,r,0,-23),key(),true),400,"VALIDATION_FAILED");var p=changeDraft(a,r,-100000,-1);assertEquals(2910000,p.path("contract").path("amountWon").asLong());assertEquals(22,p.path("contract").path("durationDays").asInt());}
 @Test void clientCanCounterARejectedDeveloperProposalAndDeveloperAloneCanAccept()throws Exception {
  var a=active();
  var owner=a.flow().c().owner();
  var developer=a.flow().c().developer();
  var outsider=member();
  var request=request(a);
  String path=rp(request)+"/change-drafts";
  var draft=changeDraft(a,request,200000,3);
  var pending=sendChange(a,draft);
  var body=draftBody(current(a),request,50000,1);
  error(owner.call("POST",path,body,key(),true),403,"ACTION_NOT_ALLOWED");
  body.put("counterProposalId",pending.path("proposalId").asText());
  error(owner.call("POST",path,body,key(),true),409,"STATE_CONFLICT");
  ok(owner.call("POST",pp(pending)+"/reject",decision(pending),key(),true));
  assertEquals(a.agreement(),current(a).agreement());
  var counterBody=draftBody(current(a),request,50000,1);
  counterBody.put("counterProposalId",pending.path("proposalId").asText());
  error(outsider.call("POST",path,counterBody,key(),true),404,"RESOURCE_NOT_FOUND");
  String key=key();
  var created=owner.call("POST",path,counterBody,key,true);
  assertEquals(201,created.statusCode(),created.body());
  var counter=data(created);
  assertEquals(counter,data(owner.call("POST",path,counterBody,key,true)));
  assertEquals(Long.toString(owner.id),counter.path("proposerId").asText());
  assertEquals(Long.toString(developer.id),counter.path("responderId").asText());
  assertEquals(3060000,counter.path("contract").path("amountWon").asLong());
  assertEquals(24,counter.path("contract").path("durationDays").asInt());
  assertEquals(pending.path("proposalId"),counter.path("contract").path("terms").path("change").path("counterProposalId"));
  error(developer.call("GET",pp(counter),null,null,false),404,"RESOURCE_NOT_FOUND");
  var developerHistory=data(developer.call("GET",space(a.flow().offer())+"/proposals",null,null,false));
  assertFalse(developerHistory.path("items").valueStream().anyMatch(p->p.path("proposalId").equals(counter.path("proposalId"))));
  error(developer.call("POST",pp(counter)+"/submit",submitBody(counter),key(),true),404,"RESOURCE_NOT_FOUND");
  var submitted=owner.call("POST",pp(counter)+"/submit",submitBody(counter),key(),true);
  ok(submitted);
  var proposal=data(submitted);
  assertEquals("PENDING",proposal.path("status").asText());
  assertEquals(a.agreement(),current(a).agreement());
  var counterpart=data(developer.call("GET",pp(proposal),null,null,false));
  assertTrue(counterpart.path("canAccept").asBoolean());
  error(owner.call("POST",pp(proposal)+"/accept",decision(proposal),key(),true),403,"ACTION_NOT_ALLOWED");
  String acceptKey=key();
  var accepted=developer.call("POST",pp(proposal)+"/accept",decision(proposal),acceptKey,true);
  ok(accepted);
  assertEquals(data(accepted),data(developer.call("POST",pp(proposal)+"/accept",decision(proposal),acceptKey,true)));
  assertEquals(3060000,current(a).agreement().path("contract").path("amountWon").asLong());
  assertEquals(2,current(a).agreement().path("versionNo").asInt());
  assertEquals("REJECTED",data(owner.call("GET",pp(pending),null,null,false)).path("status").asText());
  assertNotice(developer,"CHANGE_PROPOSAL_SUBMITTED:"+counter.path("proposalId").asText(),counter.path("workspaceId"));
  assertNotice(owner,"CHANGE_AGREEMENT_CONFIRMED:"+counter.path("proposalId").asText(),counter.path("workspaceId"));
 }

 @Test void counterProposalCanBeRevisedByItsAuthorAndMustUseCurrentRejectedBasis()throws Exception {
  var a=active();
  var owner=a.flow().c().owner();
  var developer=a.flow().c().developer();
  var request=request(a);
  var rejected=sendChange(a,changeDraft(a,request,200000,3));
  ok(owner.call("POST",pp(rejected)+"/reject",decision(rejected),key(),true));
  var firstBody=draftBody(current(a),request,100000,2);
  firstBody.put("counterProposalId",rejected.path("proposalId").asText());
  var firstResponse=owner.call("POST",rp(request)+"/change-drafts",firstBody,key(),true);
  assertEquals(201,firstResponse.statusCode(),firstResponse.body());
  var first=data(firstResponse);
  var secondBody=draftBody(current(a),request,50000,1);
  secondBody.put("counterProposalId",rejected.path("proposalId").asText());
  var secondResponse=owner.call("POST",rp(request)+"/change-drafts",secondBody,key(),true);
  assertEquals(201,secondResponse.statusCode(),secondResponse.body());
  var second=data(secondResponse);
  assertNotEquals(first.path("proposalId"),second.path("proposalId"));
  var submitOld=owner.call("POST",pp(first)+"/submit",submitBody(first),key(),true);
  assertEquals(409,submitOld.statusCode());
  var submitted=owner.call("POST",pp(second)+"/submit",submitBody(second),key(),true);
  ok(submitted);
  ok(developer.call("POST",pp(second)+"/reject",decision(data(submitted)),key(),true));
  assertEquals(a.agreement(),current(a).agreement());
  var devBody=draftBody(current(a),request,75000,2);
  devBody.put("counterProposalId",second.path("proposalId").asText());
  var devCounter=developer.call("POST",rp(request)+"/change-drafts",devBody,key(),true);
  assertEquals(201,devCounter.statusCode(),devCounter.body());
  var staleBody=draftBody(current(a),request,20000,1);
  staleBody.put("counterProposalId",rejected.path("proposalId").asText());
  error(owner.call("POST",rp(request)+"/change-drafts",staleBody,key(),true),409,"STALE_REVISION");
 }

 @Test void rejectAndWithdrawKeepCurrentContractAndResponseHistory() throws Exception {
  for (boolean reject : List.of(true, false)) {
   var active = active();
   var p = sendChange(active, changeDraft(active, request(active), 200000, 3));
   var owner = active.flow().c().owner();
   var developer = active.flow().c().developer();
   var actor = reject ? owner : developer;
   var recipient = reject ? developer : owner;
   var outsider = member();
   String path = pp(p) + (reject ? "/reject" : "/withdraw");
   String event = (reject ? "CHANGE_PROPOSAL_REJECTED:" : "CHANGE_PROPOSAL_WITHDRAWN:") + p.path("proposalId").asText();
   String commandKey = key();
   var body = decision(p);
   assertTrue(notices(recipient, event).isEmpty());

   var response = actor.call("POST", path, body, commandKey, true);
   ok(response);
   var replay = actor.call("POST", path, body, commandKey, true);
   ok(replay);
   assertEquals(data(response), data(replay));
   assertEquals(reject ? "REJECTED" : "WITHDRAWN", data(response).path("status").asText());
   assertEquals(2, data(response).path("decisions").size());
   assertEquals(active.agreement(), current(active).agreement());
   assertNotice(recipient, event, p.path("workspaceId"));
   assertTrue(notices(actor, event).isEmpty());
   assertTrue(notices(outsider, event).isEmpty());
  }
 }
 @Test void concurrentAcceptanceConfirmsOneNewVersion()throws Exception{var a=active();var p=sendChange(a,changeDraft(a,request(a),200000,3));var pool=Executors.newFixedThreadPool(2);try{var x=pool.submit(()->a.flow().c().owner().call("POST",pp(p)+"/accept",decision(p),key(),true));var y=pool.submit(()->a.flow().c().owner().call("POST",pp(p)+"/accept",decision(p),key(),true));var codes=List.of(x.get().statusCode(),y.get().statusCode());assertTrue(codes.contains(200)&&codes.contains(409));assertEquals(2,current(a).agreement().path("versionNo").asInt());assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM proposal_decisions WHERE proposal_id=? AND action='ACCEPT'",Integer.class,p.path("proposalId").asLong()));}finally{pool.shutdownNow();}}
 @Test void staleAiCannotBeAttachedAndDeveloperCannotRevokeClientsConsent()throws Exception{var a=active();var r=request(a);long run=analyze(a,r);await(a,run,"SUCCEEDED");error(a.flow().c().developer().call("DELETE","/ai-runs/"+run+"/consent",null,key(),true),403,"ACTION_NOT_ALLOWED");var changed=edit(a,r);var body=draftBody(a,changed,200000,3);body.put("aiRunId",Long.toString(run));error(a.flow().c().developer().call("POST",rp(changed)+"/change-drafts",body,key(),true),409,"STALE_REVISION");}
 @Test void mixedInitialAndChangeHistoryAndCsrfRemainConsistent()throws Exception{var a=active();var r=request(a);error(a.flow().c().developer().call("POST",rp(r)+"/change-drafts",draftBody(a,r,200000,3),key(),false),403,"CSRF_INVALID");var p=sendChange(a,changeDraft(a,r,200000,3));var page=a.flow().c().owner().call("GET",space(a.flow().offer())+"/proposals",null,null,false);ok(page);assertEquals(2,data(page).path("items").size());assertEquals(p.path("proposalId"),data(page).path("items").get(0).path("proposalId"));approve(a,p);}
 @Test void fixedDeliveryDateFollowsChangedTotalDuration()throws Exception{var f=flow();var b=supplementBody(f);b.put("startMode","FIXED_DATE");b.put("startDate","2026-12-10");var completed=f.c().owner().call("PATCH",draftPath(f.draft()),b,key(),true);ok(completed);f=new Flow(f.c(),f.offer(),data(completed));var p=submit(f,proposal(f));ok(f.c().developer().call("POST",pp(p)+"/accept",decision(p),key(),true));var a=current(new Active(f,data(f.c().owner().call("GET",space(f.offer())+"/agreement",null,null,false)),0));var d=changeDraft(a,request(a),200000,3);assertEquals(26,d.path("contract").path("durationDays").asInt());assertEquals("2027-01-05",d.path("contract").path("scheduleAndReview").path("deliveryDueDate").asText());}
 @AfterAll static void stop(){AI.stop(0);}
}
