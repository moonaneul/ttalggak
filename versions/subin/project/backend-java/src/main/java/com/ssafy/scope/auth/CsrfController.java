package com.ssafy.scope.auth;
import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.*;
@RestController
public class CsrfController {
 public record View(String headerName,String token){}
 @GetMapping("/api/v1/csrf") public ApiResponse<View> token(CsrfToken token,HttpServletRequest r){return ApiResponse.of(new View(token.getHeaderName(),token.getToken()),r);}
}
