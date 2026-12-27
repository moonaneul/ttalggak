package com.ssafy.scope.agreement;

import com.ssafy.scope.draft.DraftHash;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

/** Explicit opt-in. Actual local FastAPI+real snapshot; request must be synthetic. */
@EnabledIfEnvironmentVariable(named="CONTRACT_AI_HTTP_TEST",matches="1")
class ContractIntelligenceLocalHttpTest {
    @Test void javaClientToRunningFastApiAndValidator() throws Exception {
        var json=JsonMapper.builder().build();
        var hashes=new DraftHash(json);
        String token=System.getenv("CONTRACT_AI_SERVICE_TOKEN");
        String pin=System.getenv("CONTRACT_AI_SNAPSHOT_SHA256");
        assertNotNull(token);assertNotNull(pin);
        String fixture=System.getenv("CONTRACT_AI_HTTP_REQUEST");assertNotNull(fixture);
        byte[] body=Files.readAllBytes(Path.of(fixture));
        var req=json.readTree(body);
        assertEquals("CONTRACT_INTELLIGENCE",req.path("task").asText());
        assertEquals("PREVIEW_ONLY",req.path("operation").asText());
        int port=Integer.parseInt(System.getenv().getOrDefault("CONTRACT_AI_PORT","8097"));
        var client=new ContractIntelligenceHttpClient(port,token,20);
        var sha=hashes.shaBytes(body);
        var answer=client.preview(body,sha);
        var checked=new ContractIntelligenceResponseValidator(json).validate(answer,req,sha,pin);
        assertFalse(checked.path("modelCalled").asBoolean());
        assertFalse(checked.path("allowCommit").asBoolean());
        assertEquals(12,checked.path("legalEvidence").path("topics").size());
        // Simulate a wrong configured pin repeated consistently by the peer.
        // Even if both sides echo the same value, it must belong to this KST date.
        String other=pin.startsWith("4057") ?
                "46dd655e36d6a7d7290077fe81486fb90790a9b3339267032801f976b94cae46" :
                "4057fae47e7a4103bad6c78f79588c403856970c4cfc6d029939e8ead2a237e4";
        for(String wrong : java.util.List.of(other, "0".repeat(64))){
            var crossed=json.readTree(answer);
            ((tools.jackson.databind.node.ObjectNode)crossed.path("legalEvidence")).put("snapshotSha256",wrong);
            assertThrows(com.ssafy.scope.common.ApiException.class,()->new ContractIntelligenceResponseValidator(json)
                    .validate(json.writeValueAsBytes(crossed),req,sha,wrong));
        }
        assertThrows(com.ssafy.scope.common.ApiException.class,()->client.preview(body,"0".repeat(64)));
        // Mutations of an actual response must be rejected, not silently corrected.
        var response=(tools.jackson.databind.node.ObjectNode)json.readTree(answer);
        response.put("allowCommit",true);
        assertThrows(com.ssafy.scope.common.ApiException.class,()->new ContractIntelligenceResponseValidator(json)
                .validate(json.writeValueAsBytes(response),req,sha,pin));
    }
}
