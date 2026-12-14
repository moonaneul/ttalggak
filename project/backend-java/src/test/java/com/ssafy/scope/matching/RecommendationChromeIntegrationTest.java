package com.ssafy.scope.matching;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = "spring.profiles.active=db")
@EnabledIfEnvironmentVariable(named = "RUN_RECOMMEND_REAL_MODEL", matches = "true")
class RecommendationChromeIntegrationTest {
    @Value("${local.server.port}") int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired JsonMapper json;

    @DynamicPropertySource
    static void worker(DynamicPropertyRegistry properties) {
        properties.add("app.ai.base-url", () -> System.getenv("CHANGE_TEST_AI_URL"));
        properties.add("app.ai.service-token", () -> System.getenv("CHANGE_TEST_AI_TOKEN"));
        properties.add("app.ai.snapshot-directory", () -> System.getenv("CONSULT_TEST_SNAPSHOTS"));
        properties.add("app.ai.worker.enabled", () -> true);
        properties.add("app.ai.consult-worker.enabled", () -> false);
        properties.add("app.ai.compare-worker.enabled", () -> false);
        properties.add("app.ai.change-worker.enabled", () -> false);
        properties.add("app.ai.review-guide-worker.enabled", () -> false);
        properties.add("app.ai.dispatch-delay-ms", () -> 100);
        properties.add("app.ai.worker-initial-delay-ms", () -> 100);
    }

    @Test
    void ownerInvitesOnlyAnEligibleDeveloperAndDeveloperSubmitsAnApplication() throws Exception {
        assertEquals("ddalkkak_auth_test", jdbc.queryForObject("SELECT DATABASE()", String.class));
        Path output = Files.createTempFile("recommend-chrome-", ".log");
        try {
            var browser = new ProcessBuilder("node", "tests/recommend-live.mjs", "http://127.0.0.1:" + port)
                .directory(Path.of("..", "frontend-vue").toFile()).redirectErrorStream(true)
                .redirectOutput(output.toFile()).start();
            try {
                assertTrue(browser.waitFor(145, TimeUnit.SECONDS), "RECOMMEND browser test timed out");
                String log = Files.readString(output, StandardCharsets.UTF_8);
                assertEquals(0, browser.exitValue(), log);
                String marker = "TEAM_RECOMMEND_CHROME_PASS ";
                String proof = log.lines().filter(line -> line.startsWith(marker)).findFirst().orElseThrow();
                var ids = json.readTree(proof.substring(marker.length()));
                long run = ids.path("run").asLong();
                long posting = ids.path("posting").asLong();
                long developer = ids.path("developer").asLong();
                var row = jdbc.queryForMap("""
                    SELECT ar.request_id, ar.result_json, s.request_object_key
                    FROM ai_runs ar JOIN ai_request_snapshots s ON ar.id=s.ai_run_id
                    WHERE ar.id=? AND ar.kind='RECOMMEND' AND ar.status='SUCCEEDED' AND ar.requested_by=?
                    """, run, ids.path("owner").asLong());
                var snapshot = json.readTree(Files.readString(
                    Path.of(System.getenv("CONSULT_TEST_SNAPSHOTS")).resolve((String) row.get("request_object_key"))));
                var candidates = snapshot.path("payload").path("candidates");
                assertEquals(1, candidates.size());
                assertEquals(Long.toString(developer), candidates.get(0).path("member_id").asText());
                assertTrue(json.readTree((String) row.get("result_json")).path("used_source_ids").valueStream()
                    .anyMatch(source -> source.asText().startsWith("experience-")));
                assertEquals(1, jdbc.queryForObject("""
                    SELECT COUNT(*) FROM applications a JOIN invitations i ON i.id=a.source_invitation_id
                    WHERE a.posting_id=? AND a.applicant_id=? AND i.ai_run_id=? AND i.status='APPLIED'
                    """, Integer.class, posting, developer, run));
                assertEquals(1, jdbc.queryForObject("""
                    SELECT COUNT(*) FROM ai_runs WHERE id=? AND kind='RECOMMEND' AND status='STALE'
                    AND error_code='AI_ACCESS_REVOKED' AND result_json IS NULL
                    """, Integer.class, ids.path("revoked").asLong()));
                System.out.println("TEAM_RECOMMEND_CONSENT_PASS separate recommendation revoked and hidden");
                assertEquals("MODEL_TIMEOUT", error(ids.path("timeout").asLong()));
                assertEquals("MODEL_UNAVAILABLE", error(ids.path("failure").asLong()));
                assertEquals(1, jdbc.queryForObject("SELECT COUNT(*) FROM postings WHERE id=? AND status='OPEN'",
                    Integer.class, ids.path("secondPosting").asLong()));
                System.out.println("RECOMMEND_REAL_MODEL request_id=" + row.get("request_id") + " persisted=true");
                System.out.println("TEAM_RECOMMEND_CHROME_PASS eligible evidence, manual invite/application and model failure");
            } finally {
                if (browser.isAlive()) browser.destroyForcibly().waitFor(5, TimeUnit.SECONDS);
            }
        } finally {
            Files.deleteIfExists(output);
        }
    }

    private String error(long id) {
        return jdbc.queryForObject("""
            SELECT error_code FROM ai_runs WHERE id=? AND kind='RECOMMEND' AND status='FAILED' AND result_json IS NULL
            """, String.class, id);
    }
}
