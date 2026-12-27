package com.ssafy.scope.auth;

import com.ssafy.scope.common.*;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.util.List;
import org.springframework.dao.DataAccessException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

/** Only registered inside the security chain. Cookie authentication is preserved. */
public class TokenBearerFilter extends OncePerRequestFilter {
    public static final String SESSION_ID=TokenBearerFilter.class.getName()+".session";
    private final TokenSessionService tokens;
    private final ApiErrors errors;
    public TokenBearerFilter(TokenSessionService tokens,ApiErrors errors){this.tokens=tokens;this.errors=errors;}
    @Override protected void doFilterInternal(HttpServletRequest request,HttpServletResponse response,FilterChain chain)throws ServletException,IOException{
        var headers=request.getHeaders("Authorization");String header=headers.hasMoreElements()?headers.nextElement():null;
        if(header!=null){
            try{
                if(headers.hasMoreElements()||!header.startsWith("Bearer ")||header.length()<8)throw ApiException.unauthorized();
                var access=tokens.authenticate(header.substring(7));
                var context=SecurityContextHolder.createEmptyContext();context.setAuthentication(UsernamePasswordAuthenticationToken.authenticated(access.actor(),null,List.of(new SimpleGrantedAuthority("ROLE_"+access.actor().accountType()))));
                SecurityContextHolder.setContext(context);request.setAttribute(SESSION_ID,access.sessionId());
            }catch(ApiException e){SecurityContextHolder.clearContext();errors.write(request,response,e.status,e.code,e.getMessage());return;}
            catch(DataAccessException e){SecurityContextHolder.clearContext();errors.write(request,response,503,"DATABASE_UNAVAILABLE","잠시 후 다시 시도해 주세요.");return;}
        }
        chain.doFilter(request,response);
    }
}
