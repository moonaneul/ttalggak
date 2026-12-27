package com.ssafy.scope;

import java.util.Map;
import org.springframework.context.annotation.Profile;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("db")
public class DatabaseEnvironmentController {
    private final DatabaseHealthService health;

    public DatabaseEnvironmentController(DatabaseHealthService health) {
        this.health = health;
    }

    @GetMapping("/api/v1/health")
    public ResponseEntity<Map<String, Object>> health() {
        var result = health.probe();
        return ResponseEntity.status(result.httpStatus()).body(result.body());
    }
}
