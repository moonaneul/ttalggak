package com.ssafy.scope.agreement;

import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.draft.DraftHash;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;
import static org.junit.jupiter.api.Assertions.*;

@EnabledIfEnvironmentVariable(named="CONTRACT_PAYMENT_FIXTURE",matches=".+")
class ContractIntelligencePaymentTest {
    @Test @EnabledIfEnvironmentVariable(named="CONTRACT_CLAUSE_FIXTURE",matches=".+")
    void validatesLocalClauseSelectionsAndRejectsCrossTopicAndInventedAuthority() throws Exception {
        var json=JsonMapper.builder().build();
        var hashes=new DraftHash(json);
        var validator=new ContractIntelligenceResponseValidator(json);
        var fixture=json.readTree(Files.readAllBytes(Path.of(System.getenv("CONTRACT_CLAUSE_FIXTURE"))));
        var pin=System.getenv().getOrDefault("CONTRACT_AI_SNAPSHOT_SHA256",
                "4057fae47e7a4103bad6c78f79588c403856970c4cfc6d029939e8ead2a237e4");
        for(String task: ContractIntelligenceResponseValidator.CLAUSES.keySet()){
            for(String phase: java.util.List.of("started","final")){
                var pair=fixture.path("reviews").path(task).path(phase);
                var request=pair.get("request");
                var sha=hashes.shaBytes(json.writeValueAsBytes(request));
                var original=(ObjectNode)pair.get("response");
                validator.validate(json.writeValueAsBytes(original),request,sha,pin);
                for(String key:java.util.List.of("topic","check","legalValidity","basisDigest","snapshotSha256","question")){
                    var changed=original.deepCopy();
                    ((ObjectNode)changed.get("clauseReview")).put(key,"PAYMENT");
                    assertThrows(ApiException.class,()->validator.validate(json.writeValueAsBytes(changed),request,sha,pin));
                }
                if("final".equals(phase)){
                    var copy=original.deepCopy();
                    var review=(ObjectNode)copy.get("clauseReview");
                    var procedure=java.util.Map.of("PRIVACY","DATA_DISPOSAL","DAMAGES","LOSS_PROOF","DEFECT","FIX_PROCESS").get(task);
                    if(procedure!=null && !review.get("citations").isEmpty()){
                        var altered=original.deepCopy();
                        var result=(ObjectNode)altered.get("clauseReview");
                        result.put("check",procedure);
                        assertThrows(ApiException.class,()->validator.validate(json.writeValueAsBytes(altered),request,sha,pin));
                        result.put("status","FACT_ONLY");
                        assertThrows(ApiException.class,()->validator.validate(json.writeValueAsBytes(altered),request,sha,pin));
                        result.putArray("citations");
                        validator.validate(json.writeValueAsBytes(altered),request,sha,pin);
                    }
                    if("DISPUTE".equals(task)&&!review.get("citations").isEmpty()){
                        var truncated=original.deepCopy();
                        ((tools.jackson.databind.node.ArrayNode)truncated.at("/clauseReview/citations")).remove(1);
                        assertThrows(ApiException.class,()->validator.validate(json.writeValueAsBytes(truncated),request,sha,pin));
                    }
                    if(ContractIntelligenceResponseValidator.CLAUSES.get(task).citation()==null) review.put("status","REVIEW_REQUIRED");
                    else if(!review.get("citations").isEmpty()) {
                        var forged=original.deepCopy();
                        for(var t:forged.path("legalEvidence").path("topics"))
                            for(var a:t.path("candidates"))
                                if(a.get("citation_id").equals(review.at("/citations/0/citationId")))
                                    ((ObjectNode)a).put("law_name","다른 법령");
                        assertThrows(ApiException.class,()->validator.validate(json.writeValueAsBytes(forged),request,sha,pin));
                        ((ObjectNode)review.get("citations").get(0)).put("locator","wrong");
                    }
                    else review.put("check","TRANSFER_INTENT");
                    assertThrows(ApiException.class,()->validator.validate(json.writeValueAsBytes(copy),request,sha,pin));
                }
            }
        }
    }
    @Test void validatesRealSyntheticResponsesAndRejectsCrossContractMutations() throws Exception {
        var json=JsonMapper.builder().build();
        var hashes=new DraftHash(json);
        var check=new ContractIntelligenceResponseValidator(json);
        var fixture=json.readTree(Files.readAllBytes(Path.of(System.getenv("CONTRACT_PAYMENT_FIXTURE"))));
        var pin=System.getenv().getOrDefault("CONTRACT_AI_SNAPSHOT_SHA256",
                "4057fae47e7a4103bad6c78f79588c403856970c4cfc6d029939e8ead2a237e4");
        for(String phase : new String[]{"preview","started","final"}){
            var pair=fixture.get(phase);
            var request=pair.get("request");
            var original=(ObjectNode)pair.get("response");
            var sha=hashes.shaBytes(json.writeValueAsBytes(request));
            var response=check.validate(json.writeValueAsBytes(original),request,sha,pin);
            assertFalse(response.get("allowCommit").asBoolean());
            var altered=original.deepCopy();
            ((ObjectNode)altered.path("legalEvidence").path("topics").get(1).path("candidates").get(0)
                    .path("fragments").get(0)).put("original_text","변조된 조문");
            assertThrows(ApiException.class,()->check.validate(json.writeValueAsBytes(altered),request,sha,pin));
            if(phase.equals("preview")) continue;
            var changed=original.deepCopy();
            ((ObjectNode)changed.get("paymentReview")).put("basisDigest","0".repeat(64));
            assertThrows(ApiException.class,()->check.validate(json.writeValueAsBytes(changed),request,sha,pin));
            var late=original.deepCopy();
            ((ObjectNode)late.path("paymentReview").get("timing")).put("dueDate","2030-01-01");
            assertThrows(ApiException.class,()->check.validate(json.writeValueAsBytes(late),request,sha,pin));
            if(phase.equals("started"))assertEquals("RUNNING",response.path("paymentReview").path("status").asText());
            else {
                var review=response.path("paymentReview");
                assertTrue(response.get("modelCalled").asBoolean());
                assertNotEquals("RUNNING",review.path("status").asText());
                if("REVIEW_REQUIRED".equals(review.path("status").asText())){
                    var fake=original.deepCopy();
                    ((ObjectNode)fake.path("paymentReview").path("citations").get(0)).put("fragmentSha256","0".repeat(64));
                    assertThrows(ApiException.class,()->check.validate(json.writeValueAsBytes(fake),request,sha,pin));
                } else assertTrue(review.path("question").isNull());
            }
        }
    }
}
