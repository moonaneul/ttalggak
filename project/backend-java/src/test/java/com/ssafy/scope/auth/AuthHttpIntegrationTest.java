package com.ssafy.scope.auth;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.JsonNode;
import java.net.*;
import java.net.http.*;
import java.util.*;
import java.time.Duration;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_AUTH_INTEGRATION",matches="true")
class AuthHttpIntegrationTest {
 @Value("${local.server.port}")int port;@Autowired JdbcTemplate jdbc;@Autowired PasswordEncoder encoder;@Autowired JsonMapper json;
 static final String PASSWORD="Synthetic-test-password-2026!";String hash;
 @BeforeEach void fixture(){assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class),"Auth tests must use the isolated disposable DB");if(hash==null)hash=encoder.encode(PASSWORD);jdbc.update("UPDATE members SET password_hash=?,status='ACTIVE',auth_version=0 WHERE id IN (10,20)",hash);}

 @Test
 @EnabledIfEnvironmentVariable(named="RUN_TEAM_BROWSER", matches="true")
 void teamBasicChromeAgainstServer() throws Exception {
  var chrome = new ProcessBuilder("node", "tests/team-basic.mjs", "http://127.0.0.1:" + port)
      .directory(Path.of("..", "frontend-vue").toFile()).redirectErrorStream(true).start();
  try {
   assertTrue(chrome.waitFor(125, TimeUnit.SECONDS), "Team browser test timed out");
   var output = new String(chrome.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
   assertEquals(0, chrome.exitValue(), output);
   assertTrue(output.contains("TEAM_BASIC_CHROME_PASS"), output);
   System.out.println(output.strip());
  } finally {
   if (chrome.isAlive()) chrome.destroyForcibly().waitFor(5, TimeUnit.SECONDS);
  }
 }

 class Browser {
  CookieManager cookies=new CookieManager(null,CookiePolicy.ACCEPT_ALL);
  HttpClient http=HttpClient.newBuilder().cookieHandler(cookies).connectTimeout(Duration.ofSeconds(5)).build();String csrf;
  HttpResponse<String> send(String method,String path,Object body,boolean token)throws Exception{
   var b=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1"+path)).timeout(Duration.ofSeconds(10));
   if(token&&csrf!=null)b.header("X-CSRF-TOKEN",csrf);
   b.header("Content-Type","application/json");b.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body)));
   return http.send(b.build(),HttpResponse.BodyHandlers.ofString());
  }
  void csrf()throws Exception{var r=send("GET","/csrf",null,false);assertEquals(200,r.statusCode(),r.body());csrf=node(r).path("data").path("token").asText();assertFalse(csrf.isBlank());}
  String session(){return cookies.getCookieStore().getCookies().stream().filter(c->c.getName().equals("JSESSIONID")).findFirst().orElseThrow().getValue();}
  void login(String id,String password)throws Exception{csrf();var r=send("POST","/sessions",Map.of("loginId",id,"password",password),true);assertEquals(200,r.statusCode(),r.body());csrf();}
 }
 JsonNode node(HttpResponse<String> r)throws Exception{return json.readTree(r.body());}
 String name(){return "u_"+UUID.randomUUID().toString().replace("-","").substring(0,10);}
 Map<String,Object> signup(String name){return Map.of("loginId",name,"nickname",name,"password",PASSWORD,"termsVersion","dev-v1","privacyVersion","dev-v3");}
 Browser registered(String login)throws Exception{Browser b=new Browser();b.csrf();assertEquals(200,b.send("POST","/members",signup(login),true).statusCode());return b;}
 @Test void signupLoginRotationCsrfLogoutAndConsentHashes()throws Exception{
  String login=name();Browser b=registered(login);String oldSession=b.session();String beforeLoginToken=b.csrf;
  var loginResult=b.send("POST","/sessions",Map.of("loginId",login,"password",PASSWORD),true);assertEquals(200,loginResult.statusCode(),loginResult.body());assertNotEquals(oldSession,b.session());
  assertTrue(loginResult.headers().allValues("set-cookie").stream().anyMatch(c->c.contains("HttpOnly")&&c.contains("SameSite=Lax")));
  var data=node(loginResult).path("data");assertTrue(data.path("memberId").isString());assertFalse(loginResult.body().contains("passwordHash"));assertFalse(loginResult.body().contains(PASSWORD));
  String passwordHash=jdbc.queryForObject("SELECT password_hash FROM members WHERE login_id=?",String.class,login);assertNotEquals(PASSWORD,passwordHash);assertTrue(encoder.matches(PASSWORD,passwordHash));
  assertEquals(2,jdbc.queryForObject("SELECT COUNT(*) FROM consent_events WHERE member_id=?",Integer.class,Long.parseLong(data.path("memberId").asText())));
  var policy=node(b.send("GET","/registration-policy",null,false)).path("data");assertEquals(policy.path("terms").path("sha256").asText(),jdbc.queryForObject("SELECT content_hash FROM consent_events WHERE member_id=? AND purpose='TERMS'",String.class,Long.parseLong(data.path("memberId").asText())));
  assertEquals(200,b.send("GET","/members/me",null,false).statusCode());
  assertEquals(403,b.send("DELETE","/sessions/current",null,true).statusCode()); // old pre-login token is invalid
  b.csrf();assertEquals(403,b.send("DELETE","/sessions/current",null,false).statusCode());
  assertEquals(200,b.send("DELETE","/sessions/current",null,true).statusCode());assertEquals(401,b.send("GET","/members/me",null,false).statusCode());
 }
 @Test void rejectsPrivilegeInjectionBadPolicyDuplicateAndUtf8Overflow()throws Exception{
  Browser b=new Browser();b.csrf();String login=name();var elevated=new HashMap<String,Object>(signup(login));elevated.put("accountType","ADMIN");
  assertEquals(400,b.send("POST","/members",elevated,true).statusCode());assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM members WHERE login_id=?",Integer.class,login));
  var stale=new HashMap<String,Object>(signup(login));stale.put("termsVersion","outdated");assertEquals(409,b.send("POST","/members",stale,true).statusCode());
  var overflow=new HashMap<String,Object>(signup(login));overflow.put("password","한".repeat(25));assertEquals(400,b.send("POST","/members",overflow,true).statusCode());
  assertEquals(200,b.send("POST","/members",signup(login),true).statusCode());assertEquals(409,b.send("POST","/members",signup(login),true).statusCode());
  assertEquals("USER",jdbc.queryForObject("SELECT account_type FROM members WHERE login_id=?",String.class,login));
 }
 @Test void passwordChangeRevokesAllExistingSessions()throws Exception{
  String login=name();Browser a=registered(login),b=new Browser();a.login(login,PASSWORD);b.login(login,PASSWORD);
  var r=a.send("PUT","/members/me/password",Map.of("currentPassword",PASSWORD,"newPassword",PASSWORD+"-new"),true);assertEquals(200,r.statusCode(),r.body());
  assertEquals(401,a.send("GET","/members/me",null,false).statusCode());assertEquals(401,b.send("GET","/members/me",null,false).statusCode());
  Browser c=new Browser();c.csrf();assertEquals(401,c.send("POST","/sessions",Map.of("loginId",login,"password",PASSWORD),true).statusCode());c.login(login,PASSWORD+"-new");
 }
 @Test void workspaceAccessIsScopedAndRestrictedUsersKeepExistingWork()throws Exception{
  Browser owner=new Browser(),dev=new Browser();owner.login("fixture_owner",PASSWORD);dev.login("fixture_dev",PASSWORD);
  var view=node(owner.send("GET","/workspaces/1",null,false)).path("data");assertEquals("CLIENT",view.path("mySide").asText());assertEquals("DEVELOPER",node(dev.send("GET","/workspaces/1",null,false)).path("data").path("mySide").asText());
  jdbc.update("UPDATE members SET status='RESTRICTED' WHERE id=10");assertEquals(200,owner.send("GET","/workspaces/1",null,false).statusCode());
  String login=name();Browser outsider=registered(login);outsider.login(login,PASSWORD);assertEquals(404,outsider.send("GET","/workspaces/1",null,false).statusCode());assertEquals(404,outsider.send("GET","/workspaces/999999",null,false).statusCode());assertEquals(403,outsider.send("GET","/admin/not-implemented",null,false).statusCode());
  jdbc.update("UPDATE members SET account_type='ADMIN',auth_version=auth_version+1 WHERE login_id=?",login);assertEquals(401,outsider.send("GET","/members/me",null,false).statusCode());Browser admin=new Browser();admin.login(login,PASSWORD);assertEquals(404,admin.send("GET","/workspaces/1",null,false).statusCode());
 }
 @Test void lockWithdrawalAndAuthVersionRevokeExistingSessions()throws Exception{
  for(String status:List.of("LOCKED","WITHDRAWN")){Browser b=new Browser();b.login("fixture_owner",PASSWORD);jdbc.update("UPDATE members SET status=? WHERE id=10",status);assertEquals(401,b.send("GET","/members/me",null,false).statusCode());Browser c=new Browser();c.csrf();var denied=c.send("POST","/sessions",Map.of("loginId","fixture_owner","password",PASSWORD),true);assertEquals(401,denied.statusCode());assertEquals("INVALID_CREDENTIALS",node(denied).path("error").path("code").asText());jdbc.update("UPDATE members SET status='ACTIVE' WHERE id=10");}
  Browser b=new Browser();b.login("fixture_dev",PASSWORD);jdbc.update("UPDATE members SET auth_version=auth_version+1 WHERE id=20");assertEquals(401,b.send("GET","/members/me",null,false).statusCode());
 }
 @Test void badCredentialsAreUniformAndLoginAttemptsAreLimited()throws Exception{
  Browser b=new Browser();b.csrf();String unknown=name();String message=null;
  for(int i=0;i<5;i++){var r=b.send("POST","/sessions",Map.of("loginId",unknown,"password","Wrong-test-password"),true);assertEquals(401,r.statusCode());message=node(r).path("error").path("message").asText();}
  assertEquals(429,b.send("POST","/sessions",Map.of("loginId",unknown,"password",PASSWORD),true).statusCode());
  var existing=b.send("POST","/sessions",Map.of("loginId","fixture_dev","password","Wrong-test-password"),true);assertEquals(401,existing.statusCode());assertEquals(message,node(existing).path("error").path("message").asText());assertFalse(existing.body().contains("password"));
 }
 @Test void corsAndErrorResponsesDoNotExposeHtmlOrPrivateData()throws Exception{
  Browser b=new Browser();var r=b.send("GET","/members/me",null,false);assertEquals(401,r.statusCode());assertEquals(r.headers().firstValue("X-Request-ID").orElseThrow(),node(r).path("meta").path("requestId").asText());
  b.csrf();
  var malformed=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1/sessions")).header("Content-Type","application/json").header("X-CSRF-TOKEN",b.csrf).POST(HttpRequest.BodyPublishers.ofString("{bad-json")).build();
  var invalid=b.http.send(malformed,HttpResponse.BodyHandlers.ofString());assertEquals(400,invalid.statusCode());assertFalse(invalid.body().contains("bad-json"));
  var media=HttpRequest.newBuilder(malformed.uri()).header("Content-Type","text/plain").header("X-CSRF-TOKEN",b.csrf).POST(HttpRequest.BodyPublishers.ofString("private-input")).build();assertEquals(415,b.http.send(media,HttpResponse.BodyHandlers.ofString()).statusCode());
  var allowed=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1/sessions")).header("Origin","http://localhost:5173").header("Access-Control-Request-Method","POST").header("Access-Control-Request-Headers","Content-Type,X-CSRF-TOKEN").method("OPTIONS",HttpRequest.BodyPublishers.noBody()).build();
  var cors=b.http.send(allowed,HttpResponse.BodyHandlers.ofString());assertEquals(200,cors.statusCode());assertEquals("true",cors.headers().firstValue("Access-Control-Allow-Credentials").orElseThrow());
  var forbidden=HttpRequest.newBuilder(allowed.uri()).header("Origin","https://untrusted.invalid").header("Access-Control-Request-Method","POST").method("OPTIONS",HttpRequest.BodyPublishers.noBody()).build();assertEquals(403,b.http.send(forbidden,HttpResponse.BodyHandlers.ofString()).statusCode());
 }
}
