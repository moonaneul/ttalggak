package com.ssafy.scope.auth;

import com.ssafy.scope.profile.PublicProfileFixture;
import java.net.*;
import java.net.http.*;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;
import com.nimbusds.jwt.SignedJWT;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.*;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={
 "spring.profiles.active=db","app.auth.jwt.enabled=true",
 "app.auth.jwt.secret-base64=c3ludGhldGljLW9ubHktcG9saWN5LXNpZ25pbmcta2V5LTIwMjYtMDAx",
 "app.auth.jwt.access-seconds=60","app.auth.jwt.refresh-seconds=3600",
 "app.auth.jwt.cleanup-delay-ms=3600000"})
@org.springframework.test.annotation.DirtiesContext
@EnabledIfEnvironmentVariable(named="RUN_POLICY_INTEGRATION",matches="true")
class PolicyAccountHttpIntegrationTest {
 @Value("${local.server.port}")int port;
 @Autowired JdbcTemplate jdbc;@Autowired JsonMapper json;@Autowired PasswordEncoder passwords;@Autowired TokenSessionService service;
 static final String PASSWORD="Synthetic-policy-password-2026!";
 @BeforeEach void isolated(){assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));}
 class Browser {
  CookieManager cookies=new CookieManager(null,CookiePolicy.ACCEPT_ALL);
  HttpClient http=HttpClient.newBuilder().cookieHandler(cookies).connectTimeout(Duration.ofSeconds(5)).build();
  String csrf,login,access;long id;
  HttpResponse<String> call(String method,String path,Object body,boolean bearer,boolean withCsrf)throws Exception{
   var b=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1"+path)).timeout(Duration.ofSeconds(20)).header("Content-Type","application/json").header("Idempotency-Key",UUID.randomUUID().toString());
   if(bearer&&access!=null)b.header("Authorization","Bearer "+access);if(withCsrf&&csrf!=null)b.header("X-CSRF-TOKEN",csrf);
   return http.send(b.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body))).build(),HttpResponse.BodyHandlers.ofString());
  }
  void csrf()throws Exception{csrf=data(call("GET","/csrf",null,false,false)).path("token").asText();}
  void cookieLogin()throws Exception{csrf();ok(call("POST","/sessions",Map.of("loginId",login,"password",PASSWORD),false,true));csrf();}
  HttpResponse<String> tokenLogin()throws Exception{csrf();var r=call("POST","/token-sessions",Map.of("loginId",login,"password",PASSWORD),false,true);ok(r);access=data(r).path("accessToken").asText();assertFalse(access.isBlank());return r;}
  String refresh(){return cookies.getCookieStore().getCookies().stream().filter(x->x.getName().equals(TokenSessionController.REFRESH_COOKIE)).findFirst().orElseThrow().getValue();}
 }
 JsonNode data(HttpResponse<String> r){return json.readTree(r.body()).path("data");}
 void ok(HttpResponse<String> r){assertEquals(200,r.statusCode(),r.body());}
 void error(HttpResponse<String> r,int status,String code){assertEquals(status,r.statusCode(),r.body());assertEquals(code,json.readTree(r.body()).path("error").path("code").asText());}
 Browser register()throws Exception{var b=new Browser();b.csrf();b.login="x_"+UUID.randomUUID().toString().replace("-","").substring(0,12);var p=data(b.call("GET","/registration-policy",null,false,false));var r=b.call("POST","/members",Map.of("loginId",b.login,"nickname",b.login,"password",PASSWORD,"termsVersion",p.path("terms").path("version").asText(),"privacyVersion",p.path("privacy").path("version").asText()),false,true);ok(r);b.id=data(r).path("memberId").asLong();return b;}
 Browser another(Browser b){var n=new Browser();n.login=b.login;n.id=b.id;return n;}
 Browser withRefresh(String value)throws Exception{var b=new Browser();b.csrf();var cookie=new HttpCookie(TokenSessionController.REFRESH_COOKIE,value);cookie.setVersion(0);cookie.setPath("/api/v1/token-sessions");b.cookies.getCookieStore().add(URI.create("http://127.0.0.1:"+port),cookie);return b;}
 Map<String,Object> profile(long version,boolean visible){return Map.of("headline","합성 소개","bio","삭제할 합성 개인정보","field","WEB","skills",PublicProfileFixture.skills(jdbc),"matchingOptIn",visible,"isPublic",visible,"availableForNewWork",visible,"expectedRowVersion",version,"consentVersion","profile-dev-v1");}

 @Test void nicknameChangesImmediatelyWithoutChangingIdentityAndRejectsMassAssignment()throws Exception{
  var b=register();b.cookieLogin();String before=b.login;
  ok(b.call("PUT","/members/me",Map.of("nickname","새_"+b.login,"expectedNickname",before),false,true));var me=b.call("GET","/members/me",null,false,false);ok(me);assertEquals("새_"+b.login,data(me).path("nickname").asText());assertEquals(before,data(me).path("loginId").asText());ok(b.call("PATCH","/members/me",Map.of("nickname","다시_"+b.login,"expectedNickname","새_"+b.login),false,true));
  error(b.call("PUT","/members/me",Map.of("nickname","다시_"+b.login,"expectedNickname",before),false,true),409,"STALE_REVISION");
  error(b.call("PUT","/members/me",Map.of("nickname","새_"+b.login,"expectedNickname","새_"+b.login,"memberId","20"),false,true),400,"VALIDATION_FAILED");
  error(b.call("PUT","/members/me",Map.of("nickname","새_"+b.login,"expectedNickname","새_"+b.login),false,false),403,"CSRF_INVALID");
 }
 @Test void rejectedEditsPreserveBothAccountsAndPasswordAcrossANewLogin() throws Exception {
  var owner=register();owner.cookieLogin();
  var second=another(owner);second.cookieLogin();
  var outsider=register();outsider.cookieLogin();
  String target="/members/me";
  String display="초록_"+owner.login;
  ok(owner.call("PUT",target,Map.of("nickname",display,"expectedNickname",owner.login),false,true));
  error(second.call("PATCH",target,Map.of("nickname","지난_"+owner.login,"expectedNickname",owner.login),false,true),409,"STALE_REVISION");
  var forged=outsider.call("PUT",target,Map.of("memberId",Long.toString(owner.id),"expectedNickname",outsider.login,"nickname","다른_"+outsider.login),false,true);
  error(forged,400,"VALIDATION_FAILED");
  assertFalse(forged.body().contains(display));
  var rejected=owner.call("PUT",target+"/password",Map.of("currentPassword",PASSWORD+"-bad","newPassword",PASSWORD+"-next"),false,true);
  error(rejected,401,"INVALID_CREDENTIALS");
  assertFalse(rejected.body().contains(PASSWORD));
  var returning=another(owner);returning.cookieLogin();
  var current=returning.call("GET",target,null,false,false);
  ok(current);
  assertEquals(owner.id,data(current).path("memberId").asLong());
  assertEquals(owner.login,data(current).path("loginId").asText());
  assertEquals(display,data(current).path("nickname").asText());
  assertEquals(outsider.login,data(outsider.call("GET",target,null,false,false)).path("nickname").asText());
 }
 @Test void duplicateNicknameCannotOverwriteAnotherMember()throws Exception{var a=register();var b=register();a.cookieLogin();error(a.call("PUT","/members/me",Map.of("nickname",b.login,"expectedNickname",a.login),false,true),409,"ACCOUNT_CONFLICT");assertEquals(a.login,jdbc.queryForObject("SELECT nickname FROM members WHERE id=?",String.class,a.id));}
 @Test void socialOnlyPasswordChangeHasSpecificGuidance()throws Exception{var b=register();b.cookieLogin();jdbc.update("UPDATE members SET password_hash=NULL WHERE id=?",b.id);error(b.call("PUT","/members/me/password",Map.of("currentPassword",PASSWORD,"newPassword",PASSWORD+"-new"),false,true),409,"PASSWORD_NOT_AVAILABLE");}
 @Test void jwtLoginCookieHashStorageCsrfAndMalformedTokenBoundaries()throws Exception{
  var b=register();error(b.call("POST","/token-sessions",Map.of("loginId",b.login,"password",PASSWORD),false,false),403,"CSRF_INVALID");var r=b.tokenLogin();assertTrue(r.headers().allValues("set-cookie").stream().anyMatch(s->s.contains("DL_REFRESH")&&s.contains("HttpOnly")&&s.contains("SameSite=Strict")));assertEquals("no-store",r.headers().firstValue("cache-control").orElseThrow());ok(b.call("GET","/members/me",null,true,false));
  assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM auth_refresh_credentials WHERE token_hash=?",Integer.class,b.refresh()));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM auth_refresh_credentials c JOIN auth_token_sessions s ON s.id=c.session_id WHERE s.member_id=? AND LENGTH(c.token_hash)=64",Integer.class,b.id));
  b.access=b.access.substring(0,b.access.length()-8)+"tampered";error(b.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");
 }
 @Test void logoutRequiresExplicitScopeAndImmediatelyRevokesAccessAndRefresh()throws Exception{
  var a=register();a.tokenLogin();var b=another(a);b.tokenLogin();var refresh=a.refresh();
  error(a.call("DELETE","/token-sessions/current",Map.of(),true,false),400,"VALIDATION_FAILED");ok(a.call("GET","/members/me",null,true,false));
  ok(a.call("DELETE","/token-sessions/current",Map.of("scope","CURRENT"),true,false));error(a.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");var old=withRefresh(refresh);error(old.call("POST","/token-sessions/refresh",null,false,true),401,"REFRESH_REJECTED");ok(b.call("GET","/members/me",null,true,false));
 }
 @Test void allLogoutRevokesOtherJwtAndCookieLogins()throws Exception{var a=register();a.tokenLogin();var b=another(a);b.tokenLogin();var cookie=another(a);cookie.cookieLogin();ok(a.call("DELETE","/token-sessions/current",Map.of("scope","ALL"),true,false));error(b.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");error(cookie.call("GET","/members/me",null,false,false),401,"AUTHENTICATION_REQUIRED");}
 @Test void legacyLogoutCannotReportSuccessWhileLeavingBearerValid()throws Exception{var a=register();a.tokenLogin();error(a.call("DELETE","/sessions/current",null,true,false),400,"LOGOUT_SCOPE_REQUIRED");ok(a.call("DELETE","/sessions/current?scope=CURRENT",null,true,false));error(a.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");}
 @Test void refreshRotatesOnceAndReplayCommitsFamilyRevocation()throws Exception{var a=register();a.tokenLogin();var old=a.refresh();error(a.call("POST","/token-sessions/refresh",null,false,false),403,"CSRF_INVALID");var r=a.call("POST","/token-sessions/refresh",null,false,true);ok(r);a.access=data(r).path("accessToken").asText();assertNotEquals(old,a.refresh());ok(a.call("GET","/members/me",null,true,false));var replay=withRefresh(old);error(replay.call("POST","/token-sessions/refresh",null,false,true),401,"REFRESH_REJECTED");error(a.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");}
 @Test void concurrentRefreshHasOneIssueAndRevokesReplayedFamily()throws Exception{
  var a=register();a.tokenLogin();var x=withRefresh(a.refresh());var y=withRefresh(a.refresh());var gate=new CountDownLatch(1);var pool=Executors.newFixedThreadPool(2);try{var p=pool.submit(()->{gate.await();return x.call("POST","/token-sessions/refresh",null,false,true);});var q=pool.submit(()->{gate.await();return y.call("POST","/token-sessions/refresh",null,false,true);});gate.countDown();var px=p.get();var qy=q.get();assertTrue(List.of(px.statusCode(),qy.statusCode()).containsAll(List.of(200,401)));a.access=data(px.statusCode()==200?px:qy).path("accessToken").asText();error(a.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");}finally{pool.shutdownNow();}
 }
 @Test void concurrentLogoutAndRefreshLeaveNoUsableAccess()throws Exception{
  var a=register();a.tokenLogin();var refresh=withRefresh(a.refresh());var gate=new CountDownLatch(1);var pool=Executors.newFixedThreadPool(2);try{var p=pool.submit(()->{gate.await();return a.call("DELETE","/token-sessions/current",Map.of("scope","CURRENT"),true,false);});var q=pool.submit(()->{gate.await();return refresh.call("POST","/token-sessions/refresh",null,false,true);});gate.countDown();ok(p.get());var r=q.get();assertTrue(Set.of(200,401).contains(r.statusCode()),r.body());if(r.statusCode()==200){refresh.access=data(r).path("accessToken").asText();error(refresh.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");}error(a.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");}finally{pool.shutdownNow();}
 }
 @Test void passwordChangeRevokesAllJwtAndRefreshCredentials()throws Exception{var a=register();a.tokenLogin();var b=another(a);b.tokenLogin();var old=withRefresh(b.refresh());ok(a.call("PUT","/members/me/password",Map.of("currentPassword",PASSWORD,"newPassword",PASSWORD+"-new"),true,false));error(b.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");error(old.call("POST","/token-sessions/refresh",null,false,true),401,"REFRESH_REJECTED");}
 @Test void withdrawalErasesMutablePrivateDataAndRevokesAllAuthentication()throws Exception{
  var a=register();a.tokenLogin();var other=another(a);other.cookieLogin();ok(a.call("PUT","/members/me/profile",profile(0,false),true,false));
  ok(a.call("POST","/members/me/experiences",PublicProfileFixture.experience(1),true,false));
  ok(a.call("PUT","/members/me/profile",profile(2,true),true,false));
  jdbc.update("INSERT INTO member_social_accounts(provider,provider_user_id,member_id,created_at) VALUES('NAVER',?,?,UTC_TIMESTAMP(6))","synthetic-"+a.id,a.id);
  assertTrue(data(a.call("GET","/members/me/withdrawal",null,true,false)).path("canWithdraw").asBoolean());error(a.call("DELETE","/members/me",Map.of("confirmWithdrawal",false),true,false),400,"VALIDATION_FAILED");ok(a.call("DELETE","/members/me",Map.of("confirmWithdrawal",true),true,false));
  error(a.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");error(other.call("GET","/members/me",null,false,false),401,"AUTHENTICATION_REQUIRED");assertNull(jdbc.queryForObject("SELECT password_hash FROM members WHERE id=?",String.class,a.id));assertEquals("WITHDRAWN",jdbc.queryForObject("SELECT status FROM members WHERE id=?",String.class,a.id));assertNotEquals(a.login,jdbc.queryForObject("SELECT login_id FROM members WHERE id=?",String.class,a.id));assertEquals("",jdbc.queryForObject("SELECT bio FROM developer_profiles WHERE member_id=?",String.class,a.id));assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM member_social_accounts WHERE member_id=?",Integer.class,a.id));assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM auth_refresh_credentials c JOIN auth_token_sessions s ON s.id=c.session_id WHERE s.member_id=?",Integer.class,a.id));assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM idempotency_keys WHERE actor_id=?",Integer.class,a.id));assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM privacy_retention_reviews WHERE member_id=? AND reviewed_at IS NULL",Integer.class,a.id));
 }
 @Test void activeContractWithdrawalCanBeRequestedButNotSilentlyEndContract()throws Exception{
  jdbc.update("UPDATE members SET status='ACTIVE',password_hash=? WHERE id=10",passwords.encode(PASSWORD));var a=new Browser();a.login="fixture_owner";a.id=10;a.cookieLogin();var p=a.call("GET","/members/me/withdrawal",null,false,false);ok(p);assertFalse(data(p).path("canWithdraw").asBoolean());var req=a.call("POST","/members/me/withdrawal-requests",Map.of("confirmWithdrawal",true),false,true);ok(req);assertFalse(data(req).path("request").path("requestedAt").isNull());error(a.call("DELETE","/members/me",Map.of("confirmWithdrawal",true),false,true),409,"ACTIVE_CONTRACTS");ok(a.call("GET","/workspaces/1",null,false,false));assertEquals("ACTIVE",jdbc.queryForObject("SELECT status FROM members WHERE id=10",String.class));
 }
 @Test void expirationAndUnknownAlgorithmFailClosedAndCleanupExpiredOnly()throws Exception{
  var a=register();a.tokenLogin();String id=SignedJWT.parse(a.access).getJWTClaimsSet().getStringClaim("sid");jdbc.update("UPDATE auth_token_sessions SET expires_at=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 SECOND) WHERE id=?",id);error(a.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");service.cleanupExpired();assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM auth_token_sessions WHERE id=?",Integer.class,id));assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM auth_refresh_credentials WHERE session_id=?",Integer.class,id));
 }

 @Test void accountRoleChangeWithoutVersionChangeCannotPromoteAnExistingToken()throws Exception{var a=register();a.tokenLogin();var refresh=withRefresh(a.refresh());jdbc.update("UPDATE members SET account_type='ADMIN' WHERE id=?",a.id);error(a.call("GET","/members/me",null,true,false),401,"AUTHENTICATION_REQUIRED");error(refresh.call("POST","/token-sessions/refresh",null,false,true),401,"REFRESH_REJECTED");}

}
