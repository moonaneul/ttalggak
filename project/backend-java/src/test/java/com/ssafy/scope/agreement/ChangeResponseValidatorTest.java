package com.ssafy.scope.agreement;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ChangeResponseValidatorTest {
    private final JsonMapper json = JsonMapper.builder().build();
    private final ChangeResponseValidator validator = new ChangeResponseValidator(json);

    @Test
    void correctionRequiresKnownRequirementAndItsConfirmedEvidence() {
        assertDoesNotThrow(() -> verify("KNOWN", List.of("cancel"), List.of("cancel-source"), "IN_SCOPE_CORRECTION_CANDIDATE"));
        assertDoesNotThrow(() -> verify("KNOWN", List.of("cancel"), List.of("cancel-criterion"), "IN_SCOPE_CORRECTION_CANDIDATE"));
        assertThrows(IllegalArgumentException.class, () -> verify("EXCLUDED", List.of("cancel"), List.of("cancel-source"), "IN_SCOPE_CORRECTION_CANDIDATE"));
        assertThrows(IllegalArgumentException.class, () -> verify("UNDECIDED", List.of("cancel"), List.of("cancel-source"), "IN_SCOPE_CORRECTION_CANDIDATE"));
        assertThrows(IllegalArgumentException.class, () -> verify("KNOWN", List.of("cancel"), List.of("other-source"), "IN_SCOPE_CORRECTION_CANDIDATE"));
        assertThrows(IllegalArgumentException.class, () -> verify("KNOWN", List.of("cancel"), List.of("request-source"), "IN_SCOPE_CORRECTION_CANDIDATE"));
        assertThrows(IllegalArgumentException.class, () -> verify("KNOWN", List.of(), List.of(), "IN_SCOPE_CORRECTION_CANDIDATE"));
    }

    @Test
    void newScopeAndUncertainRequestsMayLackExistingContractEvidence() {
        assertDoesNotThrow(() -> verify("EXCLUDED", List.of(), List.of(), "CONTRACT_CHANGE_CANDIDATE"));
        assertDoesNotThrow(() -> verify("UNDECIDED", List.of(), List.of(), "NEEDS_CLARIFICATION"));
    }

    private void verify(String state, List<String> related, List<String> citations, String classification) {
        JsonNode request = json.valueToTree(Map.of(
            "schema_version", "java-ai-handoff-v3.0.0", "request_id", "test-change", "context", Map.of(),
            "sources", List.of(
                Map.of("source_id", "cancel-source", "role", "CURRENT_CONFIRMED"),
                Map.of("source_id", "cancel-criterion", "role", "CURRENT_CONFIRMED"),
                Map.of("source_id", "other-source", "role", "CURRENT_CONFIRMED"),
                Map.of("source_id", "request-source", "role", "CANDIDATE_UNCONFIRMED")),
            "payload", Map.of("agreement", Map.of("items", List.of(
                Map.of("item_id", "cancel", "state", state, "source_ids", List.of("cancel-source", "request-source"))),
                "criteria", List.of(Map.of("requirement_id", "cancel", "source_ids", List.of("cancel-criterion")))))));
        var result = json.createObjectNode();
        result.put("classification_candidate", classification);
        result.set("related_requirement_ids", json.valueToTree(related));
        result.put("explanation", "검증용 의견");
        result.set("questions", json.valueToTree(List.of("요청 범위를 확인해 주세요.")));
        result.putNull("price_delta");
        result.set("source_ids", json.valueToTree(citations));
        var response = json.createObjectNode();
        response.set("schema_version", request.get("schema_version"));
        response.set("request_id", request.get("request_id"));
        response.put("task", "CHANGE");
        response.set("context_echo", request.get("context"));
        response.put("status", "OK");
        response.set("result", result);
        response.set("used_source_ids", json.valueToTree(citations));
        response.set("warnings", json.createArrayNode());
        response.putNull("error");
        validator.validate(json.writeValueAsBytes(response), request);
    }
}
