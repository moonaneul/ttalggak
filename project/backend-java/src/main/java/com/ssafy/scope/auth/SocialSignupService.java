package com.ssafy.scope.auth;

import com.ssafy.scope.common.ApiException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Profile("db")
public class SocialSignupService {
    record Identity(String provider, String subject) {
        @Override public String toString() { return "Identity[redacted]"; }
        Identity {
            if (!("kakao".equals(provider) || "naver".equals(provider))
                    || subject == null || subject.isBlank()
                    || subject.getBytes(StandardCharsets.UTF_8).length > 255) {
                throw new IllegalArgumentException("Invalid social identity");
            }
        }
    }

    private final MemberMapper members;
    private final RegistrationPolicy policy;

    public SocialSignupService(MemberMapper members, RegistrationPolicy policy) {
        this.members = members;
        this.policy = policy;
    }

    java.util.List<String> linkedProviders() {
        return members.linkedProviders(SessionActor.current().memberId());
    }

    Member requireLinkableMember(SessionActor actor) {
        var member = members.findPublic(actor.memberId());
        if (member == null || !member.status().equals("ACTIVE") || member.authVersion() != actor.authVersion()
                || !"USER".equals(member.accountType())) throw ApiException.unauthorized();
        return member;
    }

    Member findAccount(Identity identity) {
        Member member = members.findSocial(identity.provider(), identity.subject());
        if (member != null && !("ACTIVE".equals(member.status()) || "RESTRICTED".equals(member.status()))) {
            throw new ApiException(401, "SOCIAL_ACCOUNT_UNAVAILABLE", "로그인할 수 없는 계정입니다.");
        }
        return member;
    }

    static ApiException conflict() {
        return new ApiException(409, "SOCIAL_LINK_CONFLICT", "이미 연결된 로그인 수단입니다. 기존 연결은 바뀌지 않았어요.");
    }

    @Transactional
    public void link(SessionActor actor, Identity identity) {
        var member = members.lock(actor.memberId());
        if (member == null || member.authVersion() != actor.authVersion()
                || !member.accountType().equals(actor.accountType()) || !"USER".equals(member.accountType())
                || !"ACTIVE".equals(member.status())) throw ApiException.unauthorized();
        try {
            // Both (provider, subject) and (member, provider) are unique in migration 09.
            members.insertSocial(identity.provider(), identity.subject(), member.id());
        } catch (DuplicateKeyException e) {
            throw conflict();
        }
    }

    @Transactional
    public Member register(Identity identity, SocialSignupController.Signup input) {
        if (!input.termsAgreed() || !input.privacyAgreed()) {
            throw new ApiException(400, "SOCIAL_CONSENT_REQUIRED", "필수 약관과 개인정보처리방침에 동의해 주세요.");
        }
        policy.check(input.termsVersion(), input.privacyVersion());
        if (!input.nickname().equals(input.nickname().strip())) {
            throw new ApiException(400, "VALIDATION_FAILED", "닉네임 앞뒤 공백을 제거해 주세요.");
        }
        if (findAccount(identity) != null) {
            throw new ApiException(409, "SOCIAL_ACCOUNT_EXISTS", "이미 가입된 계정입니다. 소셜 로그인을 다시 시작해 주세요.");
        }

        // Retain a unique internal login ID without creating a usable password.
        String loginId = "s_" + UUID.randomUUID().toString().replace("-", "").substring(0, 18);
        try {
            members.insert(loginId, input.nickname(), null);
        } catch (DuplicateKeyException duplicate) {
            if (members.nicknameTaken(input.nickname())) {
                throw new ApiException(409, "NICKNAME_TAKEN", "이미 사용 중인 닉네임입니다.");
            }
            throw duplicate;
        }
        Member member = members.findLogin(loginId);
        try {
            members.insertSocial(identity.provider(), identity.subject(), member.id());
        } catch (DuplicateKeyException duplicate) {
            throw new ApiException(409, "SOCIAL_ACCOUNT_EXISTS", "이미 가입된 소셜 계정입니다.");
        }
        var documents = policy.view();
        members.consent(member.id(), "TERMS", documents.terms().version(), documents.terms().sha256());
        members.consent(member.id(), "PRIVACY", documents.privacy().version(), documents.privacy().sha256());
        return member;
    }
}
