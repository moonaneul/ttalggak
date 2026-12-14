package com.ssafy.scope.consultation;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.Stream;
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
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = "spring.profiles.active=db")
@EnabledIfEnvironmentVariable(named = "RUN_CONSULT_REAL_MODEL", matches = "true")
class ConsultationChromeIntegrationTest {
    @Value("${local.server.port}") int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired JsonMapper json;

    @DynamicPropertySource
    static void worker(DynamicPropertyRegistry properties) {
        properties.add("app.ai.base-url", () -> System.getenv("CHANGE_TEST_AI_URL"));
        properties.add("app.ai.service-token", () -> System.getenv("CHANGE_TEST_AI_TOKEN"));
        properties.add("app.ai.snapshot-directory", () -> System.getenv("CONSULT_TEST_SNAPSHOTS"));
        properties.add("app.ai.worker.enabled", () -> true);
        properties.add("app.ai.recommend-worker.enabled", () -> false);
        properties.add("app.ai.compare-worker.enabled", () -> false);
        properties.add("app.ai.dispatch-delay-ms", () -> 100);
        properties.add("app.ai.worker-initial-delay-ms", () -> 100);
    }

    @Test
    void consultationsSaveAnswersAndSelectedItemsBeforeManualPublishing() throws Exception {
        assertEquals("ddalkkak_auth_test", jdbc.queryForObject("SELECT DATABASE()", String.class));
        Path output = Files.createTempFile("consult-chrome-", ".log");
        try {
            var browser = new ProcessBuilder("node", "tests/consult-live.mjs", "http://127.0.0.1:" + port)
                .directory(Path.of("..", "frontend-vue").toFile()).redirectErrorStream(true)
                .redirectOutput(output.toFile()).start();
            try {
                assertTrue(browser.waitFor(130, TimeUnit.SECONDS), "CONSULT browser test timed out");
                String log = Files.readString(output, StandardCharsets.UTF_8);
                assertEquals(0, browser.exitValue(), log);
                String marker = "TEAM_CONSULT_CHROME_PASS ";
                String proof = log.lines().filter(line -> line.startsWith(marker)).findFirst().orElseThrow();
                var evidence = json.readTree(proof.substring(marker.length()));
                assertEquals(4, evidence.path("runs").size());
                long draft = evidence.path("draftId").asLong();
                long member = evidence.path("memberId").asLong();
                List<Long> runIds = Stream.of(0, 1, 2, 3).map(index -> evidence.path("runs").get(index).asLong()).toList();
                assertTrue(draft > 0 && member > 0 && runIds.stream().allMatch(id -> id > 0));
                assertEquals(1, jdbc.queryForObject("""
                    SELECT COUNT(*) FROM postings
                    WHERE owner_id=? AND draft_id=? AND status='OPEN' AND current_revision_id IS NOT NULL
                    """, Integer.class, member, draft));
                for (int index = 0; index < 2; index++) {
                    long id = runIds.get(index);
                    String persisted = jdbc.queryForObject(
                        "SELECT result_json FROM ai_runs WHERE id=? AND draft_id=? AND requested_by=? AND kind='CONSULT'",
                        String.class, id, draft, member);
                    assertNotNull(persisted);
                    String requestId = json.readTree(persisted).path("request_id").asText();
                    assertTrue(requestId.matches("[a-f0-9-]{36}"));
                    assertTrue(jdbc.queryForObject("SELECT COUNT(*) FROM consultation_turns WHERE ai_run_id=?",
                        Integer.class, id) >= 2);
                    System.out.println("CONSULT_REAL_MODEL request_id=" + requestId + " persisted=true");
                }
                for (int index = 2; index < 4; index++) {
                    String error = jdbc.queryForObject("""
                        SELECT error_code FROM ai_runs
                        WHERE id=? AND draft_id=? AND requested_by=? AND kind='CONSULT' AND status='FAILED' AND result_json IS NULL
                        """, String.class, runIds.get(index), draft, member);
                    assertEquals(index == 2 ? "MODEL_TIMEOUT" : "MODEL_UNAVAILABLE", error);
                }
                assertEquals(5, evidence.path("confirmedLongItems").asInt());
                assertTrue(evidence.path("longBriefLength").asInt() >= 900);
                System.out.println("TEAM_CONSULT_LONG_TIMEOUT_PASS five confirmed items and explicit manual publish");
                System.out.println("TEAM_CONSULT_CHROME_PASS two turns, selected apply, timeout, unavailable, explicit publish");
            } finally {
                if (browser.isAlive()) browser.destroyForcibly().waitFor(5, TimeUnit.SECONDS);
            }
        } finally {
            Files.deleteIfExists(output);
        }
    }
}
