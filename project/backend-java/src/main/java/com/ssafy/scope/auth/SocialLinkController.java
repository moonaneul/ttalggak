package com.ssafy.scope.auth;

import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("db")
@RequestMapping("/api/v1/social/links")
public class SocialLinkController {
    static final String FLOW = SocialLinkController.class.getName() + ".flow";
    static final String RECENT = SocialLinkController.class.getName() + ".recent";
    record Recent(SessionActor actor, Instant until) {}
    record Intent(SessionActor actor, String tokenSession, String provider, UUID id, Instant until) {
        boolean matches(HttpServletRequest request) {
            return until.isAfter(Instant.now()) && actor.equals(SessionActor.current())
                    && Objects.equals(tokenSession, request.getAttribute(TokenBearerFilter.SESSION_ID));
        }
    }
    record Verified(Intent intent, SocialSignupService.Identity identity) {}
    public record View(List<String> linked, String pendingProvider, UUID confirmationId) {}
    public record Start(@NotNull @Pattern(regexp="kakao|naver") String provider, @Size(max=72) String password) {
        @Override public String toString() { return "Start[redacted]"; }
    }
    public record Confirm(@NotNull UUID confirmationId, @NotNull @AssertTrue Boolean agreed) {}
    private final MemberMapper members;
    private final AuthService auth;
    private final SocialSignupService social;
    public SocialLinkController(MemberMapper members, AuthService auth, SocialSignupService social) {
        this.members = members;
        this.auth = auth;
        this.social = social;
    }

    @GetMapping
    public ApiResponse<View> view(HttpServletRequest request) {
        var session = request.getSession(false);
        var flow = session == null ? null : session.getAttribute(FLOW);
        var pending = flow instanceof Verified v && v.intent().matches(request) ? v.intent() : null;
        return ApiResponse.of(new View(members.linkedProviders(SessionActor.current().memberId()),
                pending == null ? null : pending.provider(), pending == null ? null : pending.id()), request);
    }

    @PostMapping("/start")
    public ApiResponse<Boolean> start(@Valid @RequestBody Start body, HttpServletRequest request) {
        var actor = SessionActor.current();
        var session = request.getSession();
        var member = members.findPublic(actor.memberId());
        if (member == null || !member.status().equals("ACTIVE") || member.authVersion() != actor.authVersion()
                || !"USER".equals(member.accountType())) throw ApiException.unauthorized();
        if (members.hasLocalPassword(member.id())) {
            if (body.password() == null || body.password().isBlank())
                throw new ApiException(400, "PASSWORD_REQUIRED", "현재 비밀번호를 입력해 주세요.");
            var checked = auth.authenticate(new AuthDtos.Login(member.loginId(), body.password()), request.getRemoteAddr());
            if (checked.id() != member.id() || checked.authVersion() != actor.authVersion()) throw ApiException.unauthorized();
        } else if (!(session.getAttribute(RECENT) instanceof Recent recent)
                || !recent.actor().equals(actor) || !recent.until().isAfter(Instant.now())) {
            throw new ApiException(403, "REAUTH_REQUIRED", "기존 소셜 계정으로 다시 로그인한 뒤 5분 안에 연결해 주세요.");
        }
        if (members.linkedProviders(member.id()).contains(body.provider())) throw SocialSignupService.conflict();
        session.removeAttribute(SocialSignupController.PENDING_SESSION_KEY);
        session.setAttribute(FLOW, new Intent(actor, (String) request.getAttribute(TokenBearerFilter.SESSION_ID),
                body.provider(), UUID.randomUUID(), Instant.now().plusSeconds(300)));
        return ApiResponse.of(true, request);
    }

    // Called only after Spring has consumed the authorization request and checked its state.
    static boolean verified(HttpSession session, Intent intent, SocialSignupService.Identity identity) {
        if (session == null) return false;
        synchronized (session) {
            if (!intent.equals(session.getAttribute(FLOW)) || !intent.until().isAfter(Instant.now())
                    || !intent.provider().equals(identity.provider())) return false;
            session.setAttribute(FLOW, new Verified(intent, identity));
            return true;
        }
    }

    @PostMapping
    public ApiResponse<Boolean> confirm(@Valid @RequestBody Confirm body, HttpServletRequest request) {
        var session = request.getSession(false);
        if (session == null) throw expired();
        Verified proof;
        synchronized (session) {
            if (!(session.getAttribute(FLOW) instanceof Verified v) || !v.intent().matches(request)
                    || !v.intent().id().equals(body.confirmationId()) || !Boolean.TRUE.equals(body.agreed())) throw expired();
            proof = v;
            session.removeAttribute(FLOW);
            session.removeAttribute(RECENT);
        }
        social.link(proof.intent().actor(), proof.identity());
        return ApiResponse.of(true, request);
    }

    @DeleteMapping("/pending")
    public ApiResponse<Boolean> cancel(HttpServletRequest request) {
        var session = request.getSession(false);
        if (session != null) session.removeAttribute(FLOW);
        return ApiResponse.of(true, request);
    }

    private static ApiException expired() {
        return new ApiException(409, "LINK_EXPIRED", "연결 인증이 만료되었거나 변경됐어요. 다시 시작해 주세요.");
    }
}
