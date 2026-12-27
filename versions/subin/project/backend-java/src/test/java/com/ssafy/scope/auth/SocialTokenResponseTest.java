package com.ssafy.scope.auth;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.client.endpoint.OAuth2AuthorizationCodeGrantRequest;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2AuthorizationException;
import org.springframework.security.oauth2.core.endpoint.OAuth2AuthorizationExchange;
import org.springframework.security.oauth2.core.endpoint.OAuth2AuthorizationRequest;
import org.springframework.security.oauth2.core.endpoint.OAuth2AuthorizationResponse;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import static org.hamcrest.Matchers.containsString;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class SocialTokenResponseTest {
    private static final String TOKEN = "https://nid.naver.com/oauth2.0/token";
    private static final String REDIRECT = "http://localhost:5173/api/v1/social/callback/naver";

    @Test
    void recoversProviderErrorFromAnHttpSuccessEnvelope() {
        var builder = RestClient.builder();
        var server = MockRestServiceServer.bindTo(builder).build();
        var client = SocialOAuth.tokenClient(builder);
        server.expect(requestTo(TOKEN)).andExpect(method(HttpMethod.POST))
                .andExpect(content().string(containsString("state=synthetic-state")))
                .andRespond(withSuccess("""
                        {"error":"invalid_client","error_description":"synthetic provider detail"}
                        """, MediaType.APPLICATION_JSON));
        var error = assertThrows(OAuth2AuthorizationException.class, () -> client.getTokenResponse(grant()));
        assertEquals("configuration", SocialOAuth.failureReason(
                new OAuth2AuthenticationException(error.getError(), error)));
        server.verify();
    }

    @Test
    void stillReadsAccessTokensWithNaverStringExpiry() {
        var builder = RestClient.builder();
        var server = MockRestServiceServer.bindTo(builder).build();
        var client = SocialOAuth.tokenClient(builder);
        server.expect(requestTo(TOKEN)).andRespond(withSuccess("""
                {"access_token":"synthetic-access-token","token_type":"bearer","expires_in":"3600"}
                """, MediaType.APPLICATION_JSON));
        assertEquals("synthetic-access-token", client.getTokenResponse(grant()).getAccessToken().getTokenValue());
        server.verify();
    }

    private OAuth2AuthorizationCodeGrantRequest grant() {
        var registration = ClientRegistration.withRegistrationId("naver").clientId("synthetic-client")
                .clientSecret("synthetic-secret").clientAuthenticationMethod(ClientAuthenticationMethod.CLIENT_SECRET_POST)
                .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
                .authorizationUri("https://nid.naver.com/oauth2.0/authorize").tokenUri(TOKEN).redirectUri(REDIRECT).build();
        var request = OAuth2AuthorizationRequest.authorizationCode().clientId(registration.getClientId())
                .authorizationUri(registration.getProviderDetails().getAuthorizationUri()).redirectUri(REDIRECT)
                .state("synthetic-state").build();
        var response = OAuth2AuthorizationResponse.success("synthetic-code")
                .redirectUri(REDIRECT).state("synthetic-state").build();
        return new OAuth2AuthorizationCodeGrantRequest(registration, new OAuth2AuthorizationExchange(request, response));
    }
}
