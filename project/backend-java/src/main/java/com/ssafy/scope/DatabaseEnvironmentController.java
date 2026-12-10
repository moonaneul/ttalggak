package com.ssafy.scope;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
@RestController
@Profile("db")
public class DatabaseEnvironmentController {
    private final JdbcTemplate jdbc;
    private final String expectedPackageVersion;
    public DatabaseEnvironmentController(JdbcTemplate jdbc,
            @Value("${app.database.expected-package-version:8.4.13.1}") String expectedPackageVersion) {
        this.jdbc = jdbc;
        this.expectedPackageVersion = expectedPackageVersion;
    }
    @GetMapping("/api/v1/health")
    public ResponseEntity<Map<String, Object>> health() {
        try {
            String baseVersion = jdbc.queryForObject("SELECT VERSION()", String.class);
            // MySQL update packages report the fourth version component separately.
            List<Map<String, Object>> updates = jdbc.queryForList("SHOW VARIABLES LIKE 'version_with_update'");
            String packageVersion = updates.isEmpty() ? baseVersion : String.valueOf(updates.getFirst().get("Value"));
            String timeZone = jdbc.queryForObject("SELECT @@session.time_zone", String.class);
            boolean expected = packageVersion != null && (packageVersion.equals(expectedPackageVersion)
                || packageVersion.startsWith(expectedPackageVersion + "-"));
            return ResponseEntity.status(expected ? 200 : 503).body(Map.of(
                "status", expected ? "UP" : "VERSION_MISMATCH",
                "databaseVersion", baseVersion == null ? "UNKNOWN" : baseVersion,
                "databasePackageVersion", packageVersion == null ? "UNKNOWN" : packageVersion,
                "sessionTimeZone", timeZone == null ? "UNKNOWN" : timeZone,
                "businessSchemaChecked", false));
        } catch (Exception ex) {
            return ResponseEntity.status(503).body(Map.of("status", "DOWN", "errorCode", "DATABASE_UNAVAILABLE"));
        }
    }
}
