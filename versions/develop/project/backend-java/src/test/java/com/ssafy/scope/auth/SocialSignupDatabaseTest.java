package com.ssafy.scope.auth;

import com.ssafy.scope.profile.ProfilePolicy;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.context.WebApplicationContext;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(properties = {
        "app.ai.worker.enabled=false",
        "app.matching.worker.enabled=false"
})
@ActiveProfiles({"db", "v3", "social-signup-test"})
@EnabledIfEnvironmentVariable(named = "RUN_SOCIAL_DB_INTEGRATION", matches = "true")
@Transactional
class SocialSignupDatabaseTest {
    @Autowired WebApplicationContext context;
    @Autowired FilterChainProxy security;
    @Autowired JsonMapper json;
    @Autowired MemberMapper members;
    @Autowired SocialSignupService social;

    @Test
    void localAndBothProvidersShareOneMemberWithoutTransferringAnotherMembersLogin() {
        String tag = UUID.randomUUID().toString().substring(0, 10);
        members.insert("one_" + tag, "첫" + tag, "synthetic-test-only");
        members.insert("two_" + tag, "둘" + tag, "synthetic-test-only");
        var owner = members.findLogin("one_" + tag);
        var other = members.findLogin("two_" + tag);
        long before = jdbc.queryForObject("SELECT COUNT(*) FROM members", Long.class);
        var actor = new SessionActor(owner.id(), owner.authVersion(), owner.accountType());
        for (String provider : List.of("kakao","naver")) {
            var identity = new SocialSignupService.Identity(provider, "synthetic-" + tag);
            social.link(actor, identity);
            assertEquals(owner.id(), social.findAccount(identity).id());
            var conflict = assertThrows(com.ssafy.scope.common.ApiException.class, () ->
                    social.link(new SessionActor(other.id(), other.authVersion(), other.accountType()), identity));
            assertEquals("SOCIAL_LINK_CONFLICT", conflict.code);
            assertEquals(owner.id(), social.findAccount(identity).id());
        }
        assertEquals(List.of("kakao","naver"), members.linkedProviders(owner.id()));
        assertEquals(before, jdbc.queryForObject("SELECT COUNT(*) FROM members", Long.class));
    }

    @Autowired RegistrationPolicy policy;
    @Autowired JdbcTemplate jdbc;

