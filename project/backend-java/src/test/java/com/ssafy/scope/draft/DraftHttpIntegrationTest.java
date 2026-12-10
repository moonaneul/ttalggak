package com.ssafy.scope.draft;

import com.ssafy.scope.auth.SessionActor;
import com.ssafy.scope.common.ApiException;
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
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_DRAFT_INTEGRATION",matches="true")
class DraftHttpIntegrationTest {
    @Value("${local.server.port}") int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired JsonMapper json;
    @Autowired DraftService drafts;
    @Autowired ConsultationInputBuilder builder;
    @Autowired DraftHash hashes;
    @Autowired TransactionTemplate transaction;
    static final String PASSWORD="Synthetic-draft-password-2026!";
    @BeforeEach void isolated(){assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));}
    @AfterEach void clearActor(){SecurityContextHolder.clearContext();}
    class Browser {
        final HttpClient http=HttpClient.newBuilder().cookieHandler(new CookieManager(null,CookiePolicy.ACCEPT_ALL)).build();
        String csrf;long member;
        HttpResponse<String> send(String method,String path,Object input,String key,String version,boolean token)throws Exception{
            var b=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1"+path)).timeout(java.time.Duration.ofSeconds(30)).header("Content-Type","application/json");
            if(token&&csrf!=null)b.header("X-CSRF-TOKEN",csrf);if(key!=null)b.header("Idempotency-Key",key);if(version!=null)b.header("If-Match",version);
            return http.send(b.method(method,input==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(input))).build(),HttpResponse.BodyHandlers.ofString());
        }
        void csrf()throws Exception{csrf=data(send("GET","/csrf",null,null,null,false)).path("token").asText();}
    }
    Browser member()throws Exception{
        var b=new Browser();b.csrf();String name="d_"+UUID.randomUUID().toString().replace("-","").substring(0,12);
        var r=b.send("POST","/members",Map.of("loginId",name,"nickname",name,"password",PASSWORD,"termsVersion","dev-v1","privacyVersion","dev-v1"),null,null,true);ok(r);b.member=data(r).path("memberId").asLong();
        ok(b.send("POST","/sessions",Map.of("loginId",name,"password",PASSWORD),null,null,true));b.csrf();return b;
    }
    JsonNode data(HttpResponse<String> r){return json.readTree(r.body()).path("data");}
    void ok(HttpResponse<String> r){assertEquals(200,r.statusCode(),r.body());}
    void error(HttpResponse<String> r,int status,String code){assertEquals(status,r.statusCode(),r.body());assertEquals(code,json.readTree(r.body()).path("error").path("code").asText());}
    String key(){return UUID.randomUUID().toString();}
    String path(String id){return "/drafts/"+id;}
    Map<String,Object> item(String title,String kind,String state){return new LinkedHashMap<>(Map.of("kind",kind,"audience","CUSTOMER","title",title,"text",state.equals("KNOWN")?title+" 기능":"","state",state));}
    Map<String,Object> input(){var x=new LinkedHashMap<String,Object>();x.put("title","레스토랑 🌿 메뉴·예약");x.put("brief","손님이 메뉴를 보고 예약하는 웹사이트가 필요합니다 😀");x.put("items",List.of(item("메뉴 소개","FEATURE","KNOWN")));x.put("budgetMode","NEGOTIABLE");x.put("budgetAmountWon",null);x.put("deadlineMode","NEGOTIABLE");x.put("desiredCompletionDate",null);return x;}
    JsonNode create(Browser b)throws Exception{var r=b.send("POST","/drafts",input(),key(),null,true);ok(r);return data(r);}
    Map<String,Object> update(JsonNode d){var x=new LinkedHashMap<String,Object>();for(String field:List.of("title","brief","items","budgetMode","budgetAmountWon","deadlineMode","desiredCompletionDate"))x.put(field,json.convertValue(d.path(field),Object.class));x.put("expectedVersion",d.path("rowVersion").asLong());return x;}
    void actor(Browser b){SecurityContextHolder.getContext().setAuthentication(UsernamePasswordAuthenticationToken.authenticated(new SessionActor(b.member,0,"USER"),null,List.of()));}
    void export(ConsultationInputBuilder.Prepared p,String name)throws Exception{Path dir=Path.of("target/draft-contract-fixtures");Files.createDirectories(dir);Files.write(dir.resolve(name+".json"),p.requestBody());}

    @Test void draftsArePrivateOwnerScopedAndCsrfProtected()throws Exception{
        error(new Browser().send("GET","/drafts",null,null,null,false),401,"AUTHENTICATION_REQUIRED");
        var owner=member();var other=member();error(owner.send("POST","/drafts",input(),key(),null,false),403,"CSRF_INVALID");
        var d=create(owner);String id=d.path("draftId").asText();assertEquals(1,d.path("rowVersion").asLong());assertEquals(64,d.path("scopeHash").asText().length());
        assertEquals(d,data(owner.send("GET",path(id),null,null,null,false)));
        error(other.send("GET",path(id),null,null,null,false),404,"RESOURCE_NOT_FOUND");
        error(other.send("PATCH",path(id),update(d),key(),null,true),404,"RESOURCE_NOT_FOUND");
        error(other.send("DELETE",path(id),null,key(),"\"1\"",true),404,"RESOURCE_NOT_FOUND");
        assertEquals(0,data(other.send("GET","/drafts",null,null,null,false)).path("items").size());
        var injected=input();injected.put("ownerId",other.member);error(owner.send("POST","/drafts",injected,key(),null,true),400,"VALIDATION_FAILED");
        error(owner.send("POST","/drafts",input(),null,null,true),400,"VALIDATION_FAILED");
    }
    @Test void wholeSavePreservesIdsKeysAndReplacesSelectedConditions()throws Exception{
        var b=member();var original=create(b);String id=original.path("draftId").asText();String itemId=original.path("items").get(0).path("itemId").asText();String itemKey=original.path("items").get(0).path("itemKey").asText();
        var patch=update(original);var kept=json.convertValue(original.path("items").get(0),Map.class);kept.put("title","메뉴와 품절 표시");kept.put("text","품절한 메뉴를 표시합니다");
        patch.put("items",List.of(kept,item("취소 시간","CONDITION","UNDECIDED"),item("온라인 결제","FEATURE","EXCLUDED")));patch.put("budgetMode","AMOUNT");patch.put("budgetAmountWon",2000000);patch.put("deadlineMode","DATE");patch.put("desiredCompletionDate","2026-12-24");
        var result=b.send("PATCH",path(id),patch,key(),null,true);ok(result);var saved=data(result);assertEquals(2,saved.path("rowVersion").asLong());assertEquals(2000000,saved.path("budgetAmountWon").asLong());assertEquals("2026-12-24",saved.path("desiredCompletionDate").asText());
        assertEquals(itemId,saved.path("items").get(0).path("itemId").asText());assertEquals(itemKey,saved.path("items").get(0).path("itemKey").asText());assertNotEquals(original.path("scopeHash"),saved.path("scopeHash"));
        assertEquals(List.of("KNOWN","UNDECIDED","EXCLUDED"),java.util.stream.StreamSupport.stream(saved.path("items").spliterator(),false).map(n->n.path("state").asText()).toList());
        var changedKey=update(saved);var wrong=json.convertValue(saved.path("items").get(0),Map.class);wrong.put("itemKey","changed");changedKey.put("items",List.of(wrong));error(b.send("PATCH",path(id),changedKey,key(),null,true),400,"VALIDATION_FAILED");
    }
    @Test void itemCommandsVersionTheWholeDraftAndReplayOnlyOnce()throws Exception{
        var b=member();var d=create(b);String id=d.path("draftId").asText(),key=key();var add=Map.of("expectedVersion",1,"item",item("예약 취소 2시간 전","CONDITION","KNOWN"));
        var first=b.send("POST",path(id)+"/items",add,key,null,true);ok(first);var replay=b.send("POST",path(id)+"/items",add,key,null,true);ok(replay);assertEquals(data(first),data(replay));
        var current=data(first);String itemId=current.path("items").get(1).path("itemId").asText();String itemKey=current.path("items").get(1).path("itemKey").asText();
        var edit=Map.of("expectedVersion",2,"item",item("예약 취소 3시간 전","CONDITION","KNOWN"));var edited=b.send("PATCH",path(id)+"/items/"+itemId,edit,key(),null,true);ok(edited);assertEquals(3,data(edited).path("rowVersion").asLong());assertEquals(itemKey,data(edited).path("items").get(1).path("itemKey").asText());
        error(b.send("POST",path(id)+"/items",add,key(),null,true),409,"STALE_REVISION");
        var deleted=b.send("DELETE",path(id)+"/items/"+itemId,null,key(),"\"3\"",true);ok(deleted);assertEquals(4,data(deleted).path("rowVersion").asLong());assertEquals(1,data(deleted).path("items").size());
        error(b.send("DELETE",path(id)+"/items/"+itemId,null,key(),"\"4\"",true),404,"RESOURCE_NOT_FOUND");
    }
    @Test void malformedCrossFieldValuesAndForeignItemIdsRollback()throws Exception{
        var b=member();var d=create(b);String id=d.path("draftId").asText();long before=jdbc.queryForObject("SELECT COUNT(*) FROM idempotency_keys WHERE actor_id=?",Long.class,b.member);
        for(String fault:List.of("money-with-negotiate","missing-money","fraction","fraction-version","date-with-negotiate","missing-date","bad-date","title","item-length","known-empty","duplicate","foreign-id","unknown-enum")){
            var p=update(d);
            switch(fault){
                case "money-with-negotiate"->p.put("budgetAmountWon",1000);
                case "missing-money"->p.put("budgetMode","AMOUNT");
                case "fraction"->{p.put("budgetMode","AMOUNT");p.put("budgetAmountWon",1000.5);}
                case "fraction-version"->p.put("expectedVersion",1.5);
                case "date-with-negotiate"->p.put("desiredCompletionDate","2026-12-24");
                case "missing-date"->p.put("deadlineMode","DATE");
                case "bad-date"->{p.put("deadlineMode","DATE");p.put("desiredCompletionDate","2026-02-30");}
                case "title"->p.put("title","가".repeat(161));
                case "item-length"->{var i=item("테스트","FEATURE","KNOWN");i.put("text","가".repeat(2001));p.put("items",List.of(i));}
                case "known-empty"->{var i=item("테스트","FEATURE","KNOWN");i.put("text","");p.put("items",List.of(i));}
                case "duplicate"->p.put("items",List.of(json.convertValue(d.path("items").get(0),Map.class),json.convertValue(d.path("items").get(0),Map.class)));
                case "foreign-id"->{var i=item("테스트","FEATURE","KNOWN");i.put("itemId",UUID.randomUUID().toString());p.put("items",List.of(i));}
                case "unknown-enum"->p.put("items",List.of(item("테스트","NOT_A_KIND","KNOWN")));
            }
            error(b.send("PATCH",path(id),p,key(),null,true),400,"VALIDATION_FAILED");
        }
        var noVersion=update(d);noVersion.remove("expectedVersion");error(b.send("PATCH",path(id),noVersion,key(),null,true),400,"VALIDATION_FAILED");
        assertEquals(before,jdbc.queryForObject("SELECT COUNT(*) FROM idempotency_keys WHERE actor_id=?",Long.class,b.member));assertEquals(d,data(b.send("GET",path(id),null,null,null,false)));
    }
    @Test void archiveIsReplayableHiddenFromDefaultListAndLocksEdits()throws Exception{
        var b=member();var d=create(b);String id=d.path("draftId").asText(),k=key();var a=b.send("DELETE",path(id),null,k,"\"1\"",true);ok(a);ok(b.send("DELETE",path(id),null,k,"\"1\"",true));
        var archived=data(b.send("GET",path(id),null,null,null,false));assertTrue(archived.path("archived").asBoolean());assertFalse(archived.path("editable").asBoolean());assertEquals(2,archived.path("rowVersion").asLong());
        error(b.send("PATCH",path(id),update(archived),key(),null,true),409,"DRAFT_NOT_EDITABLE");
        assertEquals(0,data(b.send("GET","/drafts",null,null,null,false)).path("items").size());assertEquals(1,data(b.send("GET","/drafts?includeArchived=true",null,null,null,false)).path("items").size());
    }
    @Test void cursorPaginationIsOwnerScopedAndPostingLinksFreezeDraft()throws Exception{
        var b=member();var one=create(b);var two=create(b);var three=create(b);var other=member();create(other);
        var page=data(b.send("GET","/drafts?limit=2",null,null,null,false));assertEquals(2,page.path("items").size());assertEquals(three.path("draftId"),page.path("items").get(0).path("draftId"));
        var last=data(b.send("GET","/drafts?limit=2&cursor="+page.path("nextCursor").asText(),null,null,null,false));assertEquals(1,last.path("items").size());assertEquals(one.path("draftId"),last.path("items").get(0).path("draftId"));assertTrue(last.path("nextCursor").isNull());
        error(b.send("GET","/drafts?limit=51",null,null,null,false),400,"VALIDATION_FAILED");
        jdbc.update("INSERT INTO postings(created_at,owner_id,draft_id,status,recruit_deadline) VALUES(UTC_TIMESTAMP(6),?,?,'DRAFT',DATE_ADD(UTC_TIMESTAMP(6),INTERVAL 7 DAY))",b.member,two.path("draftId").asLong());
        assertFalse(data(b.send("GET",path(two.path("draftId").asText()),null,null,null,false)).path("editable").asBoolean());
        error(b.send("PATCH",path(two.path("draftId").asText()),update(two),key(),null,true),409,"DRAFT_NOT_EDITABLE");
    }
    @Test void restrictedAccountsKeepPrivateEditsButCannotStartNewDraftOrConsult()throws Exception{
        var b=member();var d=create(b);jdbc.update("UPDATE members SET status='RESTRICTED' WHERE id=?",b.member);
        error(b.send("POST","/drafts",input(),key(),null,true),403,"NEW_TRADE_NOT_ALLOWED");ok(b.send("PATCH",path(d.path("draftId").asText()),update(d),key(),null,true));
        actor(b);assertEquals(403,assertThrows(ApiException.class,()->builder.prepare(d.path("draftId").asLong(),2,"restricted")).status);
        jdbc.update("UPDATE members SET account_type='ADMIN' WHERE id=?",b.member);SecurityContextHolder.getContext().setAuthentication(UsernamePasswordAuthenticationToken.authenticated(new SessionActor(b.member,0,"ADMIN"),null,List.of()));
        assertEquals(403,assertThrows(ApiException.class,()->drafts.get(d.path("draftId").asLong())).status);
    }
    @Test void sameCreateKeyAndCompetingItemEditsAreAtomic()throws Exception{
        var b=member();String createKey=key();var pool=Executors.newFixedThreadPool(4);
        try{
            var calls=new ArrayList<Future<HttpResponse<String>>>();for(int i=0;i<4;i++)calls.add(pool.submit(()->b.send("POST","/drafts",input(),createKey,null,true)));
            JsonNode first=null;for(var f:calls){var r=f.get(30,TimeUnit.SECONDS);ok(r);if(first==null)first=data(r);else assertEquals(first,data(r));}
            assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM project_drafts WHERE owner_id=?",Integer.class,b.member));
            String id=first.path("draftId").asText();var gate=new CountDownLatch(1);Callable<HttpResponse<String>> edit=()->{gate.await();return b.send("POST",path(id)+"/items",Map.of("expectedVersion",1,"item",item("예약","FEATURE","KNOWN")),key(),null,true);};
            var a=pool.submit(edit);var c=pool.submit(edit);gate.countDown();assertEquals(List.of(200,409),java.util.stream.Stream.of(a.get(30,TimeUnit.SECONDS),c.get(30,TimeUnit.SECONDS)).map(HttpResponse::statusCode).sorted().toList());
            var changed=input();changed.put("title","다른 내용");error(b.send("POST","/drafts",changed,createKey,null,true),409,"IDEMPOTENCY_CONFLICT");
            assertEquals(2,data(b.send("GET",path(id),null,null,null,false)).path("rowVersion").asLong());
        }finally{pool.shutdownNow();}
    }
    @Test void consultationSnapshotsUseActualInputsAndRejectOldBasis()throws Exception{
        var b=member();var p=input();p.put("brief","반려동물 미용실 예약이 필요합니다 😀");p.put("items",List.of(item("미용 예약","FEATURE","KNOWN"),item("취소 규칙","CONDITION","UNDECIDED"),item("결제","FEATURE","EXCLUDED")));
        var r=b.send("POST","/drafts",p,key(),null,true);ok(r);var d=data(r);long id=d.path("draftId").asLong();actor(b);
        var prepared=builder.prepare(id,1,"draft-context-initial");export(prepared,"initial");
        assertEquals(p.get("brief"),prepared.request().payload().brief());assertEquals(3,prepared.request().payload().known_items().size());assertEquals("EXCLUDED",prepared.request().payload().known_items().get(2).state());assertEquals(d.path("scopeHash").asText(),prepared.request().context().scope_hash());
        for(var source:prepared.request().sources()){assertEquals(hashes.sha(source.text()),source.content_hash());assertEquals(source.text().codePointCount(0,source.text().length()),source.end_offset());assertEquals(1,source.version());}
        assertEquals(prepared.utf8Bytes(),prepared.requestBody().length);assertEquals(hashes.shaBytes(prepared.requestBody()),prepared.requestSha256());byte[] changed=prepared.requestBody();changed[0]=0;assertNotEquals(0,prepared.requestBody()[0]);
        var edited=update(d);edited.put("brief","방문 세 시간 전까지만 직접 취소하게 해 주세요.");edited.put("budgetMode","AMOUNT");edited.put("budgetAmountWon",2000000);ok(b.send("PATCH",path(Long.toString(id)),edited,key(),null,true));
        assertEquals("STALE_REVISION",assertThrows(ApiException.class,()->builder.prepare(id,1,"old-draft")).code);
        assertEquals("STALE_REVISION",assertThrows(ApiException.class,()->transaction.execute(s->drafts.lockCurrentForConsultation(id,1,prepared.request().context().scope_hash()))).code);
        var current=builder.prepare(id,2,"draft-context-updated");export(current,"updated");assertEquals(2,current.request().context().draft_version());assertNotEquals(prepared.request().context().scope_hash(),current.request().context().scope_hash());assertTrue(current.request().sources().stream().anyMatch(s->s.text().equals("예산: 2000000원")));
        assertEquals("STALE_REVISION",assertThrows(ApiException.class,()->transaction.execute(s->drafts.lockCurrentForConsultation(id,2,prepared.request().context().scope_hash()))).code);
        assertEquals(2,transaction.execute(s->drafts.lockCurrentForConsultation(id,2,current.request().context().scope_hash())).rowVersion());
        assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM ai_runs WHERE draft_id=?",Integer.class,id));
    }
    @Test void emptyDraftCanAutosaveButConsultationNeedsABriefAndNeverTruncates()throws Exception{
        var b=member();var empty=input();empty.put("title","");empty.put("brief","");empty.put("items",List.of());var r=b.send("POST","/drafts",empty,key(),null,true);ok(r);actor(b);
        assertEquals(400,assertThrows(ApiException.class,()->builder.prepare(data(r).path("draftId").asLong(),1,"empty")).status);
        var big=input();var items=new ArrayList<Map<String,Object>>();for(int i=0;i<50;i++){var v=item("조건"+i,"CONDITION","KNOWN");v.put("text","가".repeat(2000));items.add(v);}big.put("items",items);
        var saved=b.send("POST","/drafts",big,key(),null,true);ok(saved);assertEquals(50,data(saved).path("items").size());
        assertEquals(413,assertThrows(ApiException.class,()->builder.prepare(data(saved).path("draftId").asLong(),1,"large")).status);
        error(b.send("POST",path(data(saved).path("draftId").asText())+"/items",Map.of("expectedVersion",1,"item",item("51번째","FEATURE","KNOWN")),key(),null,true),400,"VALIDATION_FAILED");
    }
}
