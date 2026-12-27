package com.ssafy.scope.agreement;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.junit.jupiter.api.io.TempDir;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;
import com.ssafy.scope.common.ApiException;
import static org.junit.jupiter.api.Assertions.*;

class ContractDailyPinTest {
    @Test
    @EnabledIfEnvironmentVariable(named="CONTRACT_DAILY_FIXTURE",matches=".+")
    void rejectsStaleOrSubstitutedPins(@TempDir Path dir) throws Exception {
        var json=JsonMapper.builder().build();
        var active=(ObjectNode)json.readTree(Files.readAllBytes(Path.of(System.getenv("CONTRACT_DAILY_FIXTURE"))));
        var file=dir.resolve("active.json");
        var validator=new ContractIntelligenceResponseValidator(json,file.toString());
        Files.write(file,json.writeValueAsBytes(active));
        assertEquals(active.get("snapshot").asText(),validator.dailyPin(active.get("asOfKst").asText()));
        String next="2aa5baa001fceee7f9e1b1c7131f3f016f017551dc9f6b46d7250f53694fb396";
        active.put("asOfKst","2026-12-24").put("snapshot",next);
        Files.write(file,json.writeValueAsBytes(active));
        assertEquals(next,validator.dailyPin("2026-12-24"));
        assertThrows(ApiException.class,()->validator.dailyPin("2026-12-25"));
        ((ObjectNode)active.at("/proof/current/0")).put("content_sha256","0".repeat(64));
        Files.write(file,json.writeValueAsBytes(active));
        assertThrows(ApiException.class,()->validator.dailyPin("2026-12-24"));
    }
}
