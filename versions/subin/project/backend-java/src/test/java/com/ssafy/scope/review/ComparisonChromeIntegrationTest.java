package com.ssafy.scope.review;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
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
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = "spring.profiles.active=db")
@EnabledIfEnvironmentVariable(named = "RUN_COMPARE_REAL_MODEL", matches = "true")
class ComparisonChromeIntegrationTest {
    @Value("${local.server.port}") int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired JsonMapper json;

    @DynamicPropertySource
    static void worker(DynamicPropertyRegistry properties) {
        properties.add("app.ai.base-url", () -> System.getenv("CHANGE_TEST_AI_URL"));
        properties.add("app.ai.service-token", () -> System.getenv("CHANGE_TEST_AI_TOKEN"));
        properties.add("app.ai.snapshot-directory", () -> System.getenv("CONSULT_TEST_SNAPSHOTS"));
        properties.add("app.ai.worker.enabled", () -> true);
        properties.add("app.ai.dispatch-delay-ms", () -> 100);
        properties.add("app.ai.worker-initial-delay-ms", () -> 100);
    }

    @Test
    void comparesTwoRealSubmissionsAndRequiresHumanSelectionAndAgreement() throws Exception {
        assertEquals("ddalkkak_auth_test", jdbc.queryForObject("SELECT DATABASE()", String.class));
        Path output = Files.createTempFile("compare-chrome-", ".log");
        try {
            var browser = new ProcessBuilder("node", "tests/compare-live.mjs", "http://127.0.0.1:" + port)
                .directory(Path.of("..", "frontend-vue").toFile()).redirectErrorStream(true)
                .redirectOutput(output.toFile()).start();
            try {
                assertTrue(browser.waitFor(225, TimeUnit.SECONDS), Files.readString(output));
                String log = Files.readString(output, StandardCharsets.UTF_8);
                assertEquals(0, browser.exitValue(), log);
                String marker = "TEAM_COMPARE_CHROME_PASS ";
                var values = json.readTree(log.lines().filter(line -> line.startsWith(marker)).findFirst().orElseThrow().substring(marker.length()));
                long owner = values.path("owner").asLong();
                var first = persisted(values.path("first").asLong(), owner);
                var second = persisted(values.path("second").asLong(), owner);
                assertEquals(first.get("posting_revision_id"), second.get("posting_revision_id"));
                assertNotEquals(first.get("application_revision_id"), second.get("application_revision_id"));
                assertEquals("MODEL_TIMEOUT", failure(values.path("timeout").asLong()));
                assertEquals("MODEL_UNAVAILABLE", failure(values.path("failure").asLong()));
                assertEquals(1, jdbc.queryForObject("""
                    SELECT COUNT(*) FROM workspaces WHERE id=? AND phase='CLOSED_NORMAL' AND current_revision_id IS NOT NULL
                    """, Integer.class, values.path("workspace").asLong()));
                assertEquals(2, jdbc.queryForObject("""
                    SELECT COUNT(*) FROM document_grants WHERE document_id IN (?, ?) AND share_enabled = 0 AND ai_allowed = 0
                    """, Integer.class, values.path("publicDocument").asLong(), values.path("directDocument").asLong()));
                assertEquals(1, jdbc.queryForObject("""
                    SELECT COUNT(*) FROM project_feedback WHERE id=? AND reported_at IS NOT NULL
                    """, Integer.class, values.path("feedback").asLong()));
                assertTrue(values.path("history").isTextual());
                System.out.println("TEAM_WORKSPACE_CHROME_PASS public and direct documents, history, demo feedback");
                for (var run : java.util.List.of(first, second)) {
                    System.out.println("COMPARE_REAL_MODEL request_id=" + run.get("request_id") + " persisted=true");
                }
                for (var entry : Map.of("CONSULT", "consultation", "RECOMMEND", "recommendation", "CHANGE", "change", "REVIEW_GUIDE", "guide").entrySet()) {
                    String request = jdbc.queryForObject("SELECT request_id FROM ai_runs WHERE id=? AND kind=? AND requested_by=?",
                        String.class, values.path(entry.getValue()).asLong(), entry.getKey(), owner);
                    System.out.println("CHAIN_REAL_MODEL task=" + entry.getKey() + " request_id=" + request);
                }
                System.out.println("TEAM_COMPARE_CHROME_PASS two isolated proposal analyses and human agreement");
                System.out.println("TEAM_AI_CHAIN_PASS completed revision, redelivery, inspection and recorded payment");
            } finally {
                if (browser.isAlive()) browser.destroyForcibly().waitFor(5, TimeUnit.SECONDS);
            }
        } finally {
            Files.deleteIfExists(output);
        }
    }

    private Map<String, Object> persisted(long id, long owner) throws Exception {
        var row = jdbc.queryForMap("""
            SELECT ar.request_id, ar.posting_revision_id, ar.application_revision_id, s.request_object_key
            FROM ai_runs ar JOIN ai_request_snapshots s ON ar.id=s.ai_run_id
            WHERE ar.id=? AND ar.kind='COMPARE' AND ar.requested_by=?
            """, id, owner);
        var request = json.readTree(Files.readString(Path.of(System.getenv("CONSULT_TEST_SNAPSHOTS"))
            .resolve((String) row.get("request_object_key"))));
        String revision = row.get("application_revision_id").toString();
        assertEquals(revision, request.path("payload").path("application_revision_id").asText());
        assertTrue(request.path("sources").valueStream().filter(s -> s.path("source_id").asText().startsWith("application-"))
            .allMatch(s -> s.path("source_id").asText().startsWith("application-" + revision + "-")));
        return row;
    }

    private String failure(long id) {
        return jdbc.queryForObject("SELECT error_code FROM ai_runs WHERE id=? AND kind='COMPARE' AND status='FAILED' AND result_json IS NULL",
            String.class, id);
    }
}
