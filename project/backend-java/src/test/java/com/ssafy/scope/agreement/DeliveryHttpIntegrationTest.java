package com.ssafy.scope.agreement;
import com.sun.net.httpserver.HttpServer;import java.net.*;import java.net.http.*;import java.nio.file.*;import java.util.*;import java.util.concurrent.*;
import org.junit.jupiter.api.*;import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;import org.springframework.beans.factory.annotation.*;import org.springframework.boot.test.context.SpringBootTest;import org.springframework.jdbc.core.JdbcTemplate;import org.springframework.test.context.DynamicPropertyRegistry;import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_DELIVERY_INTEGRATION",matches="true")
class DeliveryHttpIntegrationTest {
 static final JsonMapper JSON=JsonMapper.builder().build();static final Map<String,byte[]> REQUESTS=new ConcurrentHashMap<>(),RESPONSES=new ConcurrentHashMap<>();static final Map<Long,String> MODES=new ConcurrentHashMap<>();static final Path SNAPSHOTS;static final HttpServer AI;static volatile CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);
 static{try{SNAPSHOTS=Files.createTempDirectory("review-guide-synthetic-");AI=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);AI.setExecutor(Executors.newCachedThreadPool());AI.createContext("/internal/v3/analyses",e->{try{byte[] raw=e.getRequestBody().readAllBytes();assertEquals("synthetic-guide-token",e.getRequestHeaders().getFirst("X-Internal-Token"));assertEquals(HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(raw)),e.getRequestHeaders().getFirst("X-Request-SHA256"));var q=JSON.readTree(raw);assertEquals("REVIEW_GUIDE",q.path("task").asText());String id=q.path("request_id").asText();REQUESTS.put(id,raw);String mode=MODES.getOrDefault(q.path("context").path("delivery_id").asLong(),"VALID");if(mode.equals("BLOCK")){entered.countDown();release.await(8,TimeUnit.SECONDS);}if(mode.equals("TIMEOUT"))Thread.sleep(3400);var items=new ArrayList<Object>();for(var c:q.path("payload").path("agreement").path("criteria")){var g=new LinkedHashMap<String,Object>();g.put("criterion_id",c.path("criterion_id").asText());g.put("requirement_id",c.path("requirement_id").asText());g.put("steps",List.of("개발자가 제출한 검수용 링크를 엽니다.","계약의 확인 방법대로 실행하고 예상 결과와 비교해 주세요."));g.put("expected_result",c.path("expected_result").asText());g.put("source_ids",JSON.convertValue(c.path("source_ids"),List.class));items.add(g);}if(mode.equals("MISSING"))items.removeLast();if(mode.equals("DUPLICATE"))items.add(items.getFirst());if(mode.equals("BAD_EXPECTED"))((Map<String,Object>)items.getFirst()).put("expected_result","AI가 임의로 완화한 예상 결과");if(mode.equals("BAD_REQUIREMENT"))((Map<String,Object>)items.getFirst()).put("requirement_id","999999");if(mode.equals("MISSING_CRITERION_SOURCE"))((Map<String,Object>)items.getFirst()).put("source_ids",List.of());var result=new LinkedHashMap<String,Object>();result.put("guide_items",items);result.put("missing_environment",List.of());result.put("execution_status",mode.equals("AUTO_EXECUTE")?"EXECUTED":"NOT_EXECUTED");result.put("overall_acceptance",mode.equals("AUTO_ACCEPT")?"ACCEPTED":"NOT_DECIDED");var response=new LinkedHashMap<String,Object>();response.put("schema_version",q.path("schema_version").asText());response.put("request_id",id);response.put("task","REVIEW_GUIDE");response.put("context_echo",JSON.convertValue(q.path("context"),Map.class));response.put("status","OK");response.put("result",result);response.put("error",null);
  // The envelope must cite exactly the evidence used by the guide, not the entire delivery.
  response.put("used_source_ids", JSON.valueToTree(items).valueStream()
          .flatMap(item -> item.path("source_ids").valueStream())
          .map(JsonNode::asText).distinct().toList());
  response.put("warnings",List.of("SYNTHETIC_INTEGRATION_TEST"));if(mode.equals("BAD_CONTEXT")){var c=new LinkedHashMap<>(JSON.convertValue(q.path("context"),Map.class));c.put("delivery_id","99999999");response.put("context_echo",c);}if(mode.equals("UNKNOWN_SOURCE"))response.put("used_source_ids",List.of("invented"));int code=200;if(mode.equals("FAIL")){code=503;response.put("status","ERROR");response.put("result",null);response.put("error",Map.of("code","MODEL_NOT_CONFIGURED","message","private-provider-detail","retryable",false));}byte[] bytes=JSON.writeValueAsBytes(response);RESPONSES.put(id,bytes);e.getResponseHeaders().set("Content-Type","application/json");e.sendResponseHeaders(code,bytes.length);e.getResponseBody().write(bytes);}catch(Exception|AssertionError ignored){}finally{e.close();}});AI.start();}catch(Exception ex){throw new ExceptionInInitializerError(ex);}}
 @DynamicPropertySource static void props(DynamicPropertyRegistry r){r.add("app.ai.base-url",()->System.getenv().getOrDefault("CHANGE_TEST_AI_URL","http://127.0.0.1:"+AI.getAddress().getPort()));r.add("app.ai.service-token",()->System.getenv().getOrDefault("CHANGE_TEST_AI_TOKEN","synthetic-guide-token"));r.add("app.ai.worker.enabled",()->true);r.add("app.ai.consult-worker.enabled",()->false);r.add("app.ai.recommend-worker.enabled",()->false);r.add("app.ai.compare-worker.enabled",()->false);r.add("app.ai.change-worker.enabled",()->false);r.add("app.ai.review-guide-worker.enabled",()->true);r.add("app.ai.snapshot-directory",()->SNAPSHOTS.toString());r.add("app.ai.timeout-seconds",()->System.getenv("CHANGE_TEST_AI_URL")==null?3:30);r.add("app.ai.dispatch-delay-ms",()->30);r.add("app.ai.worker-initial-delay-ms",()->50);}
 @Value("${local.server.port}")int port;@Autowired JdbcTemplate jdbc;@Autowired JsonMapper json;@Autowired ConfirmedAgreementAiScope aiScope;@Autowired ReviewGuideWorker guideWorker;final List<Long> created=new ArrayList<>();
 @BeforeEach void setup(){entered=new CountDownLatch(1);release=new CountDownLatch(1);assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));}
 @AfterEach void cleanup(){release.countDown();for(long id:created)jdbc.update("UPDATE members SET status='WITHDRAWN',auth_version=auth_version+1 WHERE id=?",id);}
    class Browser {final HttpClient http=HttpClient.newBuilder().cookieHandler(new CookieManager(null,CookiePolicy.ACCEPT_ALL)).build();String token,loginId;long id;
        HttpResponse<String> call(String method,String path,Object body,String key,boolean csrf)throws Exception{var b=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1"+path)).timeout(java.time.Duration.ofSeconds(20)).header("Content-Type","application/json");if(key!=null)b.header("Idempotency-Key",key);if(csrf&&token!=null)b.header("X-CSRF-TOKEN",token);return http.send(b.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body))).build(),HttpResponse.BodyHandlers.ofString());}
        void token()throws Exception{token=data(call("GET","/csrf",null,null,false)).path("token").asText();}}
    Browser member()throws Exception{var b=new Browser();String login="m_"+UUID.randomUUID().toString().replace("-","").substring(0,12);b.loginId=login;b.token();var r=b.call("POST","/members",Map.of("loginId",login,"nickname",login,"password","Synthetic-matching-password!","termsVersion","dev-v1","privacyVersion","dev-v3"),null,true);ok(r);b.id=data(r).path("memberId").asLong();created.add(b.id);ok(b.call("POST","/sessions",Map.of("loginId",login,"password","Synthetic-matching-password!"),null,true));b.token();return b;}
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

 record Flow(Case c,JsonNode offer,JsonNode draft) {}
 Flow flow()throws Exception{var c=scenario();var a=answered(c,ask(c,null),10000,2);var o=accepted(refresh(c));return new Flow(c,o,applySet(c,o,draft(c,o),List.of(selection(a))));}
 Map<String,Object> supplementBody(Flow f){var c=f.c();var d=f.draft();var b=new LinkedHashMap<String,Object>(createBody(c,d.path("stateEpoch").asLong()));b.put("expectedApplicationVersion",d.path("applicationVersion").asLong());b.put("expectedDraftVersion",d.path("rowVersion").asLong());b.put("taxType","INCLUDED");b.put("startMode","AGREED_START");b.put("startDate",null);b.put("reviewDays",3);b.put("recheckDays",2);b.put("reviewStartRule","SUBMISSION");b.put("explicitReviewDate",null);b.put("paymentClause","검수 완료 후 계약 총액을 외부 이체하고 지급 기록을 남깁니다.");b.put("paymentDueDate",null);b.put("additionalCosts","문자 발송·서버 사용료는 별도 협의합니다.");b.put("sourceCodeClause","소스코드와 설치·운영 안내를 전달합니다.");b.put("defectSupportClause","납품 기능 오류를30일간 수정합니다.");b.put("cancellationClause","중도 종료는 진행 범위와 지급액을 양측이 별도 합의합니다.");var criteria=new ArrayList<Object>();for(var i:d.path("items"))criteria.add(Map.of("requirementId",i.path("requirementId").asText(),"inspectorType","CLIENT","method","검수용 사이트에서 해당 기능을 실행합니다.","expectedResult",i.path("text").asText(),"environmentNote","PC와 휴대폰의 테스트 사이트"));b.put("criteria",criteria);return b;}
 Flow complete(Flow f)throws Exception{return complete(f,supplementBody(f));}
 Flow complete(Flow f,Map<String,Object> terms)throws Exception{var r=f.c().owner().call("PATCH",draftPath(f.draft()),terms,key(),true);ok(r);return new Flow(f.c(),f.offer(),data(r));}
 JsonNode proposal(Flow f)throws Exception{var d=f.draft();var r=f.c().owner().call("POST",space(f.offer())+"/proposals",Map.of("candidateRevisionId",d.path("revisionId").asText(),"expectedDraftVersion",d.path("rowVersion").asLong(),"expectedEpoch",d.path("stateEpoch").asLong(),"expectedPreviewHash",d.path("snapshotHash").asText()),key(),true);assertEquals(201,r.statusCode(),r.body());return data(r);}
 Map<String,Object> submitBody(JsonNode p){return new LinkedHashMap<>(Map.of("expectedCandidateRevisionId",p.path("revisionId").asText(),"expectedCandidateRowVersion",p.path("candidateRowVersion").asLong(),"expectedEpoch",p.path("stateEpoch").asLong(),"expectedPreviewHash",p.path("snapshotHash").asText(),"confirmAgreement",true,"expiresAt",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(2).toString()));}
 String pp(JsonNode p){return "/proposals/"+p.path("proposalId").asText();}
 JsonNode submit(Flow f,JsonNode p)throws Exception{var r=f.c().owner().call("POST",pp(p)+"/submit",submitBody(p),key(),true);ok(r);return data(r);}
 Map<String,Object> decision(JsonNode p){return new LinkedHashMap<>(Map.of("snapshotHash",p.path("snapshotHash").asText(),"expectedEpoch",p.path("stateEpoch").asLong(),"confirmAgreement",true));}
 JsonNode currentDraft(Flow f)throws Exception{var r=f.c().owner().call("GET",draftPath(f.draft()),null,null,false);ok(r);return data(r);}

 record Active(Flow flow,JsonNode agreement,long epoch) {}
 Active active()throws Exception{return active(complete(flow()));}
 Active active(Flow f)throws Exception{var p=submit(f,proposal(f));ok(f.c().developer().call("POST",pp(p)+"/accept",decision(p),key(),true));return current(new Active(f,data(f.c().owner().call("GET",space(f.offer())+"/agreement",null,null,false)),0));}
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

 Active changed()throws Exception{var a=active();approve(a,sendChange(a,changeDraft(a,request(a),200000,3)));return current(a);}
 Map<String,Object> deliveryBody(Active a,JsonNode previous,List<Object> corrections){var b=new LinkedHashMap<String,Object>();b.put("revisionId",a.agreement().path("revisionId").asText());b.put("expectedEpoch",a.epoch());b.put("previousDeliveryId",previous==null?null:previous.path("deliveryId").asText());b.put("releaseRef","synthetic-release-"+key());b.put("notes","합성 납품 검증: 최신 계약의 기능과 운영 안내를 제출합니다.");b.put("artifacts",List.of(Map.of("label","검수용 사이트·증빙","url","https://example.com/synthetic-review")));b.put("checks",a.agreement().path("contract").path("criteria").valueStream().map(c->Map.of("criterionId",c.path("id").asText(),"result","PASS","evidence","합성 검증: 개발자가 자체 확인한 증빙입니다.")).toList());b.put("corrections",corrections);return b;}
 String dp(JsonNode d){return "/deliveries/"+d.path("deliveryId").asText();}
 String ip(JsonNode i){return "/inspections/"+i.path("inspectionId").asText();}
 JsonNode delivery(Active a,JsonNode previous,List<Object> corrections)throws Exception{var x=a.flow().c().developer().call("POST",space(a.flow().offer())+"/deliveries",deliveryBody(current(a),previous,corrections),key(),true);assertEquals(201,x.statusCode(),x.body());return data(x);}
 Map<String,Object> proof(JsonNode d){return Map.of("revisionId",d.path("revisionId").asText(),"expectedEpoch",d.path("stateEpoch").asLong(),"expectedDeliveryHash",d.path("deliveryHash").asText());}
 JsonNode submitDelivery(Active a,JsonNode d)throws Exception{var x=a.flow().c().developer().call("POST",dp(d)+"/submit",proof(d),key(),true);ok(x);return data(x);}
 JsonNode review(Active a,JsonNode d)throws Exception{
  var confirmed=a.flow().c().owner().call("POST",dp(d)+"/access-confirmation",proof(d),key(),true);
  ok(confirmed);
  return reviewWithoutAccess(a,data(confirmed));
 }
 JsonNode reviewWithoutAccess(Active a,JsonNode d)throws Exception{var x=a.flow().c().developer().call("POST",dp(d)+"/request-review",proof(d),key(),true);assertEquals(201,x.statusCode(),x.body());return data(x);}
 JsonNode reviewing(Active a)throws Exception{return review(a,submitDelivery(a,delivery(a,null,List.of())));}
 Map<String,Object> guideBody(JsonNode i){return Map.of("expectedVersion",i.path("rowVersion").asLong(),"expectedEpoch",i.path("stateEpoch").asLong(),"revisionId",i.path("revisionId").asText(),"deliveryId",i.path("deliveryId").asText(),"expectedEvidenceEpoch",i.path("delivery").path("evidenceEpoch").asLong(),"allowAiUse",true,"consentVersion","review-guide-dev-v1");}
 long guide(Active a,JsonNode i)throws Exception{var x=a.flow().c().owner().call("POST",ip(i)+"/guides",guideBody(i),key(),true);assertEquals(202,x.statusCode(),x.body());return data(x).path("aiRunId").asLong();}
 JsonNode guideResult(Active a,long run,String status)throws Exception{
  String actual = "", code = "";
  for(int n=0;n<180;n++){
   var x=a.flow().c().owner().call("GET","/ai-runs/"+run,null,null,false);
   ok(x);
   var result=data(x);
   actual=result.path("status").asText();
   if(status.equals(actual))return result;
   code=result.path("error").path("code").asText();
   if("FAILED".equals(actual) || "STALE".equals(actual)) break;
   Thread.sleep(40);
  }
  throw new AssertionError("Expected guide "+status+", got "+actual+" ("+code+")");
 }
 Map<String,Object> observationBody(JsonNode i,String first){var list=new ArrayList<Object>();int index=0;for(var c:i.path("criteria")){String result=index++==0?first:"PASS";list.add(Map.of("criterionId",c.path("criterionId").asText(),"result",result,"actualResult",result.equals("FAIL")?"알림이 두 번 전송됩니다.":result.equals("BLOCKED")?"검수 계정 권한이 없어 확인이 어렵습니다.":"계약대로 동작했습니다.","evidenceArtifactIds",List.of(i.path("delivery").path("artifacts").get(0).path("artifactId").asText())));}return Map.of("expectedVersion",i.path("rowVersion").asLong(),"expectedEpoch",i.path("stateEpoch").asLong(),"observations",list);}
 JsonNode observe(Active a,JsonNode i,String first)throws Exception{var x=a.flow().c().owner().call("POST",ip(i)+"/observations",observationBody(i,first),key(),true);ok(x);return data(x);}
 Map<String,Object> acceptBody(JsonNode i){return Map.of("expectedVersion",i.path("rowVersion").asLong(),"expectedEpoch",i.path("stateEpoch").asLong(),"confirmAcceptance",true);}
 JsonNode corrections(Active a,JsonNode i)throws Exception{var x=a.flow().c().owner().call("POST",ip(i)+"/changes-request",Map.of("expectedVersion",i.path("rowVersion").asLong(),"expectedEpoch",i.path("stateEpoch").asLong(),"criterionIds",i.path("criteria").valueStream().filter(c->c.path("result").asText().equals("FAIL")).map(c->c.path("criterionId").asText()).toList(),"message","계약의 예상 결과대로 수정해 주세요."),key(),true);ok(x);return data(x);}
 List<Object> fixEntries(JsonNode i){return i.path("correctionRequests").valueStream().map(f->(Object)Map.of("criterionId",f.path("criterionId").asText(),"workRequestId",f.path("workRequestId").asText(),"correctionText","중복 알림 원인을 수정했습니다. 😀","verificationText","같은 예약에 알림이 한 번만 전송되는지 다시 확인했습니다.","evidenceArtifactIndex",0)).toList();}
 @Test
 @EnabledIfEnvironmentVariable(named="RUN_REVIEW_REAL_MODEL",matches="true")
 void realReviewGuideKeepsCriteriaAndDeliveryHistory() throws Exception {
    var basis = changed();
    var first = reviewing(basis);
    long oldRun = guide(basis, first);
    checkRealGuide(basis, first, oldRun);
    var requested = corrections(basis, observe(basis, first, "FAIL"));
    var second = review(basis, submitDelivery(basis, delivery(basis, requested.path("delivery"), fixEntries(requested))));
    assertEquals(first.path("revisionId"), second.path("revisionId"));
    assertNotEquals(first.path("deliveryId"), second.path("deliveryId"));
    assertTrue(guideResult(basis, oldRun, "STALE").path("result").isNull());
    checkRealGuide(basis, second, guide(basis, second));
    var history = data(basis.flow().c().owner().call("GET", ip(first), null, null, false));
    assertEquals("FAIL", history.path("criteria").get(0).path("result").asText());
    assertEquals(2, second.path("attemptNo").asInt());
    assertEquals("OPEN", data(basis.flow().c().owner().call("GET", ip(second), null, null, false)).path("status").asText());
    if ("true".equals(System.getenv("RUN_REVIEW_CHROME"))) {
        var chrome = new ProcessBuilder("node", "tests/change-live.mjs")
            .directory(Path.of("..", "frontend-vue").toFile()).redirectErrorStream(true).start();
        try {
            try (var input = chrome.getOutputStream()) {
                input.write(json.writeValueAsBytes(Map.of("javaOrigin", "http://127.0.0.1:" + port,
                    "loginId", basis.flow().c().owner().loginId, "password", "Synthetic-matching-password!",
                    "workspaceId", basis.flow().offer().path("workspaceId").asText(),
                    "inspectionId", second.path("inspectionId").asText())));
            }
            assertTrue(chrome.waitFor(60, TimeUnit.SECONDS), "Vue review timed out");
            var output = new String(chrome.getInputStream().readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
            assertEquals(0, chrome.exitValue(), output);
            assertTrue(output.contains("TEAM_REVIEW_CHROME_PASS"));
            System.out.println(output.strip());
        } finally {
            if (chrome.isAlive()) chrome.destroyForcibly();
        }
    }
 }

 private void checkRealGuide(Active basis, JsonNode inspection, long run) throws Exception {
    var job = guideResult(basis, run, "SUCCEEDED");
    var result = job.path("result");
    assertEquals("NOT_EXECUTED", result.path("execution_status").asText());
    assertEquals("NOT_DECIDED", result.path("overall_acceptance").asText());
    assertEquals(inspection.path("criteria").size(), result.path("guide_items").size());
    for (var guide : result.path("guide_items")) {
        var original = inspection.path("criteria").valueStream()
            .filter(criterion -> criterion.path("criterionId").equals(guide.path("criterion_id"))).findFirst().orElseThrow();
        assertEquals(original.path("expectedResult"), guide.path("expected_result"));
        assertFalse(guide.path("source_ids").isEmpty());
    }
    var saved = jdbc.queryForObject("SELECT result_json FROM ai_runs WHERE id=?", String.class, run);
    var envelope = json.readTree(saved);
    assertEquals(result, envelope.path("result"));
    assertEquals(inspection.path("deliveryId"), envelope.path("context_echo").path("delivery_id"));
    assertFalse(REQUESTS.containsKey(envelope.path("request_id").asText()));
    System.out.println("REVIEW_REAL_MODEL request_id=" + envelope.path("request_id").asText() + " persisted=true");
 }
 @Test void editedDraftSupersedesPrivateCopyBeforeSubmission() throws Exception {
  var a = changed();
  var first = delivery(a, null, List.of());
  var developer = a.flow().c().developer();
  var client = a.flow().c().owner();
  var path = space(a.flow().offer()) + "/deliveries";
  var edit = deliveryBody(current(a), null, List.of());
  edit.put("notes", "수정된 실행 안내");
  var saved = developer.call("POST", path, edit, key(), true);
  assertEquals(201, saved.statusCode(), saved.body());
  var latest = data(saved);
  var old = data(developer.call("GET", dp(first), null, null, false));
  assertFalse(old.path("basisCurrent").asBoolean(true));
  error(developer.call("POST", dp(first) + "/submit", proof(old), key(), true), 409, "STALE_REVISION");
  assertTrue(data(client.call("GET", path, null, null, false)).path("items").isEmpty());
  submitDelivery(a, latest);
  var shared = data(client.call("GET", path, null, null, false)).path("items");
  assertEquals(1, shared.size());
  assertEquals("수정된 실행 안내", shared.get(0).path("notes").asText());
  error(client.call("GET", dp(first), null, null, false), 404, "RESOURCE_NOT_FOUND");
 }

 @Test void onlyDeveloperCanReadAnUnsubmittedDelivery()throws Exception{
  var a=changed();var draft=delivery(a,null,List.of());var parties=a.flow().c();String history=space(a.flow().offer())+"/deliveries";
  ok(parties.developer().call("GET",dp(draft),null,null,false));
  error(parties.owner().call("GET",dp(draft),null,null,false),404,"RESOURCE_NOT_FOUND");
  var outsider=member();
  profile(outsider,false);
  error(outsider.call("GET",dp(draft),null,null,false),404,"RESOURCE_NOT_FOUND");
  error(outsider.call("GET",history,null,null,false),404,"RESOURCE_NOT_FOUND");
  var before=parties.owner().call("GET",history+"?limit=1",null,null,false);ok(before);
  assertTrue(data(before).path("items").isEmpty());
  var submitted=submitDelivery(a,draft);
  ok(parties.owner().call("GET",dp(submitted),null,null,false));
  var after=parties.owner().call("GET",history+"?limit=1",null,null,false);ok(after);
  assertEquals(submitted.path("deliveryId"),data(after).path("items").get(0).path("deliveryId"));
 }
 @Test void deliveryUsesLatestChangedContractAndDeveloperEvidenceDoesNotAutoPassClient()throws Exception{var a=changed();var i=reviewing(a);assertEquals(2,a.agreement().path("versionNo").asInt());assertEquals(a.agreement().path("revisionId"),i.path("revisionId"));assertEquals(3,i.path("criteria").size());assertTrue(i.path("criteria").valueStream().allMatch(c->c.path("result").asText().equals("UNCHECKED")&&c.path("developerResult").asText().equals("PASS")));error(a.flow().c().owner().call("POST",ip(i)+"/accept",acceptBody(i),key(),true),409,"INSPECTION_NOT_READY");}
 @Test void guideHasExactContractCriteriaCurrentDeliveryAndNoAutomaticVerdict()throws Exception{var a=changed();var i=reviewing(a);long run=guide(a,i);var r=guideResult(a,run,"SUCCEEDED");assertEquals("NOT_EXECUTED",r.path("result").path("execution_status").asText());assertEquals("NOT_DECIDED",r.path("result").path("overall_acceptance").asText());assertEquals("OPEN",data(a.flow().c().owner().call("GET",ip(i),null,null,false)).path("status").asText());String request=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,run);var q=json.readTree(REQUESTS.get(request));assertEquals(3210000,q.path("payload").path("agreement").path("total_amount_won").asLong());assertEquals(i.path("deliveryId").asText(),q.path("context").path("delivery_id").asText());var out=Path.of("target/delivery-contract-fixtures");Files.createDirectories(out);Files.write(out.resolve("REVIEW_GUIDE_request.json"),REQUESTS.get(request));Files.write(out.resolve("REVIEW_GUIDE_response.json"),RESPONSES.get(request));}
 @Test void malformedGuideCannotChangeExpectedResultCriterionOrAcceptance()throws Exception{for(String mode:List.of("BAD_EXPECTED","BAD_REQUIREMENT","MISSING","DUPLICATE","MISSING_CRITERION_SOURCE","AUTO_ACCEPT","AUTO_EXECUTE","BAD_CONTEXT","UNKNOWN_SOURCE")){var a=changed();var i=reviewing(a);MODES.put(i.path("deliveryId").asLong(),mode);assertEquals("AI_OUTPUT_INVALID",guideResult(a,guide(a,i),"FAILED").path("error").path("code").asText());}}
 @Test void failedOrSlowAiDoesNotStopManualContractInspection()throws Exception{for(String mode:List.of("FAIL","TIMEOUT")){var a=changed();var i=reviewing(a);MODES.put(i.path("deliveryId").asLong(),mode);var r=guideResult(a,guide(a,i),"FAILED");assertEquals(mode.equals("FAIL")?"MODEL_NOT_CONFIGURED":"MODEL_TIMEOUT",r.path("error").path("code").asText());assertFalse(r.toString().contains("private-provider-detail"));var observed=observe(a,i,"PASS");ok(a.flow().c().owner().call("POST",ip(i)+"/accept",acceptBody(observed),key(),true));}}
 @Test
 void correctionRedeliveryReinspectionKeepSameContractAndMoney() throws Exception {
    var a = changed();
    var owner = a.flow().c().owner();
    var developer = a.flow().c().developer();
    var outsider = member();
    var first = reviewing(a);
    assertInspectionNotice(owner, developer, outsider, "INSPECTION_REQUESTED", first);
    var failed = observe(a, first, "FAIL");
    var requested = corrections(a, failed);
    assertInspectionNotice(developer, owner, outsider, "INSPECTION_CORRECTIONS_REQUESTED", requested);
    long correctionId = requested.path("correctionRequestIds").get(0).asLong();
    String statusById = "SELECT status FROM work_requests WHERE id=?";
    assertEquals("CHANGES_REQUESTED", requested.path("status").asText());
    assertEquals("WAITING", jdbc.queryForObject(statusById, String.class, correctionId));

    var draft = delivery(a, requested.path("delivery"), fixEntries(requested));
    assertEquals("WAITING", jdbc.queryForObject(statusById, String.class, correctionId));
    var redelivery = submitDelivery(a, draft);
    assertEquals("AWAITING_CHECK", jdbc.queryForObject(statusById, String.class, correctionId));

    var next = review(a, redelivery);
    assertInspectionNotice(owner, developer, outsider, "INSPECTION_REQUESTED", next);
    assertEquals(2, next.path("attemptNo").asInt());
    assertEquals(first.path("revisionId"), next.path("revisionId"));
    assertTrue(next.path("criteria").valueStream().allMatch(c -> c.path("result").asText().equals("UNCHECKED")));
    assertEquals(1, next.path("delivery").path("corrections").size());
    var passed = observe(a, next, "PASS");
    assertEquals("AWAITING_CHECK", jdbc.queryForObject(statusById, String.class, correctionId));

    String acceptKey = key();
    var accepted = owner.call("POST", ip(next) + "/accept", acceptBody(passed), acceptKey, true);
    ok(accepted);
    var replay = owner.call("POST", ip(next) + "/accept", acceptBody(passed), acceptKey, true);
    ok(replay);
    assertEquals(data(accepted), data(replay));
    assertInspectionNotice(developer, owner, outsider, "INSPECTION_ACCEPTED", data(accepted));
    assertEquals("ACCEPTED", data(accepted).path("status").asText());
    assertEquals("REVIEW_ACCEPTED", data(owner.call("GET", space(a.flow().offer()), null, null, false)).path("phase").asText());
    assertEquals(a.agreement(), data(owner.call("GET", space(a.flow().offer()) + "/agreement", null, null, false)));
    assertEquals("DONE", jdbc.queryForObject(statusById, String.class, correctionId));
 }
 private void assertInspectionNotice(Browser recipient, Browser sender, Browser outsider, String type, JsonNode inspection) throws Exception {
    String event = type + ":" + inspection.path("inspectionId").asText();
    assertWorkspaceNotice(recipient, sender, outsider, event, inspection.path("workspaceId"));
 }
 private void assertWorkspaceNotice(Browser recipient, Browser sender, Browser outsider, String event, JsonNode workspace) throws Exception {
    var received = inspectionNotices(recipient, event);
    assertEquals(1, received.size());
    assertEquals("WORKSPACE", received.getFirst().path("targetKind").asText());
    assertEquals(workspace, received.getFirst().path("targetId"));
    assertTrue(inspectionNotices(sender, event).isEmpty());
    assertTrue(inspectionNotices(outsider, event).isEmpty());
 }
 private List<JsonNode> inspectionNotices(Browser browser, String event) throws Exception {
    var response = browser.call("GET", "/notifications", null, null, false);
    ok(response);
    return data(response).path("items").valueStream().filter(item -> event.equals(item.path("eventKey").asText())).toList();
 }
 @Test void redeliveryAiGuideUsesFinalAgreedCriteriaAndActualCorrectionHistory()throws Exception{var a=changed();var requested=corrections(a,observe(a,reviewing(a),"FAIL"));var next=review(a,submitDelivery(a,delivery(a,requested.path("delivery"),fixEntries(requested))));long run=guide(a,next);guideResult(a,run,"SUCCEEDED");String request=jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=?",String.class,run);var q=json.readTree(REQUESTS.get(request));assertEquals(requested.path("deliveryId").asText(),q.path("payload").path("delivery").path("previous_delivery_id").asText());assertEquals("알림이 두 번 전송됩니다.",q.path("payload").path("delivery").path("corrections").get(0).path("observed_problem").asText());assertEquals(a.agreement().path("snapshotHash").asText(),q.path("context").path("scope_hash").asText());var out=Path.of("target/delivery-contract-fixtures");Files.createDirectories(out);Files.write(out.resolve("REVIEW_GUIDE_redelivery_request.json"),REQUESTS.get(request));Files.write(out.resolve("REVIEW_GUIDE_redelivery_response.json"),RESPONSES.get(request));}
 @Test void multipleCorrectionRoundsHaveNoAutomaticExtraFee()throws Exception{var a=changed();var one=corrections(a,observe(a,reviewing(a),"FAIL"));var two=review(a,submitDelivery(a,delivery(a,one.path("delivery"),fixEntries(one))));var twoFailed=corrections(a,observe(a,two,"FAIL"));var three=review(a,submitDelivery(a,delivery(a,twoFailed.path("delivery"),fixEntries(twoFailed))));var passed=observe(a,three,"PASS");ok(a.flow().c().owner().call("POST",ip(three)+"/accept",acceptBody(passed),key(),true));assertEquals(a.agreement(),data(a.flow().c().owner().call("GET",space(a.flow().offer())+"/agreement",null,null,false)));assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM work_requests WHERE workspace_id=? AND origin_inspection_id IS NOT NULL AND status<>'DONE'",Integer.class,a.flow().offer().path("workspaceId").asLong()));}
 @Test void cannotTurnInspectionCorrectionIntoPricedChangeOrCancelItsHistory()throws Exception{var a=changed();var i=corrections(a,observe(a,reviewing(a),"FAIL"));var id=i.path("correctionRequestIds").get(0).asText();var wr=data(a.flow().c().owner().call("GET","/work-requests/"+id,null,null,false));error(a.flow().c().owner().call("POST","/work-requests/"+id+"/cancel",Map.of("expectedVersion",wr.path("rowVersion").asLong()),key(),true),409,"STATE_CONFLICT");error(a.flow().c().developer().call("POST","/work-requests/"+id+"/change-drafts",draftBody(current(a),wr,100000,1),key(),true),409,"STATE_CONFLICT");}
 @Test void blockedCriterionCanReceiveInstructionsAndThenBeManuallyChecked() throws Exception {
    var active = changed();
    var owner = active.flow().c().owner();
    var developer = active.flow().c().developer();
    var outsider = member();
    var inspection = observe(active, reviewing(active), "BLOCKED");
    String helpPath = ip(inspection) + "/help-requests";
    var requestBody = Map.of(
            "expectedVersion", inspection.path("rowVersion").asLong(),
            "expectedEpoch", inspection.path("stateEpoch").asLong(),
            "criterionIds", List.of(inspection.path("criteria").get(0).path("criterionId").asText()));
    String requestKey = key();
    var created = owner.call("POST", helpPath, requestBody, requestKey, true);
    assertEquals(201, created.statusCode(), created.body());
    var help = data(created);
    assertEquals(help, data(owner.call("POST", helpPath, requestBody, requestKey, true)));
    String helpId = help.path("helpRequestId").asText();
    String eventReference = inspection.path("inspectionId").asText() + ":" + helpId;
    var workspace = inspection.path("workspaceId");
    assertWorkspaceNotice(developer, owner, outsider, "INSPECTION_HELP_REQUESTED:" + eventReference, workspace);

    String replyPath = "/inspection-help/" + helpId + "/responses";
    var replyBody = Map.of(
            "expectedVersion", help.path("rowVersion").asLong(),
            "expectedInspectionVersion", help.path("inspectionVersion").asLong(),
            "expectedEpoch", help.path("stateEpoch").asLong(),
            "instructions", "검수용 계정에서 메뉴 관리 화면을 열고 확인해 주세요.",
            "evidenceText", "합성 증빙과 실행 결과 안내");
    String replyKey = key();
    var reply = developer.call("POST", replyPath, replyBody, replyKey, true);
    ok(reply);
    var answered = data(reply);
    assertEquals(answered, data(developer.call("POST", replyPath, replyBody, replyKey, true)));
    assertEquals("ANSWERED", answered.path("status").asText());
    String replyId = answered.path("responses").get(0).path("responseId").asText();
    assertWorkspaceNotice(owner, developer, outsider, "INSPECTION_HELP_REPLIED:" + eventReference + ":" + replyId, workspace);

    var now = data(owner.call("GET", ip(inspection), null, null, false));
    assertEquals(1, now.path("delivery").path("evidenceEpoch").asInt());
    assertEquals("BLOCKED", now.path("criteria").get(0).path("result").asText());
    var passed = observe(active, now, "PASS");
    ok(owner.call("POST", ip(inspection) + "/accept", acceptBody(passed), key(), true));
 }
 @Test void lateHelpReplyCannotApplyAfterClientsObservationChanged()throws Exception{var a=changed();var i=observe(a,reviewing(a),"BLOCKED");var h=a.flow().c().owner().call("POST",ip(i)+"/help-requests",Map.of("expectedVersion",i.path("rowVersion").asLong(),"expectedEpoch",i.path("stateEpoch").asLong(),"criterionIds",List.of(i.path("criteria").get(0).path("criterionId").asText())),key(),true);assertEquals(201,h.statusCode(),h.body());var help=data(h);var now=data(a.flow().c().owner().call("GET",ip(i),null,null,false));var passed=observe(a,now,"PASS");error(a.flow().c().developer().call("POST","/inspection-help/"+help.path("helpRequestId").asText()+"/responses",Map.of("expectedVersion",help.path("rowVersion").asLong(),"expectedInspectionVersion",passed.path("rowVersion").asLong(),"expectedEpoch",passed.path("stateEpoch").asLong(),"instructions","늦은 안내","evidenceText","증빙"),key(),true),409,"STALE_REVISION");}
 @Test void changedObservationsInvalidateGuideAndLateProviderResult()throws Exception{var a=changed();var i=reviewing(a);MODES.put(i.path("deliveryId").asLong(),"BLOCK");long run=guide(a,i);assertTrue(entered.await(4,TimeUnit.SECONDS));observe(a,i,"FAIL");release.countDown();assertTrue(guideResult(a,run,"STALE").path("result").isNull());}
 @Test void oldDeliveryAndInspectionCannotBeUsedAfterRedelivery()throws Exception{var a=changed();var first=reviewing(a);long old=guide(a,first);guideResult(a,old,"SUCCEEDED");var requested=corrections(a,observe(a,first,"FAIL"));var fresh=review(a,submitDelivery(a,delivery(a,requested.path("delivery"),fixEntries(requested))));assertFalse(data(a.flow().c().owner().call("GET",ip(first),null,null,false)).path("basisCurrent").asBoolean());error(a.flow().c().owner().call("POST",ip(first)+"/observations",observationBody(first,"PASS"),key(),true),409,"STALE_REVISION");guideResult(a,old,"STALE");assertTrue(fresh.path("basisCurrent").asBoolean());}
 @Test void newChangedContractRequiresFreshDeliveryAndCriteria()throws Exception{var a=changed();var old=corrections(a,observe(a,reviewing(a),"FAIL"));var current=current(a);var request=request(current);approve(current,sendChange(current,changeDraft(current,request,50000,2)));var newer=current(a);assertFalse(data(a.flow().c().owner().call("GET",ip(old),null,null,false)).path("basisCurrent").asBoolean());error(a.flow().c().developer().call("POST",space(a.flow().offer())+"/deliveries",deliveryBody(a,old.path("delivery"),fixEntries(old)),key(),true),409,"STALE_REVISION");var latest=reviewing(newer);assertEquals(newer.agreement().path("revisionId"),latest.path("revisionId"));assertEquals(4,latest.path("criteria").size());}
 @Test void confirmedAgreementHistoryIncludesOnlyItsSubmittedDeliveriesAndInspections() throws Exception {
  var a=changed();
  var client=a.flow().c().owner();
  var developer=a.flow().c().developer();
  String workspace=space(a.flow().offer());
  String revision=a.agreement().path("revisionId").asText();
  String deliveries=workspace+"/deliveries?revisionId="+revision;
  String inspections=workspace+"/inspections?revisionId="+revision;
  var firstDraft=delivery(a,null,List.of());
  assertEquals(0,data(developer.call("GET",deliveries,null,null,false)).path("items").size());
  assertEquals(1,data(developer.call("GET",workspace+"/deliveries",null,null,false)).path("items").size());
  var first=review(a,submitDelivery(a,firstDraft));
  var fix=corrections(a,observe(a,first,"FAIL"));
  var second=review(a,submitDelivery(a,delivery(a,fix.path("delivery"),fixEntries(fix))));
  corrections(a,observe(a,second,"FAIL"));
  var prior=current(a);
  var change=changeDraft(prior,request(prior),50000,2);
  String unconfirmed=change.path("revisionId").asText();
  for(String resource:List.of("deliveries","inspections")) {
   error(client.call("GET",workspace+"/"+resource+"?revisionId="+unconfirmed,null,null,false),404,"RESOURCE_NOT_FOUND");
  }
  approve(prior,sendChange(prior,change));
  var latest=current(a);
  var latestInspection=reviewing(latest);
  String latestRevision=latest.agreement().path("revisionId").asText();
  for(var participant:List.of(client,developer)) {
   var firstPage=data(participant.call("GET",deliveries+"&limit=1",null,null,false));
   assertEquals(1,firstPage.path("items").size());
   assertEquals(second.path("deliveryId"),firstPage.path("items").get(0).path("deliveryId"));
   var secondPage=data(participant.call("GET",deliveries+"&limit=1&cursor="+firstPage.path("nextCursor").asText(),null,null,false));
   assertEquals(first.path("deliveryId"),secondPage.path("items").get(0).path("deliveryId"));
   assertTrue(secondPage.path("nextCursor").isNull());
   var reviewPage=data(participant.call("GET",inspections+"&limit=1",null,null,false));
   assertEquals(second.path("inspectionId"),reviewPage.path("items").get(0).path("inspectionId"));
   var previousReview=data(participant.call("GET",inspections+"&limit=1&cursor="+reviewPage.path("nextCursor").asText(),null,null,false));
   assertEquals(first.path("inspectionId"),previousReview.path("items").get(0).path("inspectionId"));
   assertTrue(previousReview.path("nextCursor").isNull());
   assertEquals(latestInspection.path("deliveryId"),data(participant.call("GET",workspace+"/deliveries?revisionId="+latestRevision,null,null,false)).path("items").get(0).path("deliveryId"));
   var latestPage=data(participant.call("GET",workspace+"/inspections?revisionId="+latestRevision,null,null,false));
   assertEquals(1,latestPage.path("items").size());
   assertEquals(latestInspection.path("inspectionId"),latestPage.path("items").get(0).path("inspectionId"));
  }
  var other=active();
  String foreignRevision=other.agreement().path("revisionId").asText();
  for(String resource:List.of("deliveries","inspections")) {
   error(client.call("GET",workspace+"/"+resource+"?revisionId="+foreignRevision,null,null,false),404,"RESOURCE_NOT_FOUND");
   error(member().call("GET",workspace+"/"+resource+"?revisionId="+revision,null,null,false),404,"RESOURCE_NOT_FOUND");
  }
 }
 private Map<String,Object> deliveryWithCheckDetails(Active a,JsonNode previous,List<Object> corrections,String label,List<Integer> indices) throws Exception {
  var current=current(a);
  var body=deliveryBody(current,previous,corrections);
  body.put("artifacts",List.of(Map.of("label","납품 안내","url","https://example.test/site"),
          Map.of("label",label,"url",label.equals("최초 캡처")?"https://example.test/evidence/first":"https://example.test/evidence/next")));
  body.put("checks",current.agreement().path("contract").path("criteria").valueStream().map(c->Map.of(
      "criterionId",c.path("id").asText(),"result","PASS","evidence","관찰 결과: 화면이 정상 표시되었습니다.",
      "verification",Map.of("testEnvironment","Chrome 합성 시험","testInput",label,"evidenceArtifactIndices",indices))).toList());
  return body;
 }
 @Test void criterionEvidenceIsBoundToEachDeliveryAndVisibleDuringReinspection() throws Exception {
  var a=changed();
  var client=a.flow().c().owner();
  var developer=a.flow().c().developer();
  String path=space(a.flow().offer())+"/deliveries";
  error(developer.call("POST",path,deliveryWithCheckDetails(a,null,List.of(),"최초 캡처",List.of(2)),key(),true),400,"VALIDATION_FAILED");
  error(developer.call("POST",path,deliveryWithCheckDetails(a,null,List.of(),"최초 캡처",List.of(1,1)),key(),true),400,"VALIDATION_FAILED");
  var body=deliveryWithCheckDetails(a,null,List.of(),"최초 캡처",List.of(1));
  String command=key();
  var response=developer.call("POST",path,body,command,true);
  assertEquals(201,response.statusCode(),response.body());
  var draft=data(response);
  assertEquals(draft,data(developer.call("POST",path,body,command,true)));
  error(client.call("GET",dp(draft),null,null,false),404,"RESOURCE_NOT_FOUND");
  var original=submitDelivery(a,draft);
  var stored=data(client.call("GET",dp(original),null,null,false));
  assertEquals(original.path("deliveryHash"),stored.path("deliveryHash"));
  var first=stored.path("checks").get(0);
  String firstArtifact=stored.path("artifacts").get(1).path("artifactId").asText();
  assertEquals("Chrome 합성 시험",first.path("verification").path("testEnvironment").asText());
  assertEquals("최초 캡처",first.path("verification").path("testInput").asText());
  assertEquals(firstArtifact,first.path("verification").path("evidenceArtifactIds").get(0).asText());
  assertEquals("관찰 결과: 화면이 정상 표시되었습니다.",first.path("evidence").asText());
  var initial=review(a,original);
  assertEquals(first.path("verification"),initial.path("delivery").path("checks").get(0).path("verification"));
  var fixed=corrections(a,observe(a,initial,"FAIL"));
  var replacement=developer.call("POST",path,deliveryWithCheckDetails(a,fixed.path("delivery"),fixEntries(fixed),"재납품 캡처",List.of(1)),key(),true);
  assertEquals(201,replacement.statusCode(),replacement.body());
  var next=review(a,submitDelivery(a,data(replacement)));
  var newVerification=next.path("delivery").path("checks").get(0).path("verification");
  assertEquals("재납품 캡처",newVerification.path("testInput").asText());
  assertNotEquals(firstArtifact,newVerification.path("evidenceArtifactIds").get(0).asText());
  assertEquals(next.path("delivery").path("artifacts").get(1).path("artifactId"),newVerification.path("evidenceArtifactIds").get(0));
  var previous=data(client.call("GET",dp(original),null,null,false));
  assertEquals(first.path("verification"),previous.path("checks").get(0).path("verification"));
  assertEquals(original.path("deliveryHash"),previous.path("deliveryHash"));
  assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update(
      "UPDATE audit_events SET details_json=JSON_OBJECT() WHERE target_kind='DELIVERY' AND event_type='DELIVERY_DRAFT_CREATED' AND target_id=?",
      original.path("deliveryId").asLong()));
 }
 @Test void submittedDeliveryAndClientObservationsAreImmutableInDatabase()throws Exception{var a=changed();var i=observe(a,reviewing(a),"FAIL");assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("UPDATE deliveries SET notes='changed' WHERE id=?",i.path("deliveryId").asLong()));assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("UPDATE deliveries SET basis_hash=? WHERE id=?","0".repeat(64),i.path("deliveryId").asLong()));assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("UPDATE developer_checks SET evidence='changed' WHERE delivery_id=?",i.path("deliveryId").asLong()));assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("UPDATE inspection_results SET actual_result='changed' WHERE inspection_id=?",i.path("inspectionId").asLong()));}
 @Test void wrongRoleWrongCriterionAndCrossDeliveryEvidenceCannotCreatePartialResults()throws Exception{var a=changed();var i=reviewing(a);error(a.flow().c().developer().call("POST",ip(i)+"/observations",observationBody(i,"PASS"),key(),true),403,"ACTION_NOT_ALLOWED");error(member().call("GET",ip(i),null,null,false),404,"RESOURCE_NOT_FOUND");var bad=new LinkedHashMap<String,Object>(observationBody(i,"PASS"));bad.put("observations",List.of(Map.of("criterionId","99999999","result","PASS","actualResult","성공","evidenceArtifactIds",List.of())));error(a.flow().c().owner().call("POST",ip(i)+"/observations",bad,key(),true),400,"VALIDATION_FAILED");assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM inspection_results WHERE inspection_id=?",Integer.class,i.path("inspectionId").asLong()));}
 @Test void missingCorrectionOrWrongWorkRequestCannotBeRedelivered()throws Exception{var a=changed();var i=corrections(a,observe(a,reviewing(a),"FAIL"));error(a.flow().c().developer().call("POST",space(a.flow().offer())+"/deliveries",deliveryBody(current(a),i.path("delivery"),List.of()),key(),true),400,"VALIDATION_FAILED");var list=new ArrayList<Object>(fixEntries(i));var wrong=new LinkedHashMap<String,Object>((Map<String,Object>)list.get(0));wrong.put("workRequestId","99999999");error(a.flow().c().developer().call("POST",space(a.flow().offer())+"/deliveries",deliveryBody(current(a),i.path("delivery"),List.of(wrong)),key(),true),400,"VALIDATION_FAILED");}
 @Test void duplicateSubmitObservationAndAcceptSaveOnce()throws Exception{var a=changed();var d=delivery(a,null,List.of());String k=key();var r=a.flow().c().developer().call("POST",dp(d)+"/submit",proof(d),k,true);ok(r);assertEquals(data(r),data(a.flow().c().developer().call("POST",dp(d)+"/submit",proof(d),k,true)));var i=review(a,data(r));k=key();var body=observationBody(i,"PASS");var o=a.flow().c().owner().call("POST",ip(i)+"/observations",body,k,true);ok(o);assertEquals(data(o),data(a.flow().c().owner().call("POST",ip(i)+"/observations",body,k,true)));k=key();var accepted=a.flow().c().owner().call("POST",ip(i)+"/accept",acceptBody(data(o)),k,true);ok(accepted);assertEquals(data(accepted),data(a.flow().c().owner().call("POST",ip(i)+"/accept",acceptBody(data(o)),k,true)));}
 @Test void staleVersionAndConcurrentObservationOnlySaveOneBatch()throws Exception{var a=changed();var i=reviewing(a);var pool=Executors.newFixedThreadPool(2);try{var x=pool.submit(()->a.flow().c().owner().call("POST",ip(i)+"/observations",observationBody(i,"PASS"),key(),true));var y=pool.submit(()->a.flow().c().owner().call("POST",ip(i)+"/observations",observationBody(i,"PASS"),key(),true));var codes=List.of(x.get().statusCode(),y.get().statusCode());assertTrue(codes.contains(200)&&codes.contains(409));assertEquals(3,jdbc.queryForObject("SELECT COUNT(*) FROM inspection_results WHERE inspection_id=?",Integer.class,i.path("inspectionId").asLong()));}finally{pool.shutdownNow();}}
 @Test void deadlinesUseContractReviewAndRecheckDaysAndNeverAutoAccept() throws Exception {
    var a = changed();
    var first = reviewing(a);
    assertReviewTiming(first, "SUBMISSION", first.path("delivery").path("submittedAt").asText(), 3, false);
    jdbc.update("UPDATE workspaces SET review_deadline_at=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 DAY) WHERE id=?",
        a.flow().offer().path("workspaceId").asLong());
    assertEquals("OPEN", data(a.flow().c().owner().call("GET", ip(first), null, null, false)).path("status").asText());
    var corrected = corrections(a, observe(a, first, "FAIL"));
    var next = review(a, submitDelivery(a, delivery(a, corrected.path("delivery"), fixEntries(corrected))));
    assertReviewTiming(next, "SUBMISSION", next.path("delivery").path("submittedAt").asText(), 2, true);
 }
 @Test void incompleteDeveloperChecksLeaveTheDeliverySubmittedWithoutOpeningInspection() throws Exception {
    var a = changed();
    var body = deliveryBody(a, null, List.of());
    var checks = a.agreement().path("contract").path("criteria").valueStream()
            .map(criterion -> Map.of("criterionId", criterion.path("id").asText(), "result", "NOT_RUN", "evidence", "확인 대기")).toList();
    body.put("checks", checks);
    var developer = a.flow().c().developer();
    var created = developer.call("POST", space(a.flow().offer()) + "/deliveries", body, key(), true);
    assertEquals(201, created.statusCode(), created.body());
    var delivery = submitDelivery(a, data(created));
    error(developer.call("POST", dp(delivery) + "/request-review", proof(delivery), key(), true), 409, "REVIEW_NOT_READY");
    assertEquals("SUBMITTED", data(developer.call("GET", dp(delivery), null, null, false)).path("status").asText());
    assertEquals(0, jdbc.queryForObject("SELECT COUNT(*) FROM inspections WHERE delivery_id=?", Integer.class,
            delivery.path("deliveryId").asLong()));
 }
 @Test void reviewTimingWaitsForAccessConfirmationThenMatchesForBothParties() throws Exception {
    var flow = flow();
    var input = supplementBody(flow);
    input.put("reviewStartRule", "ACCESS_CONFIRMED");
    var a = active(complete(flow, input));
    var requested = reviewWithoutAccess(a,submitDelivery(a,delivery(a,null,List.of())));
    assertEquals("ACCESS_CONFIRMED", requested.at("/reviewTiming/startRule").asText());
    assertEquals(3, requested.at("/reviewTiming/durationDays").asInt());
    assertTrue(requested.at("/reviewTiming/startsAt").isNull());
    assertTrue(requested.path("reviewDeadlineAt").isNull());
    var passed = observe(a, requested, "PASS");
    var owner = a.flow().c().owner();
    error(owner.call("POST", ip(passed) + "/accept", acceptBody(passed), key(), true), 409, "INSPECTION_NOT_READY");
    var delivery = passed.path("delivery");
    var confirmed = a.flow().c().owner().call("POST", dp(delivery)+"/access-confirmation", proof(delivery), key(), true);
    ok(confirmed);
    var expectedStart = data(confirmed).path("accessConfirmedAt").asText();
    var client = data(a.flow().c().owner().call("GET", ip(requested), null, null, false));
    var developer = data(a.flow().c().developer().call("GET", ip(requested), null, null, false));
    assertReviewTiming(client, "ACCESS_CONFIRMED", expectedStart, 3, false);
    assertEquals(client.path("reviewTiming"), developer.path("reviewTiming"));
    assertEquals(client.path("reviewDeadlineAt"), developer.path("reviewDeadlineAt"));
 }
 @Test void explicitReviewDateStartsAtMidnightInSeoul() throws Exception {
    var flow = flow();
    var input = supplementBody(flow);
    var seoul = java.time.ZoneId.of("Asia/Seoul");
    var date = java.time.LocalDate.now(seoul).plusDays(2);
    input.put("reviewStartRule", "EXPLICIT_DATE");
    input.put("explicitReviewDate", date.toString());
    var a = active(complete(flow, input));
    assertReviewTiming(reviewing(a), "EXPLICIT_DATE", date.atStartOfDay(seoul).toOffsetDateTime().toString(), 3, false);
 }
 private void assertReviewTiming(JsonNode inspection, String rule, String start, int days, boolean recheck) {
    var timing = inspection.path("reviewTiming");
    assertEquals(rule, timing.path("startRule").asText());
    assertEquals(days, timing.path("durationDays").asInt());
    assertEquals(recheck, timing.path("recheck").asBoolean());
    var startsAt = java.time.OffsetDateTime.parse(start).toInstant();
    assertEquals(startsAt, java.time.OffsetDateTime.parse(timing.path("startsAt").asText()).toInstant());
    assertEquals(startsAt.plus(java.time.Duration.ofDays(days)),
        java.time.OffsetDateTime.parse(inspection.path("reviewDeadlineAt").asText()).toInstant());
 }
 @Test void safeLinksAndCompleteDeveloperChecksAreRequired()throws Exception{var a=changed();var bad=deliveryBody(a,null,List.of());bad.put("artifacts",List.of(Map.of("label","잘못된 링크","url","javascript:alert(1)")));error(a.flow().c().developer().call("POST",space(a.flow().offer())+"/deliveries",bad,key(),true),400,"VALIDATION_FAILED");bad=deliveryBody(a,null,List.of());bad.put("checks",List.of());error(a.flow().c().developer().call("POST",space(a.flow().offer())+"/deliveries",bad,key(),true),400,"VALIDATION_FAILED");}
 @Test void guideConsentIsPrivateAndRevocationMakesResultUnavailable()throws Exception{var a=changed();var i=reviewing(a);long run=guide(a,i);guideResult(a,run,"SUCCEEDED");ok(a.flow().c().developer().call("GET","/ai-runs/"+run,null,null,false));error(a.flow().c().developer().call("DELETE","/ai-runs/"+run+"/consent",null,key(),true),403,"ACTION_NOT_ALLOWED");ok(a.flow().c().owner().call("DELETE","/ai-runs/"+run+"/consent",null,key(),true));assertTrue(guideResult(a,run,"STALE").path("result").isNull());}
 @Test void redeliveryCanBeReplacedBeforeReviewWithoutLosingRequiredCorrections()throws Exception{var a=changed();var corrected=corrections(a,observe(a,reviewing(a),"FAIL"));var d=submitDelivery(a,delivery(a,corrected.path("delivery"),fixEntries(corrected)));var replacement=delivery(a,d,fixEntries(corrected));var latest=review(a,submitDelivery(a,replacement));assertEquals(1,latest.path("delivery").path("corrections").size());assertEquals(2,java.time.Duration.between(java.time.OffsetDateTime.parse(latest.path("delivery").path("submittedAt").asText()),java.time.OffsetDateTime.parse(latest.path("reviewDeadlineAt").asText())).toDays());}
 @Test void csrfAndWrongRevisionProofDoNotPublishDelivery()throws Exception{var a=changed();var d=delivery(a,null,List.of());error(a.flow().c().developer().call("POST",dp(d)+"/submit",proof(d),key(),false),403,"CSRF_INVALID");var wrong=new LinkedHashMap<String,Object>(proof(d));wrong.put("revisionId","99999999");error(a.flow().c().developer().call("POST",dp(d)+"/submit",wrong,key(),true),409,"STALE_REVISION");var stillDraft=a.flow().c().developer().call("GET",dp(d),null,null,false);ok(stillDraft);assertEquals("DRAFT",data(stillDraft).path("status").asText());error(a.flow().c().owner().call("GET",dp(d),null,null,false),404,"RESOURCE_NOT_FOUND");}
 @Test void acceptedInspectionAndOldHelpCannotBeMutated()throws Exception{var a=changed();var i=observe(a,reviewing(a),"PASS");ok(a.flow().c().owner().call("POST",ip(i)+"/accept",acceptBody(i),key(),true));error(a.flow().c().owner().call("POST",ip(i)+"/observations",observationBody(i,"FAIL"),key(),true),409,"STALE_REVISION");error(a.flow().c().developer().call("POST",space(a.flow().offer())+"/deliveries",deliveryBody(current(a),i.path("delivery"),List.of()),key(),true),409,"STATE_CONFLICT");}
 @Test void historicalInspectionDeadlineStaysWithItsOwnDeliveryAfterReinspection()throws Exception{var a=changed();var first=reviewing(a);var original=first.path("reviewDeadlineAt");var corrected=corrections(a,observe(a,first,"FAIL"));var next=review(a,submitDelivery(a,delivery(a,corrected.path("delivery"),fixEntries(corrected))));assertNotEquals(original,next.path("reviewDeadlineAt"));assertEquals(original,data(a.flow().c().owner().call("GET",ip(first),null,null,false)).path("reviewDeadlineAt"));var history=data(a.flow().c().owner().call("GET",space(a.flow().offer())+"/inspections",null,null,false));assertEquals(original,history.path("items").get(1).path("reviewDeadlineAt"));}
 @AfterAll static void stop(){AI.stop(0);}
}