    @Test
    void ordinarySignupUsesCurrentPrivacyNoticeAndPersistsItsVersionAndHash() throws Exception {
        var mvc = MockMvcBuilders.webAppContextSetup(context).addFilters(security).build();
        var session = new MockHttpSession();
        var csrf = json.readTree(mvc.perform(get("/api/v1/csrf").session(session))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString()).path("data");
        String header = csrf.path("headerName").asString();
        String token = csrf.path("token").asString();
        var documents = policy.view();
        mvc.perform(get("/api/v1/registration-policy"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.privacy.version").value(documents.privacy().version()))
                .andExpect(jsonPath("$.data.privacy.content").value(documents.privacy().content()));
        assertTrue(documents.privacy().content().contains("제공자가 발급한 회원 식별자"));

        String loginId = "test_" + UUID.randomUUID().toString().substring(0, 8);
        var input = new HashMap<>(Map.of("loginId", loginId, "nickname", loginId,
                "password", "Synthetic-registration-test!", "termsVersion", documents.terms().version(),
                "privacyVersion", "dev-v1"));
        mvc.perform(post("/api/v1/members").session(session).header(header, token)
                        .contentType("application/json").content(json.writeValueAsBytes(input)))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.error.code").value("POLICY_VERSION_CHANGED"));
        assertNull(members.findLogin(loginId));

        input.put("privacyVersion", documents.privacy().version());
        mvc.perform(post("/api/v1/members").session(session).header(header, token)
                        .contentType("application/json").content(json.writeValueAsBytes(input)))
                .andExpect(status().isOk());
        assertPrivacyConsent(members.findLogin(loginId).id());
    }

    @ParameterizedTest
    @ValueSource(strings = {"naver", "kakao"})
    void verifiedSocialSignupStartsSessionAndAllowsProfileManagement(String provider) throws Exception {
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
        String taken = "중복" + random;
        members.insert("qa_" + random, taken, null);
        byte[] duplicate = json.writeValueAsBytes(Map.of("nickname", taken, "termsAgreed", true,
                "privacyAgreed", true, "termsVersion", documents.terms().version(),
                "privacyVersion", documents.privacy().version()));
        mvc.perform(post("/api/v1/social/signup").session(session)
                        .header(csrf.path("headerName").asString(), csrf.path("token").asString())
                        .contentType("application/json").content(duplicate))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.error.code").value("NICKNAME_TAKEN"));
        assertNull(members.findSocial(provider, identity.subject()));
        assertNotNull(session.getAttribute(SocialSignupController.PENDING_SESSION_KEY));
        var signup = mvc.perform(post("/api/v1/social/signup").session(session)
                        .header(csrf.path("headerName").asString(), csrf.path("token").asString())
                        .contentType("application/json").content(input))
                .andExpect(status().isOk()).andReturn();
        var account = json.readTree(signup.getResponse().getContentAsString()).path("data");
        assertEquals(nickname, account.path("nickname").asString());
        Member persisted = members.findSocial(identity.provider(), identity.subject());
        assertNotNull(persisted);
        assertNull(persisted.passwordHash());
        assertPrivacyConsent(persisted.id());
        assertNull(session.getAttribute(SocialSignupController.PENDING_SESSION_KEY));
        mvc.perform(get("/api/v1/members/me").session(session)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.memberId").value(account.path("memberId").asString()));
        mvc.perform(get("/api/v1/members/me/profile").session(session)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data").value(org.hamcrest.Matchers.nullValue()));
        var freshCsrf = readData(mvc.perform(get("/api/v1/csrf").session(session))
                .andExpect(status().isOk()).andReturn());
        String header = freshCsrf.path("headerName").asString();
        String token = freshCsrf.path("token").asString();
        var profileInput = Map.of("headline", "시험용 개발자 소개", "bio", "", "field", "WEB", "skills", List.of(),
                "isPublic", false, "matchingOptIn", false, "availableForNewWork", false,
                "expectedRowVersion", 0, "consentVersion", ProfilePolicy.VERSION);
        mvc.perform(put("/api/v1/members/me/profile").session(session).header(header, token)
                        .header("Idempotency-Key", UUID.randomUUID().toString())
                        .contentType("application/json").content(json.writeValueAsBytes(profileInput)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.rowVersion").value(1));

        var experienceInput = new HashMap<String, Object>(Map.of(
                "title", "검증 프로젝트", "roleName", "개발", "summary", "합성 테스트", "ongoing", true,
                "portfolioUrl", "https://example.org/work", "expectedVersion", 1));
        var result = readData(mvc.perform(post("/api/v1/members/me/experiences").session(session).header(header, token)
                        .header("Idempotency-Key", UUID.randomUUID().toString())
                        .contentType("application/json").content(json.writeValueAsBytes(experienceInput)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.profileRowVersion").value(2)).andReturn());
        String experienceId = result.path("experience").path("experienceId").asString();
        experienceInput.put("title", "수정된 검증 프로젝트");
        experienceInput.put("expectedVersion", 0);
        mvc.perform(patch("/api/v1/members/me/experiences/" + experienceId).session(session).header(header, token)
                        .header("Idempotency-Key", UUID.randomUUID().toString())
                        .contentType("application/json").content(json.writeValueAsBytes(experienceInput)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.experience.rowVersion").value(1));
        mvc.perform(delete("/api/v1/members/me/experiences/" + experienceId).session(session).header(header, token)
                        .header("Idempotency-Key", UUID.randomUUID().toString()).header("If-Match", "\"1\""))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.profileRowVersion").value(4));
        mvc.perform(get("/api/v1/members/me/profile").session(session)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.experiences").isEmpty());

    }

    private JsonNode readData(MvcResult result) throws Exception {
        return json.readTree(result.getResponse().getContentAsString()).path("data");
    }

    private void assertPrivacyConsent(long memberId) {
        var document = policy.view().privacy();
        var recorded = jdbc.queryForMap("""
                SELECT policy_version, content_hash
                FROM consent_events
                WHERE member_id = ? AND purpose = 'PRIVACY' AND granted = 1
                """, memberId);
        assertEquals(document.version(), recorded.get("policy_version"));
        assertEquals(document.sha256(), recorded.get("content_hash"));
    }
}
