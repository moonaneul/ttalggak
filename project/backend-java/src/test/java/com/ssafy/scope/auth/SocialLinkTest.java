package com.ssafy.scope.auth;

import com.ssafy.scope.common.ApiException;
import java.time.Instant;
import java.util.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.mock.web.*;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.endpoint.OAuth2AuthorizationRequest;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class SocialLinkTest {
    final MemberMapper members = mock(MemberMapper.class);
    final AuthService auth = mock(AuthService.class);
    final SocialSignupService social = new SocialSignupService(members, mock(RegistrationPolicy.class));
    final SocialLinkController links = new SocialLinkController(members, auth, social);
    final MockHttpServletRequest request = new MockHttpServletRequest();
    final SessionActor actor = new SessionActor(14, 2, "USER");
    final Member member = new Member(14, "demo", "테스트", null, "USER", "ACTIVE", 2);

    void identify(SessionActor user) {
        SecurityContextHolder.getContext().setAuthentication(
                UsernamePasswordAuthenticationToken.authenticated(user, null, List.of()));
    }
    @BeforeEach void prepare() {
        identify(actor);
        when(members.findPublic(14)).thenReturn(member);
        when(members.hasLocalPassword(14)).thenReturn(true);
        when(members.lock(14)).thenReturn(member);
        when(auth.authenticate(eq(new AuthDtos.Login("demo", "synthetic")), anyString())).thenReturn(member);
    }
    @AfterEach void clear() { SecurityContextHolder.clearContext(); }
    SocialLinkController.Intent start(String provider) {
        links.start(new SocialLinkController.Start(provider, "synthetic"), request);
        return (SocialLinkController.Intent) request.getSession().getAttribute(SocialLinkController.FLOW);
    }
    SocialLinkController.Confirm proof() {
        var intent = start("naver");
        assertTrue(SocialLinkController.verified(request.getSession(), intent, new SocialSignupService.Identity("naver","test")));
        return new SocialLinkController.Confirm(intent.id(), true);
    }

    @ParameterizedTest @ValueSource(strings={"kakao","naver"})
    void callbackDoesNotReplaceMemberAndOnlyConfirmationBindsProvider(String provider) throws Exception {
        var intent = start(provider);
        var sessions = mock(MemberSession.class);
        var oauth = new SocialOAuth(social, sessions);
        var repository = new SocialOAuth.SocialAuthorizationRequests();
        var response = new MockHttpServletResponse();
        request.setAttribute(SocialOAuth.LINK_INTENT, intent);
        var authorization = OAuth2AuthorizationRequest.authorizationCode()
                .authorizationUri("https://example.test/auth").clientId("test").state("state").build();
        repository.saveAuthorizationRequest(authorization, request, response);
        var callback = new MockHttpServletRequest();
        callback.setSession((MockHttpSession) request.getSession());
        callback.setParameter("state","bad");
        assertNull(repository.removeAuthorizationRequest(callback,response));
        callback.setParameter("state","state");
        assertNotNull(repository.removeAuthorizationRequest(callback,response));
        var principal = new DefaultOAuth2User(List.of(), Map.of("id","subject"),"id");
        oauth.success(callback, response, new OAuth2AuthenticationToken(principal,List.of(),provider));
        assertEquals("/team/#/account?link=confirm", response.getRedirectedUrl());
        verifyNoInteractions(sessions);
        verify(members,never()).insertSocial(anyString(),anyString(),anyLong());
        identify(actor);
        var view = links.view(request).data();
        assertEquals(provider,view.pendingProvider());
        var confirm = new SocialLinkController.Confirm(view.confirmationId(),true);
        assertTrue(links.confirm(confirm,request).data());
        assertThrows(ApiException.class,()->links.confirm(confirm,request));
        verify(members).insertSocial(provider,"subject",14);
        verify(members,never()).insert(anyString(),anyString(),any());
    }
    @Test void invalidLocalPasswordCannotStart() {
        when(auth.authenticate(any(),anyString())).thenThrow(ApiException.unauthorized());
        assertThrows(ApiException.class,()->start("kakao"));
        assertNull(request.getSession().getAttribute(SocialLinkController.FLOW));
    }
    @Test void otherMemberCannotConsumeProof() {
        var proof = proof();
        identify(new SessionActor(15,2,"USER"));
        assertNull(links.view(request).data().confirmationId());
        assertThrows(ApiException.class,()->links.confirm(proof,request));
    }
    @Test void jwtFamilyMustMatch() {
        request.setAttribute(TokenBearerFilter.SESSION_ID,"family-one");
        var proof = proof();
        request.setAttribute(TokenBearerFilter.SESSION_ID,"family-two");
        assertThrows(ApiException.class,()->links.confirm(proof,request));
        request.setAttribute(TokenBearerFilter.SESSION_ID,"family-one");
        assertTrue(links.confirm(proof,request).data());
    }
    @Test void cancellationAndWrongConfirmationAreRejected() {
        var proof = proof();
        assertThrows(ApiException.class,()->links.confirm(new SocialLinkController.Confirm(UUID.randomUUID(),true),request));
        assertThrows(ApiException.class,()->links.confirm(new SocialLinkController.Confirm(proof.confirmationId(),false),request));
        links.cancel(request);
        assertThrows(ApiException.class,()->links.confirm(proof,request));
        verify(members,never()).insertSocial(anyString(),anyString(),anyLong());
    }
    @Test void changedProviderOrExpiredAuthorizationIsRejected() {
        var intent = start("naver");
        var identity = new SocialSignupService.Identity("kakao","test");
        assertFalse(SocialLinkController.verified(request.getSession(),intent,identity));
        var expired = new SocialLinkController.Intent(actor,null,"kakao",UUID.randomUUID(),Instant.EPOCH);
        request.getSession().setAttribute(SocialLinkController.FLOW,expired);
        assertFalse(SocialLinkController.verified(request.getSession(),expired,identity));
    }
    @Test void noTransferOnUniqueKeyConflict() {
        var proof = proof();
        doThrow(new DuplicateKeyException("duplicate")).when(members).insertSocial("naver","test",14);
        assertEquals("SOCIAL_LINK_CONFLICT",assertThrows(ApiException.class,()->links.confirm(proof,request)).code);
        assertNull(links.view(request).data().confirmationId());
    }
    @Test void passwordlessMemberNeedsFreshSocialLogin() {
        when(members.hasLocalPassword(14)).thenReturn(false);
        assertThrows(ApiException.class,()->start("naver"));
        request.getSession().setAttribute(SocialLinkController.RECENT,
                new SocialLinkController.Recent(actor,Instant.now().plusSeconds(100)));
        assertNotNull(start("naver"));
    }
    @Test void revokedOrWithdrawnMemberCannotConnect() {
        var proof = proof();
        when(members.lock(14)).thenReturn(new Member(14,"demo","test",null,"USER","WITHDRAWN",3));
        assertThrows(ApiException.class,()->links.confirm(proof,request));
        verify(members,never()).insertSocial(anyString(),anyString(),anyLong());
    }
    @Test void standaloneSignupBlockedByDefaultAndForApprovedPolicy() {
        for (boolean approved : new boolean[]{false,true}) {
            var policy = mock(RegistrationPolicy.class);
            when(policy.view()).thenReturn(new RegistrationPolicy.View(approved?"APPROVED":"DRAFT",null,null));
            var env = new MockEnvironment();
            if (approved) env.setActiveProfiles("social-signup-test");
            var controller = new SocialSignupController(null,social,null,env,policy);
            assertEquals("SOCIAL_LINK_REQUIRED",assertThrows(ApiException.class,
                    ()->controller.register(null,request,new MockHttpServletResponse())).code);
        }
    }
}
