package com.ssafy.scope.profile;

import java.net.*;
import java.net.http.*;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.*;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_PROFILE_INTEGRATION",matches="true")
class ProfileHttpIntegrationTest {
    @Value("${local.server.port}") int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired JsonMapper json;
    static final String PASSWORD="Synthetic-profile-password-2026!";
    long skill;
    @BeforeEach void isolated() {
        assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));
        jdbc.update("INSERT INTO skills(created_at,code,name) VALUES(UTC_TIMESTAMP(6),'JAVA','Java') ON DUPLICATE KEY UPDATE name='Java'");
        skill=jdbc.queryForObject("SELECT id FROM skills WHERE code='JAVA'",Long.class);
    }
    class Browser {
        final CookieManager cookies=new CookieManager(null,CookiePolicy.ACCEPT_ALL);
        final HttpClient http=HttpClient.newBuilder().cookieHandler(cookies).connectTimeout(Duration.ofSeconds(5)).build();
        String csrf; String loginId; long member;
        HttpResponse<String> send(String method,String path,Object body,String key,String version,boolean token)throws Exception {
            var req=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1"+path)).timeout(Duration.ofSeconds(20)).header("Content-Type","application/json");
            if(token && csrf!=null)req.header("X-CSRF-TOKEN",csrf);
            if(key!=null)req.header("Idempotency-Key",key);
            if(version!=null)req.header("If-Match",version);
            return http.send(req.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body))).build(),HttpResponse.BodyHandlers.ofString());
        }
        void csrf()throws Exception { csrf=node(send("GET","/csrf",null,null,null,false)).path("data").path("token").asText(); }
    }
    Browser member()throws Exception {
        Browser b=new Browser();b.csrf();String name="p_"+UUID.randomUUID().toString().replace("-","").substring(0,12);
        var signup=b.send("POST","/members",Map.of("loginId",name,"nickname",name,"password",PASSWORD,"termsVersion","dev-v1","privacyVersion","dev-v3"),null,null,true);
        ok(signup);b.loginId=name;b.member=data(signup).path("memberId").asLong();
        ok(b.send("POST","/sessions",Map.of("loginId",name,"password",PASSWORD),null,null,true));b.csrf();return b;
    }
    JsonNode node(HttpResponse<String> r){return json.readTree(r.body());}
    JsonNode data(HttpResponse<String> r){return node(r).path("data");}
    void ok(HttpResponse<String> r){assertEquals(200,r.statusCode(),r.body());}
    void error(HttpResponse<String> r,int status,String code){assertEquals(status,r.statusCode(),r.body());assertEquals(code,node(r).path("error").path("code").asText());}
    String key(){return UUID.randomUUID().toString();}
    Map<String,Object> profile(long version,boolean publicFlag) {
        return new LinkedHashMap<>(Map.of("headline","작은 가게 웹 개발","bio","본인이 작성한 합성 테스트 소개","field","WEB","skills",List.of(Map.of("skillId",Long.toString(skill))),
            "matchingOptIn",publicFlag,"isPublic",publicFlag,"availableForNewWork",publicFlag,"expectedRowVersion",version,"consentVersion","profile-dev-v1"));
    }
    Map<String,Object> experience(long version,String title) {
        var p=new LinkedHashMap<String,Object>();p.put("expectedVersion",version);p.put("title",title);p.put("roleName","백엔드");p.put("summary","메뉴·예약 API 구현");
        p.put("startMonth","2026-01");p.put("endMonth","2026-02");p.put("ongoing",false);p.put("portfolioUrl","https://example.com/work");return p;
    }
    HttpResponse<String> save(Browser b,long version,boolean visible)throws Exception {return b.send("PUT","/members/me/profile",profile(version,visible),key(),null,true);}
    long count(String table,long member){return jdbc.queryForObject("SELECT COUNT(*) FROM "+table+" WHERE "+(table.equals("idempotency_keys")?"actor_id":"member_id")+"=?",Long.class,member);}

    @Test void searchIsBoundedLiteralAndSessionCsrfAreRequired()throws Exception {
        error(new Browser().send("GET","/skills",null,null,null,false),401,"AUTHENTICATION_REQUIRED");
        Browser b=member();ok(b.send("GET","/developer-profile-policy",null,null,null,false));
        var matches=data(b.send("GET","/skills?q=Java&limit=5",null,null,null,false)).path("items");assertTrue(matches.size()<=5);assertTrue(matches.valueStream().anyMatch(x->x.path("skillId").asText().equals(Long.toString(skill))));
        assertEquals(0,data(b.send("GET","/skills?q=%25",null,null,null,false)).path("items").size());
        error(b.send("GET","/skills?limit=51",null,null,null,false),400,"VALIDATION_FAILED");
        error(b.send("GET","/skills?limit=abc",null,null,null,false),400,"VALIDATION_FAILED");
        error(b.send("PUT","/members/me/profile",profile(0,false),key(),null,false),403,"CSRF_INVALID");
        var injected=profile(0,false);injected.put("memberId",10);error(b.send("PUT","/members/me/profile",injected,key(),null,true),400,"VALIDATION_FAILED");
        assertTrue(data(b.send("GET","/members/me/profile",null,null,null,false)).isNull());
    }
    @Test void firstExperiencePublishesWithProfileInOneReplayableSave()throws Exception {
        Browser owner=member(),other=member();
        var body=profile(0,true);
        body.put("firstExperience",experience(0,"첫 프로젝트"));
        String request=key(),path="/members/me/profile";
        var saved=owner.send("PUT",path,body,request,null,true);
        ok(saved);
        assertEquals(1,data(saved).path("rowVersion").asLong());
        assertTrue(data(saved).path("isPublic").asBoolean());
        assertEquals("첫 프로젝트",data(saved).path("experiences").get(0).path("title").asText());
        assertEquals(data(saved),data(owner.send("PUT",path,body,request,null,true)));
        error(owner.send("PUT",path,body,key(),null,true),409,"STALE_REVISION");
        assertEquals(data(saved),data(owner.send("GET",path,null,null,null,false)));
        assertEquals(data(saved),data(other.send("GET","/developer-profiles/"+owner.member,null,null,null,false)));
        body.put("expectedRowVersion",1);
        body.put("firstExperience",experience(1,"중복 프로젝트"));
        error(owner.send("PUT",path,body,key(),null,true),400,"VALIDATION_FAILED");
        assertEquals(1,data(owner.send("GET",path,null,null,null,false)).path("experiences").size());
    }
    @Test void invalidFirstExperienceLeavesNoPartialProfileAndPrivateDraftCanPublish()throws Exception {
        Browser b=member(),other=member();
        String path="/members/me/profile",request=key();
        var body=profile(0,true);
        var entry=experience(0,"  ");
        body.put("firstExperience",entry);
        error(b.send("PUT",path,body,request,null,true),400,"VALIDATION_FAILED");
        entry.put("title","작업 예시");
        entry.put("endMonth","2025-12");
        error(b.send("PUT",path,body,request,null,true),400,"VALIDATION_FAILED");
        entry.put("endMonth","2026-03");
        entry.put("portfolioUrl","file:///a");
        error(b.send("PUT",path,body,request,null,true),400,"VALIDATION_FAILED");
        entry.put("portfolioUrl",null);
        body.put("skills",List.of());
        error(b.send("PUT",path,body,request,null,true),409,"PROFILE_INCOMPLETE");
        assertEquals(0,count("developer_profiles",b.member));
        assertEquals(0,count("idempotency_keys",b.member));
        ok(save(b,0,false));
        body=profile(1,true);
        body.put("firstExperience",entry);
        body.put("matchingOptIn",false);
        error(b.send("PUT",path,body,request,null,true),409,"STALE_REVISION");
        entry.put("expectedVersion",1);
        var saved=b.send("PUT",path,body,request,null,true);
        ok(saved);
        assertEquals(2,data(saved).path("rowVersion").asLong());
        assertTrue(data(saved).path("isPublic").asBoolean());
        assertFalse(data(saved).path("matchingOptIn").asBoolean());
        assertEquals(1,data(saved).path("experiences").size());
        error(other.send("GET","/developer-profiles/"+b.member,null,null,null,false),404,"RESOURCE_NOT_FOUND");
    }
    @Test void explicitConsentAndVisibilityCanBeWithdrawn()throws Exception {
        Browser owner=member(),other=member();ok(save(owner,0,false));
        error(other.send("GET","/developer-profiles/"+owner.member,null,null,null,false),404,"RESOURCE_NOT_FOUND");
        String directory = "/developer-profiles?q=" + owner.loginId;
        error(new Browser().send("GET",directory,null,null,null,false),401,"AUTHENTICATION_REQUIRED");
        assertTrue(data(other.send("GET",directory,null,null,null,false)).path("items").isEmpty());
        ok(owner.send("POST","/members/me/experiences",experience(1,"공개 프로젝트"),key(),null,true));
        var visible=save(owner,2,true);ok(visible);assertTrue(data(visible).path("isPublic").asBoolean());assertEquals(3,data(visible).path("rowVersion").asLong());
        ok(other.send("GET","/developer-profiles/"+owner.member,null,null,null,false));
        var entry = data(other.send("GET",directory,null,null,null,false)).path("items").get(0);
        assertEquals(Long.toString(owner.member), entry.path("memberId").asText());
        assertEquals(owner.loginId, entry.path("nickname").asText());
        assertFalse(entry.has("loginId"));
        assertEquals("Java", entry.path("skills").get(0).asText());
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM consent_events WHERE member_id=? AND purpose='AI_RECOMMENDATION' AND granted=1",Integer.class,owner.member));
        var p=profile(3,true);p.put("matchingOptIn",false);ok(owner.send("PUT","/members/me/profile",p,key(),null,true));
        error(other.send("GET","/developer-profiles/"+owner.member,null,null,null,false),404,"RESOURCE_NOT_FOUND");
        assertTrue(data(other.send("GET",directory,null,null,null,false)).path("items").isEmpty());
        assertEquals(2,jdbc.queryForObject("SELECT COUNT(*) FROM consent_events WHERE member_id=? AND purpose='AI_RECOMMENDATION' AND granted=0 AND content_hash=?",Integer.class,owner.member,new ProfilePolicy().hash(ProfilePolicy.RECOMMEND)));
        var stale=profile(4,false);stale.put("consentVersion","obsolete");error(owner.send("PUT","/members/me/profile",stale,key(),null,true),409,"POLICY_CHANGED");
    }
    @Test void publicationRequiresSavedSkillsAndExperienceAndProtectsLastExperience() throws Exception {
        Browser owner=member(),other=member();
        error(save(owner,0,true),409,"PROFILE_INCOMPLETE");
        assertEquals(0,count("developer_profiles",owner.member));
        ok(save(owner,0,false));
        error(save(owner,1,true),409,"PROFILE_INCOMPLETE");
        var created=owner.send("POST","/members/me/experiences",experience(1,"공개 포트폴리오"),key(),null,true);
        ok(created);String experienceId=data(created).path("experience").path("experienceId").asText();
        var noSkills=profile(2,true);noSkills.put("skills",List.of());
        error(owner.send("PUT","/members/me/profile",noSkills,key(),null,true),409,"PROFILE_INCOMPLETE");
        ok(save(owner,2,true));
        error(owner.send("DELETE","/members/me/experiences/"+experienceId,null,key(),"\"0\"",true),409,"PROFILE_INCOMPLETE");
        ok(other.send("GET","/developer-profiles/"+owner.member,null,null,null,false));
        ok(save(owner,3,false));
        ok(owner.send("DELETE","/members/me/experiences/"+experienceId,null,key(),"\"0\"",true));
        error(other.send("GET","/developer-profiles/"+owner.member,null,null,null,false),404,"RESOURCE_NOT_FOUND");
        assertEquals(0,data(owner.send("GET","/members/me/profile",null,null,null,false)).path("experiences").size());
    }

    @Test void replayIsScopedCanonicalAndUsesFreshRequestId()throws Exception {
        Browser b=member();String key=key();var p=profile(0,false);
        var first=b.send("PUT","/members/me/profile",p,key,null,true);ok(first);
        var reverse=new TreeMap<String,Object>(Comparator.reverseOrder());reverse.putAll(p);
        var again=b.send("PUT","/members/me/profile",reverse,key,null,true);ok(again);assertEquals(data(first),data(again));
        assertNotEquals(node(first).path("meta").path("requestId"),node(again).path("meta").path("requestId"));
        assertEquals(1,count("developer_profiles",b.member));assertEquals(1,count("idempotency_keys",b.member));
        p.put("headline","다른 소개");error(b.send("PUT","/members/me/profile",p,key,null,true),409,"IDEMPOTENCY_CONFLICT");
        Browser other=member();ok(other.send("PUT","/members/me/profile",profile(0,false),key,null,true));
        jdbc.update("UPDATE idempotency_keys SET expires_at=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 SECOND) WHERE actor_id=?",b.member);
        error(b.send("PUT","/members/me/profile",profile(0,false),key,null,true),409,"IDEMPOTENCY_EXPIRED");
    }
    @Test void failedValidationAndStaleVersionRollbackTheReservation()throws Exception {
        Browser b=member();var bad=profile(0,false);bad.put("skills",List.of(Map.of("skillId","999999999")));
        error(b.send("PUT","/members/me/profile",bad,key(),null,true),400,"VALIDATION_FAILED");assertEquals(0,count("developer_profiles",b.member));assertEquals(0,count("idempotency_keys",b.member));
        ok(save(b,0,false));error(save(b,0,true),409,"STALE_REVISION");assertEquals(1,count("idempotency_keys",b.member));
        error(b.send("PUT","/members/me/profile",profile(1,false),null,null,true),400,"VALIDATION_FAILED");
        error(b.send("PUT","/members/me/profile",profile(1,false),"a".repeat(101),null,true),400,"VALIDATION_FAILED");
        var duplicate=profile(1,false);duplicate.put("skills",List.of(Map.of("skillId",Long.toString(skill)),Map.of("skillId",Long.toString(skill))));error(b.send("PUT","/members/me/profile",duplicate,key(),null,true),400,"VALIDATION_FAILED");
        assertEquals(1,data(b.send("GET","/members/me/profile",null,null,null,false)).path("rowVersion").asLong());
    }
    @Test void experiencesAreIndividualOwnedVersionedAndDeleteIsReplayable()throws Exception {
        Browser owner=member(),other=member();ok(save(owner,0,false));ok(save(other,0,false));
        var a=owner.send("POST","/members/me/experiences",experience(1,"카페 예약"),key(),null,true);ok(a);String id=data(a).path("experience").path("experienceId").asText();
        var b=owner.send("POST","/members/me/experiences",experience(2,"식당 메뉴"),key(),null,true);ok(b);
        assertEquals(2,data(owner.send("GET","/members/me/profile",null,null,null,false)).path("experiences").size());
        error(other.send("PATCH","/members/me/experiences/"+id,experience(0,"가로채기"),key(),null,true),404,"RESOURCE_NOT_FOUND");
        var edit=owner.send("PATCH","/members/me/experiences/"+id,experience(0,"카페 예약 수정"),key(),null,true);ok(edit);assertEquals(1,data(edit).path("experience").path("rowVersion").asLong());
        error(owner.send("PATCH","/members/me/experiences/"+id,experience(0,"오래된 수정"),key(),null,true),409,"STALE_REVISION");
        error(owner.send("DELETE","/members/me/experiences/"+id,null,key(),"0",true),400,"VALIDATION_FAILED");
        error(owner.send("DELETE","/members/me/experiences/"+id,null,key(),"\"0\"",true),409,"STALE_REVISION");
        String deleteKey=key();var deleted=owner.send("DELETE","/members/me/experiences/"+id,null,deleteKey,"\"1\"",true);ok(deleted);
        var replay=owner.send("DELETE","/members/me/experiences/"+id,null,deleteKey,"\"1\"",true);ok(replay);assertEquals(data(deleted),data(replay));
        assertEquals(1,data(owner.send("GET","/members/me/profile",null,null,null,false)).path("experiences").size());
        assertEquals(5,data(deleted).path("profileRowVersion").asLong());
    }
    @Test void dateUrlAndDatabaseLengthsAreCheckedBeforePersisting()throws Exception {
        Browser b=member();ok(save(b,0,false));
        for (String kind:List.of("date","range","ongoing","url","userinfo","role")) {
            var p=experience(1,"검증 "+kind);
            switch(kind){case "date"->p.put("startMonth","2026-13");case "range"->p.put("endMonth","2025-12");case "ongoing"->p.put("ongoing",true);case "url"->p.put("portfolioUrl","javascript:alert(1)");case "userinfo"->p.put("portfolioUrl","https://user:secret@example.com/x");case "role"->p.put("roleName","가".repeat(121));}
            error(b.send("POST","/members/me/experiences",p,key(),null,true),400,"VALIDATION_FAILED");
        }
        assertEquals(1,count("idempotency_keys",b.member));
        var valid=experience(1,"진행 중");valid.put("endMonth",null);valid.put("portfolioUrl",null);valid.put("ongoing",true);ok(b.send("POST","/members/me/experiences",valid,key(),null,true));
    }
    @Test void restrictionsAndAccountRevocationAreRechecked()throws Exception {
        Browser b=member(),other=member();ok(save(b,0,false));
        ok(b.send("POST","/members/me/experiences",experience(1,"제한 검증"),key(),null,true));ok(save(b,2,true));
        jdbc.update("UPDATE developer_profiles SET is_restricted=1 WHERE member_id=?",b.member);
        error(other.send("GET","/developer-profiles/"+b.member,null,null,null,false),404,"RESOURCE_NOT_FOUND");
        error(save(b,3,true),403,"NEW_TRADE_NOT_ALLOWED");
        jdbc.update("UPDATE developer_profiles SET is_restricted=0 WHERE member_id=?",b.member);
        jdbc.update("UPDATE members SET status='RESTRICTED' WHERE id=?",b.member);
        error(save(b,3,true),403,"NEW_TRADE_NOT_ALLOWED");ok(save(b,3,false));
        error(other.send("GET","/developer-profiles/"+b.member,null,null,null,false),404,"RESOURCE_NOT_FOUND");
        jdbc.update("UPDATE members SET status='ACTIVE',account_type='ADMIN',auth_version=auth_version+1 WHERE id=?",b.member);
        error(b.send("GET","/members/me/profile",null,null,null,false),401,"AUTHENTICATION_REQUIRED");
        jdbc.update("UPDATE members SET account_type='ADMIN' WHERE id=?",other.member);
        error(other.send("PUT","/members/me/profile",profile(0,true),key(),null,true),401,"AUTHENTICATION_REQUIRED");
        Browser admin=new Browser();admin.csrf();ok(admin.send("POST","/sessions",Map.of("loginId",other.loginId,"password",PASSWORD),null,null,true));admin.csrf();
        error(admin.send("PUT","/members/me/profile",profile(0,true),key(),null,true),403,"ACTION_NOT_ALLOWED");
    }
    @Test void concurrentReplayWritesOnceAndConcurrentEditsDoNotOverwrite()throws Exception {
        Browser b=member();String createKey=key();var pool=Executors.newFixedThreadPool(6);
        try {
            var futures=new ArrayList<Future<HttpResponse<String>>>();
            for(int i=0;i<6;i++)futures.add(pool.submit(()->b.send("PUT","/members/me/profile",profile(0,false),createKey,null,true)));
            JsonNode saved=null;
            for(var f:futures){var response=f.get(30,TimeUnit.SECONDS);ok(response);if(saved==null)saved=data(response);else assertEquals(saved,data(response));}
            assertEquals(1,count("developer_profiles",b.member));assertEquals(1,count("idempotency_keys",b.member));
            var latch=new CountDownLatch(1);
            Callable<HttpResponse<String>> edit=()->{latch.await();return save(b,1,false);};
            var first=pool.submit(edit);var second=pool.submit(edit);latch.countDown();
            assertEquals(List.of(200,409),java.util.stream.Stream.of(first.get(30,TimeUnit.SECONDS),second.get(30,TimeUnit.SECONDS)).map(HttpResponse::statusCode).sorted().toList());
            assertEquals(2,data(b.send("GET","/members/me/profile",null,null,null,false)).path("rowVersion").asLong());assertEquals(2,count("idempotency_keys",b.member));
        } finally {pool.shutdownNow();}
    }
}
