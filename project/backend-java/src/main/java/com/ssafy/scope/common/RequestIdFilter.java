package com.ssafy.scope.common;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.stereotype.Component;
import org.springframework.core.annotation.Order;
import org.springframework.core.Ordered;
import java.io.IOException;
import java.util.UUID;
@Component @Order(Ordered.HIGHEST_PRECEDENCE)
public class RequestIdFilter extends OncePerRequestFilter {
 private static final String KEY=RequestIdFilter.class.getName();
 public static String id(HttpServletRequest r){Object id=r.getAttribute(KEY);if(id==null){id=UUID.randomUUID().toString();r.setAttribute(KEY,id);}return id.toString();}
 @Override protected void doFilterInternal(HttpServletRequest req,HttpServletResponse res,FilterChain chain)throws ServletException,IOException{
  res.setHeader("X-Request-ID",id(req));chain.doFilter(req,res);
 }
}
