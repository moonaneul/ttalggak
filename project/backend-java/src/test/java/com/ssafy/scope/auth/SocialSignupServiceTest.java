package com.ssafy.scope.auth;

import com.ssafy.scope.common.ApiException;
import java.net.UnknownHostException;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class SocialSignupServiceTest {
    private final MemberMapper members = mock(MemberMapper.class);
    private final RegistrationPolicy policy = mock(RegistrationPolicy.class);
    private final SocialSignupService service = new SocialSignupService(members, policy);
    private final SocialSignupService.Identity identity = new SocialSignupService.Identity("kakao", "provider-123");

    @Test
    void signupCreatesPasswordlessMemberAndRecordsBothConsents() {
        Member member = new Member(42, "s_internal", "하늘", null, "USER", "ACTIVE", 0);
        when(members.findLogin(anyString())).thenReturn(member);
        when(policy.view()).thenReturn(new RegistrationPolicy.View("DRAFT",
                new RegistrationPolicy.Document("terms-v1", "", "terms-hash"),
                new RegistrationPolicy.Document("privacy-v1", "", "privacy-hash")));

        assertEquals(member, service.register(identity, input(true)));
        verify(members).insert(startsWith("s_"), eq("하늘"), isNull());
        verify(members).insertSocial("kakao", "provider-123", 42);
        verify(members).consent(42, "TERMS", "terms-v1", "terms-hash");
        verify(members).consent(42, "PRIVACY", "privacy-v1", "privacy-hash");
    }

    @Test
    void missingPrivacyConsentCannotCreateAnAccount() {
        assertEquals("SOCIAL_CONSENT_REQUIRED",
                assertThrows(ApiException.class, () -> service.register(identity, input(false))).code);
        verifyNoInteractions(members);
    }

    @Test
    void sameProviderIdentityDoesNotCreateASecondAccount() {
        Member member = new Member(42, "s_internal", "하늘", null, "USER", "ACTIVE", 0);
        when(members.findSocial("kakao", "provider-123")).thenReturn(member);
        assertEquals(member, service.findAccount(identity));
        assertEquals("SOCIAL_ACCOUNT_EXISTS",
                assertThrows(ApiException.class, () -> service.register(identity, input(true))).code);
        verify(members, never()).insert(anyString(), anyString(), any());
    }

    @Test
    void callbackDiagnosticsExposeOnlyKnownFailureCategories() {
        assertEquals("session", SocialOAuth.failureReason(new OAuth2AuthenticationException("invalid_state_parameter")));
        assertEquals("denied", SocialOAuth.failureReason(new OAuth2AuthenticationException("access_denied")));
        assertEquals("failed", SocialOAuth.failureReason(new OAuth2AuthenticationException("untrusted-provider-detail")));
        var dnsFailure = new OAuth2AuthenticationException(new OAuth2Error("invalid_token_response"),
                new UnknownHostException("provider.example"));
        assertEquals("network", SocialOAuth.failureReason(dnsFailure));
    }

    private SocialSignupController.Signup input(boolean privacyAgreed) {
        return new SocialSignupController.Signup("하늘", true, privacyAgreed, "terms-v1", "privacy-v1");
    }
}
