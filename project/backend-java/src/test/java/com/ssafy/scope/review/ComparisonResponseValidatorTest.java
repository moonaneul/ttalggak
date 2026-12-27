package com.ssafy.scope.review;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ComparisonResponseValidatorTest {
    private final JsonMapper json = JsonMapper.builder().build();
    private final ComparisonResponseValidator validator = new ComparisonResponseValidator(json);

    @Test
    void missingAndUnansweredItemsCannotBecomeExcludedConflictingOrIncluded() {
        for (String answer : new String[]{null, "UNANSWERED"}) {
            var request = request("KNOWN", answer);
            assertDoesNotThrow(() -> verify(request, "NEEDS_CONFIRMATION"));
            for (String status : new String[]{"EXCLUDED", "CONFLICT", "INCLUDED"}) {
                assertThrows(IllegalArgumentException.class, () -> verify(request, status));
            }
        }
    }

    @Test
    void explicitExclusionStillWorksAndAConditionalAnswerCannotBeTreatedAsExcluded() {
        assertDoesNotThrow(() -> verify(request("KNOWN", "EXCLUDED"), "EXCLUDED"));
        assertDoesNotThrow(() -> verify(request("EXCLUDED", null), "EXCLUDED"));
        assertDoesNotThrow(() -> verify(request("EXCLUDED", null), "NEEDS_CONFIRMATION"));
        assertThrows(IllegalArgumentException.class, () -> verify(request("EXCLUDED", null), "CONFLICT"));
        assertThrows(IllegalArgumentException.class, () -> verify(request("KNOWN", "DISCUSS"), "EXCLUDED"));
        assertThrows(IllegalArgumentException.class, () -> verify(request("KNOWN", "INCLUDED"), "EXCLUDED"));
        assertDoesNotThrow(() -> verify(request("KNOWN", "INCLUDED"), "CONFLICT"));
        assertDoesNotThrow(() -> verify(request("KNOWN", "INCLUDED"), "INCLUDED"));
    }

    private JsonNode request(String postingState, String answerState) {
        String answers = answerState == null ? "[]" : "[{\"item_id\":\"1\",\"state\":\"" + answerState + "\"}]";
        return json.readTree("""
            {"schema_version":"java-ai-handoff-v3.0.0","request_id":"comparison-test","context":{},
             "payload":{"posting":{"items":[{"item_id":"1","state":"%s"}]},"answers":%s},
             "sources":[{"source_id":"posting-1"}]}
            """.formatted(postingState, answers));
    }

    private void verify(JsonNode request, String status) {
        var result = json.readTree("""
            {"schema_version":"java-ai-handoff-v3.0.0","request_id":"comparison-test","task":"COMPARE",
             "context_echo":{},"status":"OK","error":null,"warnings":[],"used_source_ids":["posting-1"],
             "result":{"findings":[{"item_id":"1","status":"%s","explanation":"합성 검증",
             "question":null,"source_ids":["posting-1"]}]}}
            """.formatted(status));
        validator.validate(json.writeValueAsBytes(result), request);
    }
}
