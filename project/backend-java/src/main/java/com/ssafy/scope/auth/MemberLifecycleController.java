package com.ssafy.scope.auth;

import com.ssafy.scope.common.*;
import jakarta.servlet.http.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.context.annotation.Profile;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler;
import org.springframework.web.bind.annotation.*;

@RestController @Profile("db") @RequestMapping("/api/v1/members/me")
public class MemberLifecycleController {
    public record Nickname(@NotBlank @Size(min=2,max=20)String nickname,@NotBlank @Size(max=20)String expectedNickname) {}
    public record Confirmation(@NotNull @AssertTrue Boolean confirmWithdrawal) {}
    private final MemberLifecycleService service;private final ConcurrentCommandRetry retry;
    public MemberLifecycleController(MemberLifecycleService service,ConcurrentCommandRetry retry){this.service=service;this.retry=retry;}
    @RequestMapping(method={RequestMethod.PUT,RequestMethod.PATCH}) public ApiResponse<AuthDtos.MemberView> nickname(@Valid @RequestBody Nickname input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(retry.run(()->service.nickname(input.nickname(),input.expectedNickname(),key)),r);}
    @GetMapping("/withdrawal") public ApiResponse<MemberLifecycleService.Preview> preview(HttpServletRequest r){return ApiResponse.of(service.preview(),r);}
    @PostMapping("/withdrawal-requests") public ApiResponse<MemberLifecycleService.Preview> request(@Valid @RequestBody Confirmation input,HttpServletRequest r){return ApiResponse.of(service.request(),r);}
    @DeleteMapping public ApiResponse<MemberLifecycleService.Withdrawal> withdraw(@Valid @RequestBody Confirmation input,HttpServletRequest r,HttpServletResponse response){
        var result=retry.run(()->service.withdraw());
        new SecurityContextLogoutHandler().logout(r,response,SecurityContextHolder.getContext().getAuthentication());
        Cookie cookie=new Cookie("JSESSIONID","");cookie.setPath("/");cookie.setMaxAge(0);cookie.setHttpOnly(true);cookie.setSecure(r.getServletContext().getSessionCookieConfig().isSecure());cookie.setAttribute("SameSite","Lax");response.addCookie(cookie);TokenSessionController.clear(response,r.getServletContext().getSessionCookieConfig().isSecure());
        return ApiResponse.of(result,r);
    }
}
