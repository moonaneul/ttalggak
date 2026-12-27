package com.ssafy.scope.consultation;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AiInferenceModelTest {
    @ParameterizedTest
    @CsvSource({
        "200,inference,ttalggak-qwen3:4b-2507,ttalggak-qwen3:4b-2507",
        "200,rules,model-1,",
        "200,,model-1,",
        "200,inference,,",
        "200,inference,invalid model,",
        "200,inference,duplicate,",
        "200,inference,oversize,",
        "503,inference,model-1,"
    })
    void trustsOnlySingleBoundedInferenceHeader(int status, String mode, String model, String expected) throws Exception {
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        server.createContext("/internal/v3/analyses", exchange -> {
            try (exchange) {
                exchange.getRequestBody().readAllBytes();
                var headers = exchange.getResponseHeaders();
                if (mode != null) headers.add("X-AI-Mode",mode);
                if (model != null) headers.add("X-AI-Model","oversize".equals(model) ? "a".repeat(101) : model);
                if ("duplicate".equals(model)) headers.add("X-AI-Model","model-2");
                exchange.sendResponseHeaders(status, -1);
            }
        });
        server.start();
        try {
            var client = new AiConsultHttpClient("http://127.0.0.1:" + server.getAddress().getPort(), "fixture", 5);
            var reply = client.execute(new byte[0],"0".repeat(64));
            assertEquals(status, reply.httpStatus());
            assertEquals(expected, reply.modelName());
        } finally {
            server.stop(0);
        }
    }
}
