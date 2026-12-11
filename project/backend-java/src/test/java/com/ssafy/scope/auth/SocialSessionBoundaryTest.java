package com.ssafy.scope.auth;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.*;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.mock.web.*;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.OAuth2LoginAuthenticationFilter;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.test.context.junit.jupiter.web.SpringJUnitWebConfig;
import org.springframework.test.util.ReflectionTestUtils;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.mock;

@SpringJUnitWebConfig
class SocialSessionBoundaryTest {
    @Configuration
    @EnableWebSecurity
    static class Config {
        @Bean SocialOAuth oauth() {
            return new SocialOAuth(mock(SocialSignupService.class), mock(MemberSession.class));
        }
        @Bean ClientRegistrationRepository clients(SocialOAuth oauth) {
            return oauth.socialClients(new MockEnvironment()
                    .withProperty("app.social.naver.client-id", "test")
                    .withProperty("app.social.naver.client-secret", "test")
                    .withProperty("app.social.naver.redirect-uri", "http://localhost/api/v1/social/callback/naver"));
        }
        @Bean SecurityFilterChain chain(HttpSecurity http, SocialOAuth oauth) throws Exception {
            http.securityContext(c -> c.requireExplicitSave(true)
                    .securityContextRepository(new HttpSessionSecurityContextRepository()));
            oauth.configure(http);
            return http.build();
        }
    }

    @Autowired SecurityFilterChain chain;

    @ParameterizedTest
    @ValueSource(strings = {"naver", "kakao"})
    void providerCallbackLeavesOnlyPendingIdentity(String provider) {
        var filter = chain.getFilters().stream().filter(OAuth2LoginAuthenticationFilter.class::isInstance)
                .findFirst().orElseThrow();
        var request = new MockHttpServletRequest();
        var principal = new DefaultOAuth2User(List.of(), Map.of("id", "test-subject"), "id");
        var token = new OAuth2AuthenticationToken(principal, List.of(), provider);
        try {
            ReflectionTestUtils.invokeMethod(filter, "successfulAuthentication", request,
                    new MockHttpServletResponse(), new MockFilterChain(), token);
            var session = request.getSession(false);
            assertNotNull(session);
            assertNotNull(session.getAttribute(SocialSignupController.PENDING_SESSION_KEY));
            assertNull(session.getAttribute(HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY),
                    "Provider authentication must not count as a member login");
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
