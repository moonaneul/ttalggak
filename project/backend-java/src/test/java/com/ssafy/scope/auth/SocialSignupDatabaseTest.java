package com.ssafy.scope.auth;

import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.context.WebApplicationContext;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(properties = {
        "app.ai.worker.enabled=false",
        "app.matching.worker.enabled=false"
})
@ActiveProfiles({"db", "v3"})
@EnabledIfEnvironmentVariable(named = "RUN_SOCIAL_DB_INTEGRATION", matches = "true")
@Transactional
class SocialSignupDatabaseTest {
    @Autowired WebApplicationContext context;
    @Autowired FilterChainProxy security;
    @Autowired JsonMapper json;
    @Autowired MemberMapper members;
    @Autowired RegistrationPolicy policy;

    @ParameterizedTest
    @ValueSource(strings = {"naver", "kakao"})
    void verifiedSocialSignupSavesMemberAndStartsTheExistingSession(String provider) throws Exception {
        var mvc = MockMvcBuilders.webAppContextSetup(context).addFilters(security).build();
        var session = new MockHttpSession();
        String random = UUID.randomUUID().toString().substring(0, 8);
        String nickname = "검증" + random;
        var identity = new SocialSignupService.Identity(provider, "synthetic-" + random);
        session.setAttribute(SocialSignupController.PENDING_SESSION_KEY,
                new SocialSignupController.Pending(identity, Instant.now().plusSeconds(60)));
        var csrf = json.readTree(mvc.perform(get("/api/v1/csrf").session(session))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString()).path("data");
        var documents = policy.view();
        byte[] input = json.writeValueAsBytes(Map.of("nickname", nickname, "termsAgreed", true,
                "privacyAgreed", true, "termsVersion", documents.terms().version(),
                "privacyVersion", documents.privacy().version()));
        var signup = mvc.perform(post("/api/v1/social/signup").session(session)
                        .header(csrf.path("headerName").asString(), csrf.path("token").asString())
                        .contentType("application/json").content(input))
                .andExpect(status().isOk()).andReturn();
        var account = json.readTree(signup.getResponse().getContentAsString()).path("data");
        assertEquals(nickname, account.path("nickname").asString());
        assertNotNull(members.findSocial(identity.provider(), identity.subject()));
        assertNull(session.getAttribute(SocialSignupController.PENDING_SESSION_KEY));
        mvc.perform(get("/api/v1/members/me").session(session)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.memberId").value(account.path("memberId").asString()));
    }
}
