package com.ssafy.scope.auth;

import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController @Profile("db")
public class AuthCapabilitiesController {
    public record Capabilities(boolean jwtAvailable) {}
    public record Security(boolean passwordChangeAvailable) {}
    private final ObjectProvider<TokenSessionService> tokens;
    private final AuthService auth;
    public AuthCapabilitiesController(ObjectProvider<TokenSessionService> tokens,AuthService auth){this.tokens=tokens;this.auth=auth;}
    @GetMapping("/api/v1/auth-capabilities") public ApiResponse<Capabilities> capabilities(HttpServletRequest r){return ApiResponse.of(new Capabilities(tokens.getIfAvailable()!=null),r);}
    @GetMapping("/api/v1/members/me/security") public ApiResponse<Security> security(HttpServletRequest r){return ApiResponse.of(new Security(auth.hasLocalPassword()),r);}
}
