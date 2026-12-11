package com.ssafy.scope.auth;
import java.net.*;import java.net.http.*;import java.time.Duration;import java.util.*;
import org.junit.jupiter.api.*;import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.*;import org.springframework.boot.test.context.SpringBootTest;import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,properties={"spring.profiles.active=db","app.auth.jwt.enabled=true","app.auth.jwt.secret-base64=c3ludGhldGljLW9ubHktcG9saWN5LXNpZ25pbmcta2V5LTIwMjYtMDAx","app.auth.jwt.access-seconds=60","app.auth.jwt.refresh-seconds=3600"})
@org.springframework.test.annotation.DirtiesContext
@EnabledIfEnvironmentVariable(named="RUN_POLICY_INTEGRATION",matches="true")
class AuthCapabilitiesHttpIntegrationTest {
 @Value("${local.server.port}")int port;@Autowired JsonMapper json;@Autowired JdbcTemplate jdbc;
 static final String PASSWORD="Synthetic-ui-only-password!";
 @BeforeEach void isolated(){assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));}
 class Browser {CookieManager cookies=new CookieManager(null,CookiePolicy.ACCEPT_ALL);HttpClient http=HttpClient.newBuilder().cookieHandler(cookies).build();String csrf,login,access;long id;
  HttpResponse<String> call(String method,String path,Object body,boolean bearer,boolean withCsrf)throws Exception{var b=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/v1"+path)).timeout(Duration.ofSeconds(15)).header("Content-Type","application/json");if(bearer)b.header("Authorization","Bearer "+access);if(withCsrf)b.header("X-CSRF-TOKEN",csrf);return http.send(b.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body))).build(),HttpResponse.BodyHandlers.ofString());}
  void csrf()throws Exception{csrf=data(call("GET","/csrf",null,false,false)).path("token").asText();}
  void login()throws Exception{csrf();ok(call("POST","/sessions",Map.of("loginId",login,"password",PASSWORD),false,true));csrf();}
 }
 JsonNode data(HttpResponse<String> r){return json.readTree(r.body()).path("data");}void ok(HttpResponse<String> r){assertEquals(200,r.statusCode(),r.body());}
 Browser register()throws Exception{var b=new Browser();b.csrf();var p=data(b.call("GET","/registration-policy",null,false,false));b.login="ui_"+UUID.randomUUID().toString().replace("-","").substring(0,10);var r=b.call("POST","/members",Map.of("loginId",b.login,"nickname",b.login,"password",PASSWORD,"termsVersion",p.path("terms").path("version").asText(),"privacyVersion",p.path("privacy").path("version").asText()),false,true);ok(r);b.id=data(r).path("memberId").asLong();return b;}
 @Test void anonymousCapabilitiesRevealOnlyAvailability()throws Exception{var b=new Browser();var r=b.call("GET","/auth-capabilities",null,false,false);ok(r);assertTrue(data(r).path("jwtAvailable").asBoolean());assertEquals(1,data(r).size());assertEquals(401,b.call("GET","/members/me/security",null,false,false).statusCode());}
 @Test void accountSecurityDoesNotExposeHashAndHandlesSocialOnlyAccounts()throws Exception{var b=register();b.login();var r=b.call("GET","/members/me/security",null,false,false);ok(r);assertTrue(data(r).path("passwordChangeAvailable").asBoolean());assertEquals(1,data(r).size());jdbc.update("UPDATE members SET password_hash=NULL WHERE id=?",b.id);r=b.call("GET","/members/me/security",null,false,false);ok(r);assertFalse(data(r).path("passwordChangeAvailable").asBoolean());}
 @Test void cookieAllLogoutAlsoRevokesOtherCookieAndJwtLogins()throws Exception{var a=register();a.login();var b=new Browser();b.login=a.login;b.login();var c=new Browser();c.csrf();var token=c.call("POST","/token-sessions",Map.of("loginId",a.login,"password",PASSWORD),false,true);ok(token);c.access=data(token).path("accessToken").asText();ok(a.call("DELETE","/sessions/current?scope=ALL",null,false,true));assertEquals(401,b.call("GET","/members/me",null,false,false).statusCode());assertEquals(401,c.call("GET","/members/me",null,true,false).statusCode());}
}
