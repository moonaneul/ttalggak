package com.ssafy.scope.agreement;

import com.ssafy.scope.draft.DraftHash;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.time.OffsetDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

class AiMetadataSerializationTest {
    @Test void generatedMetadataUsesOneOrderAndPreservesListsAndOriginalText() {
        var hashes = new DraftHash(JsonMapper.builder().build());
        var first = new LinkedHashMap<String, Object>();
        first.put("targets", List.of("7", "2"));
        first.put("schedule", Map.of("reviewDays", 3, "recheckDays", 2));
        first.put("description", "고객이 적은 원문과 띄어쓰기  유지");
        var reversed = new LinkedHashMap<String, Object>();
        reversed.put("description", first.get("description"));
        reversed.put("schedule", Map.of("recheckDays", 2, "reviewDays", 3));
        reversed.put("targets", first.get("targets"));
        String expected = "{\"description\":\"고객이 적은 원문과 띄어쓰기  유지\",\"schedule\":{\"recheckDays\":2,\"reviewDays\":3},\"targets\":[\"7\",\"2\"]}";
        assertEquals(expected, hashes.canonicalJson(first));
        assertEquals(expected, hashes.canonicalJson(reversed));
        assertEquals(hashes.sha(expected), hashes.canonical(first));
    }

    @Test void confirmedSourceBytesSurviveIndependentJvmStarts() throws Exception {
        String expected = Probe.projection();
        String classpath = System.getProperty("surefire.test.class.path", System.getProperty("java.class.path"));
        for (int start = 0; start < 6; start++) {
            var process = new ProcessBuilder(Path.of(System.getProperty("java.home"), "bin", "java").toString(),
                    "-cp", classpath, Probe.class.getName())
                    .redirectError(ProcessBuilder.Redirect.INHERIT).start();
            try {
                assertTrue(process.waitFor(15, TimeUnit.SECONDS), "Projection child JVM timed out");
                String actual = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
                assertEquals(0, process.exitValue(), actual);
                assertEquals(expected, actual, "Generated source text changed across JVM starts");
            } finally {
                if (process.isAlive()) process.destroyForcibly();
            }
        }
    }

    public static final class Probe {
        static String projection() {
            var json = JsonMapper.builder().build();
            var hashes = new DraftHash(json);
            var contract = json.readTree("""
                {"revisionId":"19","amountWon":1200000,"durationDays":14,
                 "items":[{"requirementId":"7","postingItemId":null,"threadId":null,"replyId":null,
                  "description":"고객은 수업 시작 24시간 전까지 예약을 취소합니다.","scopeType":"INCLUDED",
                  "kind":"FUNCTION","name":"수업 취소"}],"criteria":[],"terms":{"supplement":{}},
                 "scheduleAndReview":{"reviewDays":3,"recheckDays":2}}
                """);
            var confirmed = new AgreementDtos.Confirmed("11", "19", 1, hashes.canonical(contract),
                    OffsetDateTime.parse("2026-12-22T00:00:00Z"), contract, List.of());
            return json.writeValueAsString(new ConfirmedAgreementAiScope(hashes, json).prepare(confirmed));
        }
        public static void main(String[] args) {
            // A redirected Windows console can use a different charset than the parent JVM.
            System.out.writeBytes(projection().getBytes(StandardCharsets.UTF_8));
            System.out.flush();
        }
    }
}
