package com.ssafy.scope.auth;

import com.ssafy.scope.common.*;
import jakarta.servlet.http.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController @Profile("db") @ConditionalOnProperty(name="app.auth.jwt.enabled",havingValue="true")
@RequestMapping("/api/v1/token-sessions")
public class TokenSessionController {
    public static final String REFRESH_COOKIE="DL_REFRESH";
    public record View(String accessToken,String tokenType,long expiresInSeconds){@Override public String toString(){return "View[redacted]";}}
    public record Logout(@NotNull TokenSessionService.LogoutScope scope) {}
    public record LoggedOut(boolean loggedOut) {}
    private final AuthService auth;
    private final TokenSessionService tokens;
    private final boolean secure;
    private final long refreshSeconds;
    public TokenSessionController(AuthService auth,TokenSessionService tokens,@Value("${server.servlet.session.cookie.secure:false}")boolean secure,@Value("${app.auth.jwt.refresh-seconds}")long refreshSeconds){this.auth=auth;this.tokens=tokens;this.secure=secure;this.refreshSeconds=refreshSeconds;}
    @PostMapping public ApiResponse<View> login(@Valid @RequestBody AuthDtos.Login input,HttpServletRequest r,HttpServletResponse response){
        if(r.getUserPrincipal()!=null)throw new ApiException(409,"ALREADY_AUTHENTICATED","계정을 바꾸려면 먼저 로그아웃해 주세요.");
        var issued=tokens.create(auth.authenticate(input,r.getRemoteAddr()));return result(issued,r,response);
    }
    @PostMapping("/refresh") public ApiResponse<View> refresh(@CookieValue(value=REFRESH_COOKIE,required=false)String refresh,HttpServletRequest r,HttpServletResponse response){
        try{return result(tokens.rotate(refresh),r,response);}catch(TokenSessionService.RejectedRefresh e){clear(response,secure);throw e;}
    }
    @DeleteMapping("/current") public ApiResponse<LoggedOut> logout(@Valid @RequestBody Logout input,HttpServletRequest r,HttpServletResponse response){
        Object session=r.getAttribute(TokenBearerFilter.SESSION_ID);if(!(session instanceof String id))throw ApiException.unauthorized();
        tokens.logout(id,input.scope());clear(response,secure);response.setHeader("Cache-Control","no-store");return ApiResponse.of(new LoggedOut(true),r);
    }
    private ApiResponse<View> result(TokenSessionService.Issued issued,HttpServletRequest r,HttpServletResponse response){
        var cookie=cookie(issued.refreshToken(),secure);cookie.setMaxAge(Math.toIntExact(refreshSeconds));response.addCookie(cookie);
        response.setHeader("Cache-Control","no-store");response.setHeader("Pragma","no-cache");
        return ApiResponse.of(new View(issued.accessToken(),"Bearer",issued.expiresInSeconds()),r);
    }
    public static void clear(HttpServletResponse response,boolean secure){var cookie=cookie("",secure);cookie.setMaxAge(0);response.addCookie(cookie);}
    private static Cookie cookie(String value,boolean secure){var c=new Cookie(REFRESH_COOKIE,value);c.setHttpOnly(true);c.setSecure(secure);c.setAttribute("SameSite","Strict");c.setPath("/api/v1/token-sessions");return c;}
}
