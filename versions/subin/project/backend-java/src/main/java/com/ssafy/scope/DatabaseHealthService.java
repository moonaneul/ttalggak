package com.ssafy.scope;

import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;

@Service
@Profile("db")
public class DatabaseHealthService {
    record Result(int httpStatus, Map<String, Object> body) {}

    private final DatabaseProbeMapper probes;
    private final String expectedPackageVersion;

    public DatabaseHealthService(DatabaseProbeMapper probes,
            @Value("${app.database.expected-package-version:8.4.13.1}") String expectedPackageVersion) {
        this.probes = probes;
        this.expectedPackageVersion = expectedPackageVersion;
    }

    public Result probe() {
        try {
            String baseVersion = probes.databaseVersion();
            var updates = probes.databaseUpdateVersion();
            String packageVersion = updates.isEmpty() ? baseVersion : String.valueOf(updates.getFirst().get("Value"));
            boolean expected = packageVersion != null && (packageVersion.equals(expectedPackageVersion)
                    || packageVersion.startsWith(expectedPackageVersion + "-"));
            return new Result(expected ? 200 : 503, Map.of(
                    "status", expected ? "UP" : "VERSION_MISMATCH",
                    "databaseVersion", known(baseVersion),
                    "databasePackageVersion", known(packageVersion),
                    "sessionTimeZone", known(probes.sessionTimeZone()),
                    "businessSchemaChecked", false));
        } catch (Exception failure) {
            return new Result(503, Map.of("status", "DOWN", "errorCode", "DATABASE_UNAVAILABLE"));
        }
    }

    private static String known(String value) {
        return value == null ? "UNKNOWN" : value;
    }
}
