package com.ssafy.scope.auth;

import com.ssafy.scope.common.ApiException;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.URI;
import java.net.UnknownHostException;
import java.time.Instant;
import javax.net.ssl.SSLException;
import java.util.ArrayList;
import java.util.Map;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.*;
import org.springframework.core.env.Environment;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.endpoint.RestClientAuthorizationCodeTokenResponseClient;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.client.registration.*;
import org.springframework.security.oauth2.client.userinfo.DefaultOAuth2UserService;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizedClientRepository;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizationRequestRedirectFilter;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.web.context.NullSecurityContextRepository;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.util.LinkedMultiValueMap;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;

@Configuration(proxyBeanMethods = false)
@Profile("db")
@ConditionalOnProperty(name = "app.social.enabled", havingValue = "true")
public class SocialOAuth {
    private static final Logger log = LoggerFactory.getLogger(SocialOAuth.class);
    private static final String START = "/api/v1/social/authorization";
    private static final String CALLBACK = "/api/v1/social/callback";
    private static final String TEAM = "/team/";
    private final SocialSignupService signup;
    private final MemberSession sessions;

    public SocialOAuth(SocialSignupService signup, MemberSession sessions) {
        this.signup = signup;
        this.sessions = sessions;
    }

    @Bean
    ClientRegistrationRepository socialClients(Environment environment) {
        var clients = new ArrayList<ClientRegistration>();
        register(clients, environment, "kakao", "https://kauth.kakao.com/oauth/",
                "https://kapi.kakao.com/v2/user/me");
        register(clients, environment, "naver", "https://nid.naver.com/oauth2.0/",
                "https://openapi.naver.com/v1/nid/me");
        if (clients.isEmpty()) {
            throw new IllegalArgumentException("Configure at least one social login client");
        }
        return new InMemoryClientRegistrationRepository(clients);
    }

    private void register(ArrayList<ClientRegistration> clients, Environment environment, String provider,
                          String authorizationBase, String profileUri) {
        String prefix = "app.social." + provider + ".";
        String clientId = environment.getProperty(prefix + "client-id", "");
        if (clientId.isBlank()) return;
        String clientSecret = environment.getRequiredProperty(prefix + "client-secret");
        URI redirect = URI.create(environment.getRequiredProperty(prefix + "redirect-uri"));
        boolean local = "localhost".equals(redirect.getHost()) || "127.0.0.1".equals(redirect.getHost());
        if (clientSecret.isBlank() || redirect.getHost() == null || redirect.getUserInfo() != null
                || redirect.getRawQuery() != null || redirect.getRawFragment() != null
                || !(CALLBACK + "/" + provider).equals(redirect.getRawPath())
                || !("https".equals(redirect.getScheme()) || (local && "http".equals(redirect.getScheme())))) {
            throw new IllegalArgumentException("Invalid social login configuration for " + provider);
        }
        clients.add(ClientRegistration.withRegistrationId(provider)
                .clientId(clientId).clientSecret(clientSecret)
                .clientAuthenticationMethod(ClientAuthenticationMethod.CLIENT_SECRET_POST)
                .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
                .authorizationUri(authorizationBase + "authorize")
                .tokenUri(authorizationBase + "token").userInfoUri(profileUri)
                .userNameAttributeName("id").redirectUri(redirect.toString()).build());
    }

