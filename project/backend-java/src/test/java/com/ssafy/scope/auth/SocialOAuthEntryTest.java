package com.ssafy.scope.auth;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.endpoint.OAuth2AuthorizationRequest;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class SocialOAuthEntryTest {
    @ParameterizedTest
    @CsvSource({
        "kakao, false, false, /team/?social=not_registered",
        "kakao, false, true, /team/",
        "kakao, true, false, /team/?social=signup",
        "kakao, true, true, /team/?social=already_registered",
        "naver, false, false, /team/?social=not_registered",
        "naver, false, true, /team/",
        "naver, true, false, /team/?social=signup",
        "naver, true, true, /team/?social=already_registered"
    })
    void callbackUsesTheButtonChoiceBoundToTheAuthorizationRequest(
            String provider, boolean registering, boolean registered, String redirect) throws Exception {
        var service = mock(SocialSignupService.class);
        var sessions = mock(MemberSession.class);
        var oauth = new SocialOAuth(service, sessions);
        var repository = new SocialOAuth.SocialAuthorizationRequests();
        var start = new MockHttpServletRequest();
        start.setParameter("intent", registering ? "signup" : "login");
        var authorization = OAuth2AuthorizationRequest.authorizationCode()
                .authorizationUri("https://example.test/authorize")
                .clientId("test-client")
                .state("test-state").build();
        var response = new MockHttpServletResponse();
        repository.saveAuthorizationRequest(authorization, start, response);

        var callback = new MockHttpServletRequest();
        callback.setSession((MockHttpSession) start.getSession(false));
        callback.setParameter("state", "wrong-state");
        assertNull(repository.removeAuthorizationRequest(callback, response));
        callback.setParameter("state", "test-state");
        callback.setParameter("intent", registering ? "login" : "signup");
        assertNotNull(repository.removeAuthorizationRequest(callback, response));
        assertNull(repository.loadAuthorizationRequest(callback));

        var identity = new SocialSignupService.Identity(provider, "test-subject");
        var member = new Member(1, null, "테스트", null, "SOCIAL", "ACTIVE", 0);
        when(service.findAccount(identity)).thenReturn(registered ? member : null);
        var principal = new DefaultOAuth2User(List.of(), Map.of("id", identity.subject()), "id");
        oauth.success(callback, response, new OAuth2AuthenticationToken(principal, List.of(), provider));

        assertEquals(redirect, response.getRedirectedUrl());
        var pending = callback.getSession().getAttribute(SocialSignupController.PENDING_SESSION_KEY);
        if (registering && !registered) {
            assertEquals(identity, assertInstanceOf(SocialSignupController.Pending.class, pending).identity());
        } else {
            assertNull(pending);
        }
        if (registered && !registering) {
            verify(sessions).start(member, callback, response);
        } else {
            verifyNoInteractions(sessions);
        }
    }
}
