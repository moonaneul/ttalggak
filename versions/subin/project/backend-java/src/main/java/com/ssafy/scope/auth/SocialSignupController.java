package com.ssafy.scope.auth;

import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.annotation.Profile;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("db")
@RequestMapping("/api/v1/social")
public class SocialSignupController {
    static final String PENDING_SESSION_KEY = SocialSignupController.class.getName() + ".PENDING";
    record Pending(SocialSignupService.Identity identity, Instant expiresAt) {}
    public record Status(boolean kakaoEnabled, boolean naverEnabled, String pendingProvider, boolean testSignupEnabled) {}
    public record Signup(@NotBlank @Size(min = 2, max = 20) String nickname,
                         boolean termsAgreed, boolean privacyAgreed,
                         @NotBlank @Size(max = 40) String termsVersion,
                         @NotBlank @Size(max = 40) String privacyVersion) {}

    private final ObjectProvider<ClientRegistrationRepository> registrations;
    private final SocialSignupService signup;
    private final MemberSession sessions;
    private final boolean testSignupEnabled;

    public SocialSignupController(ObjectProvider<ClientRegistrationRepository> registrations,
                                  SocialSignupService signup, MemberSession sessions,
                                  org.springframework.core.env.Environment env, RegistrationPolicy policy) {
        this.testSignupEnabled = env.matchesProfiles("social-signup-test") && "DRAFT".equals(policy.view().status());
        this.registrations = registrations;
        this.signup = signup;
        this.sessions = sessions;
    }

    @GetMapping("/status")
    public ApiResponse<Status> status(HttpServletRequest request) {
        var clients = registrations.getIfAvailable();
        Pending pending = pending(request.getSession(false));
        return ApiResponse.of(new Status(clients != null && clients.findByRegistrationId("kakao") != null,
                clients != null && clients.findByRegistrationId("naver") != null,
                !testSignupEnabled || pending == null ? null : pending.identity().provider(), testSignupEnabled), request);
    }

    @PostMapping("/signup")
    public ApiResponse<AuthDtos.MemberView> register(@Valid @RequestBody Signup input,
            HttpServletRequest request, HttpServletResponse response) {
        if (!testSignupEnabled) {
            throw new ApiException(409, "SOCIAL_LINK_REQUIRED", "기존 회원으로 로그인한 후 회원정보에서 연결해 주세요.");
        }
        if (request.getUserPrincipal() != null) {
            throw new ApiException(409, "ALREADY_AUTHENTICATED", "로그아웃 후 가입해 주세요.");
        }
        var session = request.getSession(false);
        Pending pending = pending(session);
        if (pending == null) {
            throw new ApiException(409, "SOCIAL_SIGNUP_EXPIRED", "소셜 인증을 다시 시작해 주세요.");
        }
        Member member = signup.register(pending.identity(), input);
        session.removeAttribute(PENDING_SESSION_KEY);
        sessions.start(member, request, response);
        return ApiResponse.of(AuthDtos.MemberView.of(member), request);
    }

    @PostMapping("/cancel")
    public ApiResponse<Boolean> cancel(HttpServletRequest request) {
        var session = request.getSession(false);
        if (session != null) session.removeAttribute(PENDING_SESSION_KEY);
        return ApiResponse.of(true, request);
    }

    private static Pending pending(HttpSession session) {
        if (session == null || !(session.getAttribute(PENDING_SESSION_KEY) instanceof Pending value)) {
            return null;
        }
        if (!Instant.now().isBefore(value.expiresAt())) {
            session.removeAttribute(PENDING_SESSION_KEY);
            return null;
        }
        return value;
    }
}