    public void configure(HttpSecurity http) throws Exception {
        var userInfo = new DefaultOAuth2UserService();
        userInfo.setAttributesConverter(request -> attributes -> {
            if ("naver".equals(request.getClientRegistration().getRegistrationId())) {
                Object profile = attributes.get("response");
                if (!"00".equals(attributes.get("resultcode"))
                        || !(profile instanceof Map<?, ?> data) || data.get("id") == null) {
                    throw new OAuth2AuthenticationException("invalid_user_info_response");
                }
                return Map.of("id", data.get("id"));
            }
            Object subject = attributes.get("id");
            if (subject == null) throw new OAuth2AuthenticationException("invalid_user_info_response");
            return Map.of("id", subject);
        });
        var tokenClient = new RestClientAuthorizationCodeTokenResponseClient();
        tokenClient.addParametersConverter(grant -> {
            var parameters = new LinkedMultiValueMap<String, String>();
            if ("naver".equals(grant.getClientRegistration().getRegistrationId())) {
                parameters.add("state", grant.getAuthorizationExchange().getAuthorizationRequest().getState());
            }
            return parameters;
        });
        http.oauth2Login(oauth -> oauth
                .authorizationEndpoint(endpoint -> endpoint.baseUri(START))
                .redirectionEndpoint(endpoint -> endpoint.baseUri(CALLBACK + "/*"))
                .tokenEndpoint(endpoint -> endpoint.accessTokenResponseClient(tokenClient))
                .authorizedClientRepository(new DiscardedTokens())
                .securityContextRepository(new NullSecurityContextRepository())
                .userInfoEndpoint(endpoint -> endpoint.userService(userInfo))
                .successHandler(this::success)
                .failureHandler(this::failure));
        http.addFilterBefore(new OncePerRequestFilter() {
            @Override
            protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
                    throws ServletException, IOException {
                String path = request.getServletPath();
                if (path.startsWith(START + "/") || path.startsWith(CALLBACK + "/")) {
                    Authentication current = SecurityContextHolder.getContext().getAuthentication();
                    if (current != null && current.getPrincipal() instanceof SessionActor) {
                        response.sendRedirect(TEAM);
                        return;
                    }
                    if (request.getSession(false) != null) {
                        request.getSession(false).removeAttribute(SocialSignupController.PENDING_SESSION_KEY);
                    }
                }
                chain.doFilter(request, response);
            }
        }, OAuth2AuthorizationRequestRedirectFilter.class);
    }

    private void failure(HttpServletRequest request, HttpServletResponse response, AuthenticationException error)
            throws IOException {
        String reason = failureReason(error);
        String servletPath = request.getServletPath();
        String provider = servletPath.endsWith("/naver") ? "naver"
                : servletPath.endsWith("/kakao") ? "kakao" : "unknown";
        log.warn("Social login stopped: provider={}, stage={}", provider, reason);
        response.sendRedirect(TEAM + "?social=" + reason);
    }

    static String failureReason(AuthenticationException failure) {
        for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
            if (cause instanceof UnknownHostException || cause instanceof ConnectException
                    || cause instanceof SocketTimeoutException || cause instanceof SSLException) {
                return "network";
            }
        }
        if (failure instanceof OAuth2AuthenticationException oauth) {
            return switch (oauth.getError().getErrorCode()) {
                case "access_denied" -> "denied";
                case "authorization_request_not_found", "invalid_state_parameter",
                        "invalid_redirect_uri_parameter" -> "session";
                case "invalid_client", "unauthorized_client", "invalid_client_secret" -> "configuration";
                case "invalid_token_response", "invalid_grant" -> "token";
                case "invalid_user_info_response" -> "profile";
                default -> "failed";
            };
        }
        return "failed";
    }

    private void success(HttpServletRequest request, HttpServletResponse response, Authentication authentication)
            throws IOException {
        // An OAuth assertion alone never becomes a Ttalkkak member session.
        SecurityContextHolder.clearContext();
        try {
            var social = (OAuth2AuthenticationToken) authentication;
            var identity = new SocialSignupService.Identity(social.getAuthorizedClientRegistrationId(), social.getName());
            Member member = signup.findAccount(identity);
            if (member != null) {
                sessions.start(member, request, response);
                response.sendRedirect(TEAM);
                return;
            }
            request.getSession().setAttribute(SocialSignupController.PENDING_SESSION_KEY,
                    new SocialSignupController.Pending(identity, Instant.now().plusSeconds(600)));
            response.sendRedirect(TEAM + "?social=signup");
        } catch (ApiException exception) {
            log.warn("Social login stopped: stage=account");
            response.sendRedirect(TEAM + "?social=account");
        } catch (IllegalArgumentException exception) {
            log.warn("Social login stopped: stage=profile");
            response.sendRedirect(TEAM + "?social=profile");
        }
    }

    private static final class DiscardedTokens implements OAuth2AuthorizedClientRepository {
        @Override
        public <T extends OAuth2AuthorizedClient> T loadAuthorizedClient(String id, Authentication principal,
                HttpServletRequest request) {
            return null;
        }
        @Override
        public void saveAuthorizedClient(OAuth2AuthorizedClient client, Authentication principal,
                HttpServletRequest request, HttpServletResponse response) {
            // The token serves only to fetch the provider identity during this request.
        }
        @Override
        public void removeAuthorizedClient(String id, Authentication principal, HttpServletRequest request,
                HttpServletResponse response) {}
    }
}
