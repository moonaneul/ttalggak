package com.ssafy.scope.auth;
import com.ssafy.scope.common.*;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.dao.DataAccessException;
import java.io.IOException;
/** Instantiated only inside the security chain, never registered as a servlet filter. */
public class AccountSessionFilter extends OncePerRequestFilter {
 private final MemberMapper members;private final ApiErrors errors;
 public AccountSessionFilter(MemberMapper members,ApiErrors errors){this.members=members;this.errors=errors;}
 @Override protected void doFilterInternal(HttpServletRequest req,HttpServletResponse res,FilterChain chain)throws ServletException,IOException{
  var auth=SecurityContextHolder.getContext().getAuthentication();
  if(auth!=null&&auth.getPrincipal() instanceof SessionActor actor){
   Member m;
   try{m=members.findPublic(actor.memberId());}
   catch(DataAccessException e){errors.write(req,res,503,"DATABASE_UNAVAILABLE","잠시 후 다시 시도해 주세요.");return;}
   if(m==null||m.authVersion()!=actor.authVersion()||!m.accountType().equals(actor.accountType())||!("ACTIVE".equals(m.status())||"RESTRICTED".equals(m.status()))){
    SecurityContextHolder.clearContext();HttpSession s=req.getSession(false);if(s!=null)s.invalidate();
    errors.write(req,res,401,"AUTHENTICATION_REQUIRED","다시 로그인해 주세요.");return;
   }
  }
  chain.doFilter(req,res);
 }
}
