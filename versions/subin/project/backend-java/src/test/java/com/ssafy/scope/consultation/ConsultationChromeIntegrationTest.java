package com.ssafy.scope.consultation;

import com.ssafy.scope.draft.DraftHash;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Set;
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
import tools.jackson.databind.JsonNode;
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
    @Autowired DraftHash hashes;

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

    private JsonNode shortRun(long run, long draft, long owner) {
        // Saving answers and applying items both invalidate the preceding success.
        var stored = jdbc.queryForObject("""
            SELECT result_json FROM ai_runs WHERE id=? AND draft_id=? AND requested_by=?
                AND kind='CONSULT' AND status='STALE' AND error_code='DRAFT_CHANGED'
            """, String.class, run, draft, owner);
        assertNotNull(stored);
        var envelope = json.readTree(stored);
        assertEquals("OK", envelope.path("status").asText());
        String request = envelope.path("request_id").asText();
        assertTrue(request.matches("[a-f0-9-]{36}"));
        System.out.println("PERSISTED_SHORT_CONSULT " + request);
        return envelope.path("result");
    }

    private void verifyShortReplies(JsonNode proof, long member, long otherDraft) {
        long draft = proof.path("shortDraftId").asLong();
        var ids = proof.path("shortRuns");
        assertTrue(draft > 0 && draft != otherDraft);
        assertEquals(2, ids.size());
        long first = ids.get(0).asLong(), second = ids.get(1).asLong();
        assertTrue(first > 0 && second > first);
        var questions = shortRun(first, draft, member).path("questions");
        var suggestions = shortRun(second, draft, member).path("suggested_items");
        String raw = jdbc.queryForObject("""
            SELECT content_json FROM project_drafts WHERE id=? AND owner_id=? AND row_version=3
            """, String.class, draft, member);
        assertNotNull(raw);
        var saved = json.readTree(raw);
        assertEquals("NEGOTIABLE", saved.path("budgetMode").asText());
        assertEquals("NEGOTIABLE", saved.path("deadlineMode").asText());
        assertTrue(saved.path("budgetAmountWon").isNull() && saved.path("desiredCompletionDate").isNull());
        var answers = saved.path("consultationAnswers");
        assertEquals(3, answers.size());
        assertEquals(Set.of("네 그랬으면 좋겠어요", "얼마정도 드나요 이정도 만들려면?", "3달 내에 되었으면 좋겠어요"),
            Set.copyOf(answers.valueStream().map(answer -> answer.path("answerText").asText()).toList()));
        for (var answer : answers) {
            assertEquals(first, answer.path("aiRunId").asLong());
            assertTrue(questions.valueStream().anyMatch(q -> q.path("question_id").equals(answer.path("questionId"))
                && q.path("question").equals(answer.path("questionText"))));
        }
        var items = saved.path("items");
        assertEquals(2, items.size());
        for (String key : List.of("budget", "delivery_date")) {
            var item = items.valueStream().filter(i -> key.equals(i.path("itemKey").asText())).findFirst().orElseThrow();
            var suggestion = suggestions.valueStream().filter(i -> key.equals(i.path("item_key").asText())).findFirst().orElseThrow();
            assertEquals("CONDITION", item.path("kind").asText());
            assertEquals("COMMON", item.path("audience").asText());
            assertEquals(key.equals("budget") ? "UNDECIDED" : "KNOWN", item.path("state").asText());
            assertEquals(suggestion.path("title"), item.path("title"));
            assertEquals(suggestion.path("text"), item.path("text"));
            String source = "answer-" + hashes.sha(first + ":q-" + key);
            assertEquals(List.of(source), suggestion.path("source_ids").valueStream().map(JsonNode::asText).toList());
        }
        assertEquals(0, jdbc.queryForObject("SELECT COUNT(*) FROM postings WHERE draft_id=?", Integer.class, draft));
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
                verifyShortReplies(evidence, member, draft);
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
