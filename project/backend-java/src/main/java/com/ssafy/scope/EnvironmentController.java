package com.ssafy.scope;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
@RestController
@Profile("dev")
public class EnvironmentController {
    private final URI aiHealth;
    private final HttpClient client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).build();
    public EnvironmentController(@Value("${app.ai.base-url}") String base) {
        URI target = URI.create(base);
        if (!"http".equals(target.getScheme()) || !"127.0.0.1".equals(target.getHost()) || target.getRawUserInfo() != null
            || target.getRawQuery() != null || target.getRawFragment() != null || !(target.getPath().isEmpty() || "/".equals(target.getPath()))) {
            throw new IllegalArgumentException("Development AI URL must be an HTTP 127.0.0.1 origin");
        }
        this.aiHealth = target.resolve("/health");
    }
    @GetMapping("/api/v1/health")
    public Map<String, Object> health() {
        return Map.of("status", "UP", "service", "java", "mode", "ENVIRONMENT_ONLY", "databaseChecked", false);
    }
    @GetMapping("/api/v1/dev/ai-health")
    public ResponseEntity<Map<String, Object>> aiHealth() {
        try {
            HttpRequest request = HttpRequest.newBuilder(aiHealth).timeout(Duration.ofSeconds(3)).GET().build();
            HttpResponse<Void> response = client.send(request, HttpResponse.BodyHandlers.discarding());
            if (response.statusCode() == 200) return ResponseEntity.ok(Map.of("status", "UP", "javaToAiHttp", true, "modelCalled", false));
        } catch (InterruptedException ex) { Thread.currentThread().interrupt(); }
          catch (Exception ex) { /* No provider payloads or secrets in diagnostics. */ }
        return ResponseEntity.status(503).body(Map.of("status", "DOWN", "errorCode", "AI_UNAVAILABLE", "modelCalled", false));
    }
}
