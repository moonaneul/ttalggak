package com.ssafy.scope.agreement;

import java.util.Set;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

class ReviewGuideEvidenceTest {
    @Test void changingMapIterationOrderPreservesTheEvidenceButNotAnEditedFact() {
        var hash = new com.ssafy.scope.draft.DraftHash(JsonMapper.builder().build());
        var first = new java.util.LinkedHashMap<String,Object>();
        first.put("row_version", 1);
        first.put("inspection_id", "4");
        first.put("delivery_hash", "sample");
        assertEquals("{\"delivery_hash\":\"sample\",\"inspection_id\":\"4\",\"row_version\":1}",
                hash.canonicalJson(first));
        var second = new java.util.TreeMap<>(first);
        assertEquals(hash.canonicalJson(first), hash.canonicalJson(second));
        second.put("row_version", 2);
        assertNotEquals(hash.canonicalJson(first), hash.canonicalJson(second));
    }

    @Test void envelopeCannotAddPreviousDeliveryToAnOtherwiseValidGuide() {
        var json = JsonMapper.builder().build();
        var request = json.readTree("""
            {"schema_version":"v3","request_id":"one","context":{},
             "sources":[{"source_id":"method"},{"source_id":"delivery-8-correction-1-verification","role":"HISTORICAL_REFERENCE"}],
             "payload":{"delivery":{"delivery_id":"9"},"agreement":{"criteria":[
               {"criterion_id":"c","requirement_id":"r","expected_result":"예약 완료","source_ids":["method"]}]}}}
            """);
        var body = """
            {"schema_version":"v3","request_id":"one","task":"REVIEW_GUIDE","context_echo":{},
             "status":"OK","error":null,"warnings":[],"used_source_ids":["method"],
             "result":{"execution_status":"NOT_EXECUTED","overall_acceptance":"NOT_DECIDED","missing_environment":[],
                       "guide_items":[{"criterion_id":"c","requirement_id":"r","expected_result":"예약 완료",
                                       "steps":["예약 버튼 선택"],"source_ids":["method"]}]}}
            """;
        var validator = new ReviewGuideValidator(json);
        assertNull(validator.validate(body.getBytes(java.nio.charset.StandardCharsets.UTF_8),request).failureCode());
        var added = body.replaceFirst("method", "method\" , \"delivery-8-correction-1-verification");
        assertThrows(IllegalArgumentException.class, () -> validator.validate(added.getBytes(java.nio.charset.StandardCharsets.UTF_8),request));
    }
    @Test void ignoresOtherCriteriaOlderDeliveryAndHistoricalSources() {
        var json = JsonMapper.builder().build();
        var request = json.readTree("""
            {"payload":{"agreement":{"items":[{"item_id":"r","source_ids":["right"]},{"item_id":"s","source_ids":["other"]}]},
            "delivery":{"delivery_id":"9","corrections":[
              {"criterion_id":"1","evidence_source_ids":["delivery-9-correction-5-verification","delivery-8-correction-5-verification","delivery-9-correction-5-work","delivery-9-correction-6-verification"]},
              {"criterion_id":"2","evidence_source_ids":["delivery-9-correction-7-verification"]}]}},
            "sources":[{"source_id":"delivery-9-correction-6-verification","role":"HISTORICAL_REFERENCE"}]}
            """);
        var criterion = json.readTree("""
            {"criterion_id":"1","requirement_id":"r","source_ids":["criteria-1"]}
            """);
        assertEquals(Set.of("criteria-1","right","delivery-9-correction-5-verification"),
                new ReviewGuideValidator(json).guideEvidence(request,criterion));
    }
}
