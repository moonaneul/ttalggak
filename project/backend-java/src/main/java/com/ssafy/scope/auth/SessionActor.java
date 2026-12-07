package com.ssafy.scope.auth;
import java.io.Serializable;
import org.springframework.security.core.context.SecurityContextHolder;
import com.ssafy.scope.common.ApiException;
public record SessionActor(long memberId,long authVersion,String accountType) implements Serializable {
 public static SessionActor current(){var a=SecurityContextHolder.getContext().getAuthentication();if(a==null||!a.isAuthenticated()||!(a.getPrincipal() instanceof SessionActor s))throw ApiException.unauthorized();return s;}
}
