package com.ssafy.scope.auth;

import com.ssafy.scope.common.ApiException;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpTimeoutException;
import java.nio.channels.UnresolvedAddressException;
import java.time.Instant;
import javax.net.ssl.SSLException;
import java.util.ArrayList;
import java.util.Map;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.*;
import org.springframework.core.env.Environment;
import org.springframework.http.converter.FormHttpMessageConverter;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.endpoint.RestClientAuthorizationCodeTokenResponseClient;
import org.springframework.security.oauth2.client.http.OAuth2ErrorResponseErrorHandler;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.client.registration.*;
import org.springframework.security.oauth2.client.userinfo.DefaultOAuth2UserService;
import org.springframework.security.oauth2.client.web.AuthorizationRequestRepository;
import org.springframework.security.oauth2.client.web.HttpSessionOAuth2AuthorizationRequestRepository;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizedClientRepository;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizationRequestRedirectFilter;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2AuthorizationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.endpoint.DefaultMapOAuth2AccessTokenResponseConverter;
import org.springframework.security.oauth2.core.endpoint.OAuth2AuthorizationRequest;
import org.springframework.security.oauth2.core.http.converter.OAuth2AccessTokenResponseHttpMessageConverter;
import org.springframework.security.config.ObjectPostProcessor;
import org.springframework.security.oauth2.client.web.OAuth2LoginAuthenticationFilter;
import org.springframework.security.web.context.NullSecurityContextRepository;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.client.RestClient;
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
    static final String LINK_INTENT = SocialOAuth.class.getName() + ".LINK_INTENT";
    private static final String SIGNUP_INTENT = SocialOAuth.class.getName() + ".SIGNUP_INTENT";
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
        var tokenClient = tokenClient(RestClient.builder());
        http.oauth2Login(oauth -> oauth
                .authorizationEndpoint(endpoint -> endpoint.baseUri(START)
                        .authorizationRequestRepository(new SocialAuthorizationRequests()))
                .redirectionEndpoint(endpoint -> endpoint.baseUri(CALLBACK + "/*"))
                .tokenEndpoint(endpoint -> endpoint.accessTokenResponseClient(tokenClient))
                .authorizedClientRepository(new DiscardedTokens())
                // Explicit-save configuration assigns the shared session repository during build.
                // Override it on the final OAuth filter. Only MemberSession may persist a member.
                .withObjectPostProcessor(new ObjectPostProcessor<OAuth2LoginAuthenticationFilter>() {
                    @Override
                    public <O extends OAuth2LoginAuthenticationFilter> O postProcess(O filter) {
                        filter.setSecurityContextRepository(new NullSecurityContextRepository());
                        return filter;
                    }
                })
                .userInfoEndpoint(endpoint -> endpoint.userService(userInfo))
                .successHandler(this::success)
                .failureHandler(this::failure));
        http.addFilterBefore(new OncePerRequestFilter() {
            @Override
            protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
                    throws ServletException, IOException {
                String path = request.getRequestURI().substring(request.getContextPath().length());
                if (path.startsWith(START + "/") || path.startsWith(CALLBACK + "/")) {
                    Authentication current = SecurityContextHolder.getContext().getAuthentication();
                    var session = request.getSession(false);
                    boolean starting = path.startsWith(START + "/");
                    boolean linking = starting && "link".equals(request.getParameter("intent"));
                    if (linking) {
                        if (session == null || !(session.getAttribute(SocialLinkController.FLOW) instanceof SocialLinkController.Intent intent)
                                || !intent.until().isAfter(Instant.now()) || !path.equals(START + "/" + intent.provider())) {
                            response.sendRedirect(TEAM + "#/account?link=expired");
                            return;
                        }
                        request.setAttribute(LINK_INTENT, intent);
                    } else if (current != null && current.getPrincipal() instanceof SessionActor
                            && (starting || session == null || !(session.getAttribute(SocialLinkController.FLOW) instanceof SocialLinkController.Intent))) {
                        response.sendRedirect(TEAM);
                        return;
                    }
                    if (path.startsWith(START + "/") && session != null) {
                        session.removeAttribute(SocialSignupController.PENDING_SESSION_KEY);
                        if (!linking) session.removeAttribute(SocialLinkController.FLOW);
                    }
                }
                chain.doFilter(request, response);
            }
        }, OAuth2AuthorizationRequestRedirectFilter.class);
    }

    static RestClientAuthorizationCodeTokenResponseClient tokenClient(RestClient.Builder builder) {
        var standardResponse = new DefaultMapOAuth2AccessTokenResponseConverter();
        var responseConverter = new OAuth2AccessTokenResponseHttpMessageConverter();
        responseConverter.setAccessTokenResponseConverter(parameters -> {
            if (parameters.get("error") instanceof String error) {
                String code = switch (error) {
                    case "invalid_client", "unauthorized_client", "invalid_client_secret",
                         "invalid_grant", "invalid_request", "server_error", "temporarily_unavailable" -> error;
                    default -> "provider_token_error";
                };
                throw new OAuth2AuthorizationException(new OAuth2Error(code));
            }
            return standardResponse.convert(parameters);
        });
        var client = new RestClientAuthorizationCodeTokenResponseClient();
        client.setRestClient(builder.configureMessageConverters(converters -> {
                    converters.addCustomConverter(new FormHttpMessageConverter());
                    converters.addCustomConverter(responseConverter);
                }).defaultStatusHandler(new OAuth2ErrorResponseErrorHandler()).build());
        client.addParametersConverter(grant -> {
            var parameters = new LinkedMultiValueMap<String, String>();
            if ("naver".equals(grant.getClientRegistration().getRegistrationId())) {
                parameters.add("state", grant.getAuthorizationExchange().getAuthorizationRequest().getState());
            }
            return parameters;
        });
        return client;
    }

    private void failure(HttpServletRequest request, HttpServletResponse response, AuthenticationException error)
            throws IOException {
        String reason = failureReason(error);
        String servletPath = request.getServletPath();
        String provider = servletPath.endsWith("/naver") ? "naver"
                : servletPath.endsWith("/kakao") ? "kakao" : "unknown";
        log.warn("Social login stopped: provider={}, stage={}", provider, reason);
        if (request.getAttribute(LINK_INTENT) instanceof SocialLinkController.Intent) {
            response.sendRedirect(TEAM + "#/account?link=failed");
            return;
        }
        response.sendRedirect(TEAM + "?social=" + reason);
    }

    static String failureReason(AuthenticationException failure) {
        String fallback = "failed";
        for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
            if (cause instanceof UnknownHostException || cause instanceof ConnectException
                    || cause instanceof SocketTimeoutException || cause instanceof SSLException
                    || cause instanceof HttpTimeoutException || cause instanceof UnresolvedAddressException) {
                return "network";
            }
            String code = switch (cause) {
                case OAuth2AuthenticationException oauth -> oauth.getError().getErrorCode();
                case OAuth2AuthorizationException oauth -> oauth.getError().getErrorCode();
                default -> "";
            };
            String reason = switch (code) {
                case "access_denied" -> "denied";
                case "authorization_request_not_found", "invalid_state_parameter",
                        "invalid_redirect_uri_parameter" -> "session";
                case "invalid_client", "unauthorized_client", "invalid_client_secret" -> "configuration";
                case "invalid_grant" -> "rejected_code";
                case "invalid_request" -> "token_request";
                case "server_error", "temporarily_unavailable" -> "provider_unavailable";
                case "invalid_token_response", "provider_token_error" -> "token";
                case "invalid_user_info_response" -> "profile";
                default -> "failed";
            };
            if ("token".equals(reason)) fallback = reason;
            else if (!"failed".equals(reason)) return reason;
        }
        return fallback;
    }

    void success(HttpServletRequest request, HttpServletResponse response, Authentication authentication)
            throws IOException {
        // An OAuth assertion alone never becomes a Ttalkkak member session.
        SecurityContextHolder.clearContext();
        try {
            var social = (OAuth2AuthenticationToken) authentication;
            var identity = new SocialSignupService.Identity(social.getAuthorizedClientRegistrationId(), social.getName());
            if (request.getAttribute(LINK_INTENT) instanceof SocialLinkController.Intent intent) {
                boolean valid = SocialLinkController.verified(request.getSession(false), intent, identity);
                response.sendRedirect(TEAM + "#/account?link=" + (valid ? "confirm" : "expired"));
                return;
            }
            var existing = request.getSession(false);
            if (existing != null && existing.getAttribute(SocialLinkController.FLOW) != null) {
                response.sendRedirect(TEAM + "#/account?link=expired");
                return;
            }
            Member member = signup.findAccount(identity);
            boolean registering = Boolean.TRUE.equals(request.getAttribute(SIGNUP_INTENT));
            if (member != null) {
                if (registering) {
                    response.sendRedirect(TEAM + "?social=already_registered");
                    return;
                }
                sessions.start(member, request, response);
                request.getSession().setAttribute(SocialLinkController.RECENT, new SocialLinkController.Recent(
                        new SessionActor(member.id(), member.authVersion(), member.accountType()), Instant.now().plusSeconds(300)));
                response.sendRedirect(TEAM);
                return;
            }
            // Reuse the verified identity only if the visitor chooses to finish signup.
            request.getSession().setAttribute(SocialSignupController.PENDING_SESSION_KEY,
                    new SocialSignupController.Pending(identity, Instant.now().plusSeconds(600)));
            response.sendRedirect(TEAM + (registering ? "?social=signup" : "?social=not_registered"));
        } catch (ApiException exception) {
            log.warn("Social login stopped: stage=account");
            response.sendRedirect(TEAM + "?social=account");
        } catch (IllegalArgumentException exception) {
            log.warn("Social login stopped: stage=profile");
            response.sendRedirect(TEAM + "?social=profile");
        }
    }

    // Bind the button choice to the same server-side authorization request as OAuth state.
    static final class SocialAuthorizationRequests
            implements AuthorizationRequestRepository<OAuth2AuthorizationRequest> {
        private final HttpSessionOAuth2AuthorizationRequestRepository delegate =
                new HttpSessionOAuth2AuthorizationRequestRepository();

        @Override
        public OAuth2AuthorizationRequest loadAuthorizationRequest(HttpServletRequest request) {
            return delegate.loadAuthorizationRequest(request);
        }

        @Override
        public void saveAuthorizationRequest(OAuth2AuthorizationRequest authorization,
                HttpServletRequest request, HttpServletResponse response) {
            if (authorization != null && request.getAttribute(LINK_INTENT) instanceof SocialLinkController.Intent intent) {
                authorization = OAuth2AuthorizationRequest.from(authorization)
                        .attributes(attributes -> attributes.put(LINK_INTENT, intent)).build();
            } else if (authorization != null && "signup".equals(request.getParameter("intent"))) {
                authorization = OAuth2AuthorizationRequest.from(authorization)
                        .attributes(attributes -> attributes.put(SIGNUP_INTENT, true)).build();
            }
            delegate.saveAuthorizationRequest(authorization, request, response);
        }

        @Override
        public OAuth2AuthorizationRequest removeAuthorizationRequest(HttpServletRequest request,
                HttpServletResponse response) {
            var authorization = delegate.removeAuthorizationRequest(request, response);
            if (authorization != null) {
                request.setAttribute(SIGNUP_INTENT, authorization.getAttribute(SIGNUP_INTENT));
                request.setAttribute(LINK_INTENT, authorization.getAttribute(LINK_INTENT));
            }
            return authorization;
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
