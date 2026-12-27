package com.ssafy.scope.agreement;

import com.ssafy.scope.draft.DraftHash;
import java.nio.file.*;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;
import static org.junit.jupiter.api.Assertions.*;

/** Synthetic live test through the real Java HTTP client. No business writes. */
@EnabledIfEnvironmentVariable(named="CONTRACT_PAYMENT_HTTP_DIR",matches=".+")
class ContractIntelligencePaymentHttpTest {
    @Test void startAndPoll() throws Exception {
        var json=JsonMapper.builder().build();
        var hashes=new DraftHash(json);
        var check=new ContractIntelligenceResponseValidator(json);
        var path=Path.of(System.getenv("CONTRACT_PAYMENT_HTTP_DIR"));
        var request=(ObjectNode)json.readTree(Files.readAllBytes(path.resolve("request.json")));
        var port=Integer.parseInt(System.getenv("CONTRACT_AI_PORT"));
        var client=new ContractIntelligenceHttpClient(port,System.getenv("CONTRACT_AI_SERVICE_TOKEN"),15);
        var pin=System.getenv("CONTRACT_AI_SNAPSHOT_SHA256");
        var report=json.createObjectNode();
        for(int i=0;i<84;i++){
            if(i>=2) Thread.sleep(3000);
            String op=i==0?"PREVIEW_ONLY":i==1?"PAYMENT_START":"PAYMENT_POLL";
            request.put("operation",op);
            request.put("requestId",UUID.randomUUID().toString());
            var body=json.writeValueAsBytes(request);
            String sha=hashes.shaBytes(body);
            var answer=check.validate(client.preview(body,sha),request,sha,pin);
            String state=answer.path("paymentReview").path("status").asText("");
            if(i==1) assertEquals("RUNNING",state);
            if(i>=2 && "RUNNING".equals(state)) continue;
            var pair=report.putObject(i==0?"preview":i==1?"started":"final");
            pair.set("request",request.deepCopy());
            pair.set("response",answer);
            if(i>=2){
                assertTrue("HELD".equals(state)||"REVIEW_REQUIRED".equals(state));
                Files.write(path.resolve("wire.json"),json.writeValueAsBytes(report),StandardOpenOption.CREATE_NEW);
                System.out.println("PAYMENT_HTTP_STATE="+state);
                return;
            }
        }
        fail("Payment review timed out");
    }
}
