package com.ssafy.scope;
import com.ssafy.scope.auth.*;
import com.ssafy.scope.common.ApiErrors;
import com.ssafy.scope.document.UploadLimitFilter;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.*;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.security.web.context.*;
import org.springframework.security.web.csrf.*;
import org.springframework.security.web.authentication.session.*;
import org.springframework.security.crypto.password.*;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.web.cors.*;
import java.util.*;
@Configuration @EnableMethodSecurity
public class BootstrapSecurity {
 @Bean UserDetailsService userDetailsService(){return username->{throw new UsernameNotFoundException("Use session API");};}
 @Bean PasswordEncoder passwordEncoder(){return new BCryptPasswordEncoder(12);}
 @Bean SecurityContextRepository securityContextRepository(){return new HttpSessionSecurityContextRepository();}
 @Bean HttpSessionCsrfTokenRepository csrfTokenRepository(){return new HttpSessionCsrfTokenRepository();}
 @Bean SessionAuthenticationStrategy sessionAuthenticationStrategy(HttpSessionCsrfTokenRepository csrf){return new CompositeSessionAuthenticationStrategy(List.of(new ChangeSessionIdAuthenticationStrategy(),new CsrfAuthenticationStrategy(csrf)));}
 @Bean CorsConfigurationSource corsConfigurationSource(@Value("${app.security.allowed-origins:http://localhost:5173,http://127.0.0.1:5173}")String origins){
  var config=new CorsConfiguration();var allowed=Arrays.stream(origins.split(",")).map(String::strip).toList();
  if(allowed.stream().anyMatch(s->s.contains("*")||!s.matches("https?://[^/]+")))throw new IllegalArgumentException("Explicit CORS origins required");
  config.setAllowedOrigins(allowed);config.setAllowCredentials(true);config.setAllowedMethods(List.of("GET","POST","PUT","PATCH","DELETE","OPTIONS"));config.setAllowedHeaders(List.of("Content-Type","X-CSRF-TOKEN","Idempotency-Key","If-Match","Authorization"));config.setExposedHeaders(List.of("X-Request-ID"));
  var source=new UrlBasedCorsConfigurationSource();source.registerCorsConfiguration("/api/**",config);return source;
 }
 @Bean SecurityFilterChain filterChain(HttpSecurity http,SecurityContextRepository repository,HttpSessionCsrfTokenRepository csrf,ApiErrors errors,ObjectProvider<MemberMapper> members,ObjectProvider<SocialOAuth> social,ObjectProvider<TokenSessionService> tokens)throws Exception{
  http.formLogin(AbstractHttpConfigurer::disable).httpBasic(AbstractHttpConfigurer::disable).logout(AbstractHttpConfigurer::disable).requestCache(AbstractHttpConfigurer::disable)
   .cors(c->{}).securityContext(c->c.securityContextRepository(repository).requireExplicitSave(true))
   .csrf(c->c.csrfTokenRepository(csrf).ignoringRequestMatchers(r->r.getAttribute(TokenBearerFilter.SESSION_ID)!=null))
   .exceptionHandling(c->c.authenticationEntryPoint((r,s,e)->errors.write(r,s,401,"AUTHENTICATION_REQUIRED","로그인이 필요합니다."))
    .accessDeniedHandler((r,s,e)->errors.write(r,s,403,e instanceof CsrfException?"CSRF_INVALID":"ACTION_NOT_ALLOWED",e instanceof CsrfException?"화면을 새로고침하고 다시 시도해 주세요.":"이 작업을 할 수 없습니다.")))
   .authorizeHttpRequests(c->c
    .requestMatchers("/api/v1/health","/api/v1/dev/ai-health","/api/v1/csrf","/api/v1/registration-policy","/api/v1/auth-capabilities").permitAll()
    .requestMatchers(org.springframework.http.HttpMethod.GET,"/api/v1/social/status","/api/v1/social/authorization/*","/api/v1/social/callback/*").permitAll()
    .requestMatchers(org.springframework.http.HttpMethod.POST,"/api/v1/members","/api/v1/sessions","/api/v1/token-sessions","/api/v1/token-sessions/refresh","/api/v1/social/signup","/api/v1/social/cancel").permitAll()
    .requestMatchers(org.springframework.http.HttpMethod.GET,"/api/v1/postings","/api/v1/postings/*","/api/v1/reference-projects","/api/v1/reference-projects/*").permitAll()
    .requestMatchers("/api/v1/admin/**").hasRole("ADMIN").anyRequest().authenticated());
  MemberMapper mapper=members.getIfAvailable();if(mapper!=null)http.addFilterBefore(new AccountSessionFilter(mapper,errors),CsrfFilter.class);
  TokenSessionService tokenService=tokens.getIfAvailable();if(tokenService!=null)http.addFilterBefore(new TokenBearerFilter(tokenService,errors),AccountSessionFilter.class);
  http.addFilterAfter(new UploadLimitFilter(errors), CsrfFilter.class);
  SocialOAuth socialLogin=social.getIfAvailable();if(socialLogin!=null)socialLogin.configure(http);
  return http.build();
 }
}
