package com.ssafy.scope.auth;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.stereotype.Component;

@Component
public class MemberSession {
    private final SessionAuthenticationStrategy strategy;
    private final SecurityContextRepository repository;

    public MemberSession(SessionAuthenticationStrategy strategy, SecurityContextRepository repository) {
        this.strategy = strategy;
        this.repository = repository;
    }

    public void start(Member member, HttpServletRequest request, HttpServletResponse response) {
        var session = request.getSession(false);
        if (session != null) {
            session.removeAttribute(SocialLinkController.FLOW);
            session.removeAttribute(SocialLinkController.RECENT);
            session.removeAttribute(SocialSignupController.PENDING_SESSION_KEY);
        }
        var actor = new SessionActor(member.id(), member.authVersion(), member.accountType());
        var authentication = UsernamePasswordAuthenticationToken.authenticated(actor, null,
                List.of(new SimpleGrantedAuthority("ROLE_" + member.accountType())));
        strategy.onAuthentication(authentication, request, response);
        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);
        repository.saveContext(context, request, response);
    }
}
