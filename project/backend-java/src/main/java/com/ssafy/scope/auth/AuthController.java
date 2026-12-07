package com.ssafy.scope.auth;
import com.ssafy.scope.common.*;
import jakarta.servlet.http.*;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.security.core.context.*;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler;
import org.springframework.web.bind.annotation.*;
import java.util.List;
import java.util.Map;
@RestController @Profile("db")
public class AuthController {
 private final AuthService service;private final RegistrationPolicy policy;private final SessionAuthenticationStrategy strategy;private final SecurityContextRepository repository;
 public AuthController(AuthService service,RegistrationPolicy policy,SessionAuthenticationStrategy strategy,SecurityContextRepository repository){this.service=service;this.policy=policy;this.strategy=strategy;this.repository=repository;}
 @GetMapping("/api/v1/registration-policy") public ApiResponse<RegistrationPolicy.View> policy(HttpServletRequest r){return ApiResponse.of(policy.view(),r);}
 @PostMapping("/api/v1/members") public ApiResponse<AuthDtos.MemberView> signup(@Valid @RequestBody AuthDtos.Signup input,HttpServletRequest r){if(r.getUserPrincipal()!=null)throw new ApiException(409,"ALREADY_AUTHENTICATED","로그아웃 후 가입해 주세요.");return ApiResponse.of(service.signup(input),r);}
 @PostMapping("/api/v1/sessions") public ApiResponse<AuthDtos.MemberView> login(@Valid @RequestBody AuthDtos.Login input,HttpServletRequest r,HttpServletResponse response){
  if(r.getUserPrincipal()!=null)throw new ApiException(409,"ALREADY_AUTHENTICATED","계정을 바꾸려면 먼저 로그아웃해 주세요.");
  Member m=service.authenticate(input,r.getRemoteAddr());
  var actor=new SessionActor(m.id(),m.authVersion(),m.accountType());
  var authentication=UsernamePasswordAuthenticationToken.authenticated(actor,null,List.of(new SimpleGrantedAuthority("ROLE_"+m.accountType())));
  strategy.onAuthentication(authentication,r,response);
  SecurityContext context=SecurityContextHolder.createEmptyContext();context.setAuthentication(authentication);SecurityContextHolder.setContext(context);repository.saveContext(context,r,response);
  return ApiResponse.of(AuthDtos.MemberView.of(m),r);
 }
 @GetMapping("/api/v1/members/me") public ApiResponse<AuthDtos.MemberView> me(HttpServletRequest r){return ApiResponse.of(service.me(),r);}
 @DeleteMapping("/api/v1/sessions/current") public ApiResponse<Map<String,Boolean>> logout(HttpServletRequest r,HttpServletResponse response){end(r,response);return ApiResponse.of(Map.of("loggedOut",true),r);}
 @PutMapping("/api/v1/members/me/password") public ApiResponse<Map<String,Boolean>> password(@Valid @RequestBody AuthDtos.PasswordChange input,HttpServletRequest r,HttpServletResponse response){service.changePassword(input,r.getRemoteAddr());end(r,response);return ApiResponse.of(Map.of("reauthenticationRequired",true),r);}
 private void end(HttpServletRequest r,HttpServletResponse response){
  new SecurityContextLogoutHandler().logout(r,response,SecurityContextHolder.getContext().getAuthentication());
  Cookie cookie=new Cookie("JSESSIONID","");cookie.setPath(r.getContextPath().isEmpty()?"/":r.getContextPath());cookie.setMaxAge(0);cookie.setHttpOnly(true);cookie.setSecure(r.getServletContext().getSessionCookieConfig().isSecure());cookie.setAttribute("SameSite","Lax");response.addCookie(cookie);
 }
}
