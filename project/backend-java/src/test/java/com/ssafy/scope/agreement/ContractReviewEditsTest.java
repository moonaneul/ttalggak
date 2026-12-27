package com.ssafy.scope.agreement;

import java.util.Map;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

class ContractReviewEditsTest {
    private final JsonMapper json=new JsonMapper();
    private final Map<String,String> terms=Map.of("paymentClause","검수 후 지급");

    @Test void everyActionableCodeHasOneExample() {
        ContractIntelligenceResponseValidator.CLAUSES.forEach((topic,rule) -> {
            for(String code:rule.checks()) {
                if(code.equals("SCOPE_PENDING")) continue;
                var response=json.createObjectNode().put("allowCommit",false);
                response.putObject("clauseReview").put("topic",topic).put("status","FACT_ONLY").put("check",code);
                var checked=ContractReviewEdits.attach(response,terms);
                assertFalse(checked.path("allowCommit").asBoolean());
                assertFalse(checked.path("editSuggestion").path("addition").asText("").isBlank(),code);
            }
        });
    }

    @Test void noSuggestionWithoutVerifiedReviewOrWithIncompleteTerms() {
        for(String state:new String[]{"HELD","NO_MATCH","RUNNING"}) {
            var r=json.createObjectNode();
            r.putObject("clauseReview").put("topic","DEFECT").put("status",state).put("check","FIX_SCOPE");
            assertFalse(ContractReviewEdits.attach(r,terms).has("editSuggestion"));
        }
        var r=json.createObjectNode();
        r.putObject("clauseReview").put("topic","DEFECT").put("status","FACT_ONLY").put("check","FIX_SCOPE");
        assertFalse(ContractReviewEdits.attach(r,Map.of()).has("editSuggestion"));
        assertFalse(ContractReviewEdits.attach(r,Map.of("defectSupportClause",ContractReviewEdits.sentence("FIX_SCOPE"))).has("editSuggestion"));
    }

    @Test void lateNoticeDoesNotReplaceAgreedDeadline() {
        var r=json.createObjectNode();
        r.putObject("paymentReview").put("topic","PAYMENT").put("status","REVIEW_REQUIRED")
            .put("question","지급이 지연되면 어떻게 알리나요?")
            .putObject("timing").putNull("dueDate").put("state","RELATIVE");
        String addition=ContractReviewEdits.attach(r,terms).path("editSuggestion").path("addition").asText();
        assertTrue(addition.contains("사유") && addition.contains("서면") && addition.contains("기존 지급 기한은 유지"));
        assertTrue(ContractReviewEdits.sentence("TRANSFER_INTENT").contains("양도 여부"));
    }

    @Test void noInventedDeadline() {
        var r=json.createObjectNode();
        r.putObject("paymentReview").put("topic","PAYMENT").put("status","REVIEW_REQUIRED")
            .putObject("timing").putNull("dueDate").put("state","NO_DATE_OR_RECOGNIZED_TIMING");
        var suggestion=ContractReviewEdits.attach(r,terms).get("editSuggestion");
        assertEquals("paymentClause",suggestion.get("field").asText());
        assertTrue(suggestion.get("addition").asText().contains("[일수]"));
    }
}
