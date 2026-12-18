package com.ssafy.scope.posting;
import com.ssafy.scope.draft.*;
import java.net.*;import java.net.http.*;import java.nio.file.*;import java.util.*;import java.util.concurrent.*;
import org.junit.jupiter.api.*;import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.*;import org.springframework.boot.test.context.SpringBootTest;import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_POSTING_INTEGRATION",matches="true")
class PostingHttpIntegrationTest {
    @Value("${local.server.port}")int port;@Autowired JdbcTemplate jdbc;@Autowired JsonMapper json;@Autowired PostingAiScopeBuilder builder;
    static final String PASSWORD="Synthetic-posting-password-2026!";
    @BeforeEach void isolated(){assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));}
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
        var r=b.send("POST","/members",Map.of("loginId",name,"nickname",name,"password",PASSWORD,"termsVersion","dev-v1","privacyVersion","dev-v3"),null,null,true);ok(r);b.member=data(r).path("memberId").asLong();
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
    Map<String,Object> publish(JsonNode d){return Map.of("draftId",d.path("draftId").asText(),"expectedDraftVersion",d.path("rowVersion").asLong(),"recruitDeadline",java.time.OffsetDateTime.now(java.time.ZoneOffset.ofHours(9)).plusDays(7).toString(),"confirmPublicContent",true);}
    JsonNode post(Browser b,JsonNode d)throws Exception{var r=b.send("POST","/postings",publish(d),key(),null,true);assertEquals(201,r.statusCode(),r.body());return data(r);}
    @Test void publicSnapshotPreservesAllStatesBudgetDateAndMappingRoutes()throws Exception{
        var b=member();var in=input();in.put("items",List.of(item("메뉴","FEATURE","KNOWN"),item("예약 간격","CONDITION","UNDECIDED"),item("결제","FEATURE","EXCLUDED")));in.put("budgetMode","AMOUNT");in.put("budgetAmountWon",2300000);in.put("deadlineMode","DATE");in.put("desiredCompletionDate","2027-02-01");var r=b.send("POST","/drafts",in,key(),null,true);ok(r);var d=data(r);var p=post(b,d);
        assertEquals(3,p.path("items").size());assertEquals("KNOWN",p.path("items").get(0).path("state").asText());assertEquals("UNDECIDED",p.path("items").get(1).path("state").asText());assertEquals("EXCLUDED",p.path("items").get(2).path("state").asText());assertEquals(2300000,p.path("budgetAmountWon").asLong());assertEquals("2027-02-01",p.path("desiredCompletionDate").asText());assertEquals(json.valueToTree(PostingService.MATCHING_ROUTES),p.path("matchingRoutes"));
        var publicView=new Browser().send("GET","/postings/"+p.path("postingId").asText(),null,null,null,false);ok(publicView);assertEquals(p,data(publicView));assertFalse(publicView.body().contains("consultationAnswers"));assertFalse(publicView.body().contains("draftId"));
        var basis=builder.prepare(p.path("postingId").asLong());assertEquals(p.path("snapshotHash").asText(),basis.context().scope_hash());var f=Path.of("target/posting-contract-fixtures");Files.createDirectories(f);Files.write(f.resolve("basis.json"),json.writeValueAsBytes(basis));
    }
    long previousFormat(Browser owner, String title, String scope) throws Exception {
        long draft=create(owner).path("draftId").asLong();
        jdbc.update("INSERT INTO postings(created_at,owner_id,draft_id,status,recruit_deadline) VALUES(UTC_TIMESTAMP(6),?,?,'DRAFT',DATE_ADD(UTC_TIMESTAMP(6),INTERVAL 2 DAY))",owner.member,draft);
        long posting=jdbc.queryForObject("SELECT id FROM postings WHERE draft_id=?",Long.class,draft);
        jdbc.update("INSERT INTO posting_revisions(created_at,posting_id,revision_no,title,service_type,development_type,budget_type,public_scope_json,snapshot_hash) VALUES(UTC_TIMESTAMP(6),?,1,?,'WEB','NEW','NEGOTIABLE',?,?)",posting,title,scope,"a".repeat(64));
        long revision=jdbc.queryForObject("SELECT id FROM posting_revisions WHERE posting_id=?",Long.class,posting);
        jdbc.update("INSERT INTO posting_items(posting_id,posting_revision_id,item_key,item_type,audience,title,requirement_text,knowledge_state,scope_state) VALUES(?,?,'window','CONDITION','OWNER','대여 기준','반납 후 1시간 뒤 대여','KNOWN','INCLUDED'),(?,?,'memo','FEATURE','OWNER','제외한 메모','제외한 비공개 세부 사항','KNOWN','EXCLUDED')",posting,revision,posting,revision);
        assertEquals(1,jdbc.update("UPDATE postings SET current_revision_id=?,status='OPEN',row_version=1 WHERE id=?",revision,posting));
        return posting;
    }

    @Test void emptyLegacySnapshotShowsOnlyPublicRevisionAndCannotFeedAi() throws Exception {
        var owner=member();
        var guest=new Browser();
        String marker="rental"+key();
        long id=previousFormat(owner,marker,"{}");
        var listing=guest.send("GET","/postings?q="+marker,null,null,null,false);
        ok(listing);
        var summary=data(listing).path("items").get(0);
        assertEquals(id,summary.path("postingId").asLong());
        var response=guest.send("GET","/postings/"+id,null,null,null,false);
        ok(response);
        var detail=data(response);
        for(var field:List.of("postingId","postingRevisionId","title","budgetMode","budgetAmountWon","deadlineMode","desiredCompletionDate","status","recruitDeadline"))
            assertEquals(summary.path(field),detail.path(field),field);
        assertEquals(marker,detail.path("title").asText());
        assertEquals(1,detail.path("items").size());
        assertEquals("반납 후 1시간 뒤 대여",detail.path("items").get(0).path("text").asText());
        assertTrue(detail.path("matchingRoutes").isEmpty());
        for(var forbidden:List.of("레스토랑","메뉴 소개","제외한","draftId","ownerId","application","consultation","quoteAmountWon"))
            assertFalse(response.body().contains(forbidden),forbidden);
        var blocked=assertThrows(com.ssafy.scope.common.ApiException.class,()->builder.prepare(id));
        assertEquals("POSTING_CONTENT_UNSUPPORTED",blocked.code);
        jdbc.update("UPDATE postings SET is_restricted=1 WHERE id=?",id);
        error(guest.send("GET","/postings/"+id,null,null,null,false),404,"RESOURCE_NOT_FOUND");
        assertTrue(data(guest.send("GET","/postings?q="+marker,null,null,null,false)).path("items").isEmpty());
    }

    @Test void partialOrUnknownSnapshotIsNeverTreatedAsLegacyOrReturnedAsServerError() throws Exception {
        var owner=member();
        var guest=new Browser();
        for(var scope:List.of("[]",json.writeValueAsString(Map.of("schemaVersion","posting-public-v1","brief","내부 문구")),
                json.writeValueAsString(Map.of("schemaVersion","future","brief","내부 문구")))) {
            long id=previousFormat(owner,"검증 대상"+key(),scope);
            var result=guest.send("GET","/postings/"+id,null,null,null,false);
            error(result,409,"POSTING_CONTENT_UNSUPPORTED");
            assertFalse(result.body().contains("내부 문구"));
        }
    }

    @Test void publishIsIdempotentAndDraftCannotBeChangedOrRepublished()throws Exception{
        var b=member();var d=create(b);var body=publish(d);String k=key();var r=b.send("POST","/postings",body,k,null,true);assertEquals(201,r.statusCode(),r.body());var again=b.send("POST","/postings",body,k,null,true);assertEquals(201,again.statusCode());assertEquals(data(r),data(again));String pid=data(r).path("postingId").asText();assertEquals("/api/v1/postings/"+pid,r.headers().firstValue("Location").orElseThrow());
        error(b.send("POST","/postings",body,key(),null,true),409,"DRAFT_NOT_EDITABLE");error(b.send("PATCH",path(d.path("draftId").asText()),update(d),key(),null,true),409,"DRAFT_NOT_EDITABLE");assertFalse(data(b.send("GET",path(d.path("draftId").asText()),null,null,null,false)).path("editable").asBoolean());
        var changed=new LinkedHashMap<>(body);changed.put("recruitDeadline","2028-01-01T00:00:00Z");error(b.send("POST","/postings",changed,k,null,true),409,"IDEMPOTENCY_CONFLICT");
    }
    @Test void staleForeignAndArchivedDraftCannotBePublished()throws Exception{
        var b=member();var other=member();var d=create(b);var body=publish(d);
        error(other.send("POST","/postings",body,key(),null,true),404,"RESOURCE_NOT_FOUND");var stale=new LinkedHashMap<>(body);stale.put("expectedDraftVersion",99);error(b.send("POST","/postings",stale,key(),null,true),409,"STALE_REVISION");ok(b.send("DELETE",path(d.path("draftId").asText()),null,key(),"\"1\"",true));error(b.send("POST","/postings",body,key(),null,true),409,"DRAFT_NOT_EDITABLE");
        assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM postings WHERE owner_id=?",Integer.class,b.member));
    }
    @Test void consentCsrfDeadlineAndRequiredContentAreValidatedBeforeWriting()throws Exception{
        var b=member();var d=create(b);var body=publish(d);error(new Browser().send("POST","/postings",body,key(),null,false),403,"CSRF_INVALID");error(b.send("POST","/postings",body,key(),null,false),403,"CSRF_INVALID");
        for(var value:List.of(false,"missing")){var bad=new LinkedHashMap<>(body);if(value.equals("missing"))bad.remove("confirmPublicContent");else bad.put("confirmPublicContent",false);error(b.send("POST","/postings",bad,key(),null,true),400,"VALIDATION_FAILED");}
        for(String time:List.of("2020-01-01T00:00:00Z","bad-time","2030-01-01")){var bad=new LinkedHashMap<>(body);bad.put("recruitDeadline",time);assertEquals(400,b.send("POST","/postings",bad,key(),null,true).statusCode());}
        var blank=input();blank.put("title","");blank.put("items",List.of());var r=b.send("POST","/drafts",blank,key(),null,true);ok(r);error(b.send("POST","/postings",publish(data(r)),key(),null,true),400,"VALIDATION_FAILED");assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM postings WHERE owner_id=?",Integer.class,b.member));
    }
    @Test void querySearchesTitleBriefAndIncludedItemsAndEscapesWildcards()throws Exception{
        var b=member();String marker="search"+key();var in=input();in.put("title",marker+" 100%_sale");in.put("brief","brief"+marker);in.put("items",List.of(item("feature"+marker,"FEATURE","KNOWN"),item("hidden"+marker,"FEATURE","EXCLUDED")));var r=b.send("POST","/drafts",in,key(),null,true);ok(r);var p=post(b,data(r));var anon=new Browser();
        for(String q:List.of(marker,"brief"+marker,"feature"+marker,"100%_sale")){var page=anon.send("GET","/postings?q="+URLEncoder.encode(q,java.nio.charset.StandardCharsets.UTF_8),null,null,null,false);ok(page);assertEquals(1,data(page).path("items").size());assertEquals(p.path("postingId"),data(page).path("items").get(0).path("postingId"));}
        assertEquals(0,data(anon.send("GET","/postings?q=hidden"+marker,null,null,null,false)).path("items").size());assertEquals(0,data(anon.send("GET","/postings?q="+URLEncoder.encode("%' OR 1=1 --",java.nio.charset.StandardCharsets.UTF_8),null,null,null,false)).path("items").size());
    }
    @Test void paginationIsStableAndMineOnlyReturnsOwnPostings()throws Exception{
        var b=member();var other=member();String marker="page"+key();var ids=new ArrayList<String>();
        for(int n=0;n<3;n++){var in=input();in.put("title",marker+n);var r=b.send("POST","/drafts",in,key(),null,true);ok(r);ids.add(post(b,data(r)).path("postingId").asText());}
        post(other,create(other));var anon=new Browser();var a=data(anon.send("GET","/postings?q="+marker+"&limit=2",null,null,null,false));assertEquals(2,a.path("items").size());var second=data(anon.send("GET","/postings?q="+marker+"&limit=2&cursor="+a.path("nextCursor").asText(),null,null,null,false));assertEquals(1,second.path("items").size());assertTrue(second.path("nextCursor").isNull());assertEquals(ids.get(0),second.path("items").get(0).path("postingId").asText());
        var mine=b.send("GET","/members/me/postings",null,null,null,false);ok(mine);assertEquals(3,data(mine).path("items").size());error(anon.send("GET","/members/me/postings",null,null,null,false),401,"AUTHENTICATION_REQUIRED");
        for(String suffix:List.of("?limit=0","?limit=51","?cursor=0","?q="+"x".repeat(101)))assertEquals(400,anon.send("GET","/postings"+suffix,null,null,null,false).statusCode());
    }
    @Test void deadlineSortUsesStableKeysetAcrossEqualDeadlinesAndRejectsWrongCursors() throws Exception {
        var owner=member();
        String marker="deadline"+key();
        var ids=new ArrayList<String>();
        var now=java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusDays(2).withNano(0);
        var deadlines=List.of(now.plusDays(3),now,now,now.plusDays(1));
        for(int n=0;n<deadlines.size();n++) {
            var input=input();
            input.put("title",marker+n);
            var draft=owner.send("POST","/drafts",input,key(),null,true);
            ok(draft);
            var body=new LinkedHashMap<>(publish(data(draft)));
            body.put("recruitDeadline",deadlines.get(n).toString());
            var response=owner.send("POST","/postings",body,key(),null,true);
            assertEquals(201,response.statusCode(),response.body());
            ids.add(data(response).path("postingId").asText());
        }
        var anon=new Browser();
        String path="/postings?q="+marker+"&limit=2&sort=DEADLINE";
        var first=anon.send("GET",path,null,null,null,false);
        ok(first);
        var firstPage=data(first);
        assertEquals(List.of(ids.get(2),ids.get(1)),firstPage.path("items").valueStream().map(i->i.path("postingId").asText()).toList());
        String cursor=URLEncoder.encode(firstPage.path("nextCursor").asText(),java.nio.charset.StandardCharsets.UTF_8);
        var second=anon.send("GET",path+"&cursor="+cursor,null,null,null,false);
        ok(second);
        assertEquals(List.of(ids.get(3),ids.get(0)),data(second).path("items").valueStream().map(i->i.path("postingId").asText()).toList());
        assertTrue(data(second).path("nextCursor").isNull());
        error(anon.send("GET",path+"&cursor=1",null,null,null,false),400,"VALIDATION_FAILED");
        error(anon.send("GET","/postings?sort=unknown",null,null,null,false),400,"VALIDATION_FAILED");
        error(anon.send("GET","/postings?sort=LATEST&cursor="+cursor,null,null,null,false),400,"VALIDATION_FAILED");
    }
    @Test void expiredHiddenAndWithdrawnOwnerAreRemovedFromSearch()throws Exception{
        var b=member();var p=post(b,create(b));String id=p.path("postingId").asText();jdbc.update("UPDATE postings SET recruit_deadline=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 SECOND) WHERE id=?",id);var anon=new Browser();assertEquals("EXPIRED",data(anon.send("GET","/postings/"+id,null,null,null,false)).path("status").asText());assertFalse(data(anon.send("GET","/postings?limit=50",null,null,null,false)).path("items").valueStream().anyMatch(i->i.path("postingId").asText().equals(id)));
        jdbc.update("UPDATE postings SET is_restricted=1 WHERE id=?",id);error(anon.send("GET","/postings/"+id,null,null,null,false),404,"RESOURCE_NOT_FOUND");jdbc.update("UPDATE postings SET is_restricted=0 WHERE id=?",id);jdbc.update("UPDATE members SET status='WITHDRAWN' WHERE id=?",b.member);error(anon.send("GET","/postings/"+id,null,null,null,false),404,"RESOURCE_NOT_FOUND");
    }
    @Test void restrictedCannotPublishAndSnapshotsAreImmutable()throws Exception{
        var b=member();var d=create(b);jdbc.update("UPDATE members SET status='RESTRICTED' WHERE id=?",b.member);error(b.send("POST","/postings",publish(d),key(),null,true),403,"NEW_TRADE_NOT_ALLOWED");jdbc.update("UPDATE members SET status='ACTIVE' WHERE id=?",b.member);var p=post(b,d);
        assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("UPDATE posting_revisions SET title='changed' WHERE id=?",p.path("postingRevisionId").asText()));assertThrows(org.springframework.dao.DataAccessException.class,()->jdbc.update("DELETE FROM posting_items WHERE posting_revision_id=?",p.path("postingRevisionId").asText()));
    }
    @Test void concurrentPublishCreatesOneRevisionAndOnePosting()throws Exception{
        var b=member();var d=create(b);var body=publish(d);var pool=Executors.newFixedThreadPool(2);try{var a=pool.submit(()->b.send("POST","/postings",body,key(),null,true));var c=pool.submit(()->b.send("POST","/postings",body,key(),null,true));var statuses=List.of(a.get().statusCode(),c.get().statusCode());assertTrue(statuses.contains(201)&&statuses.contains(409));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM postings WHERE draft_id=?",Integer.class,d.path("draftId").asText()));}finally{pool.shutdownNow();}
    }
    @Test void publicationFailureRollsBackPostingRevisionItemsAndDraftRemainsEditable()throws Exception{
        var b=member();var d=create(b);String draftId=d.path("draftId").asText();String original=jdbc.queryForObject("SELECT content_json FROM project_drafts WHERE id=?",String.class,draftId);
        var corrupt=new LinkedHashMap<String,Object>(json.readValue(original,Map.class));var badItems=new ArrayList<>(json.convertValue(d.path("items"),List.class));var duplicate=new LinkedHashMap<String,Object>((Map)badItems.getFirst());duplicate.put("itemId","synthetic-duplicate-id");badItems.add(duplicate);corrupt.put("items",badItems);jdbc.update("UPDATE project_drafts SET content_json=? WHERE id=?",json.writeValueAsString(corrupt),draftId);
        try{assertEquals(503,b.send("POST","/postings",publish(d),key(),null,true).statusCode());}finally{jdbc.update("UPDATE project_drafts SET content_json=? WHERE id=?",original,draftId);}
        assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM postings WHERE draft_id=?",Integer.class,draftId));assertTrue(data(b.send("GET",path(draftId),null,null,null,false)).path("editable").asBoolean());post(b,d);
    }
}
