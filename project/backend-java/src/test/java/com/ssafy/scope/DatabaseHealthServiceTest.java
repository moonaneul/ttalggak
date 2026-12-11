package com.ssafy.scope;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class DatabaseHealthServiceTest {
    @Test void healthPreservesHttpAndBodyForMatchingPackage() {
        var mapper = mock(DatabaseProbeMapper.class);
        when(mapper.databaseVersion()).thenReturn("8.4.13");
        when(mapper.databaseUpdateVersion()).thenReturn(List.of(Map.of("Value", "8.4.13.1")));
        when(mapper.sessionTimeZone()).thenReturn("+00:00");
        var response = new DatabaseEnvironmentController(new DatabaseHealthService(mapper, "8.4.13.1")).health();
        assertEquals(200, response.getStatusCode().value());
        assertEquals(Map.of("status", "UP", "databaseVersion", "8.4.13", "databasePackageVersion", "8.4.13.1",
                "sessionTimeZone", "+00:00", "businessSchemaChecked", false), response.getBody());
    }

    @Test void healthCoversPackageFallbackAndDatabaseFailure() {
        var mapper = mock(DatabaseProbeMapper.class);
        when(mapper.databaseVersion()).thenReturn("8.4.13");
        when(mapper.databaseUpdateVersion()).thenReturn(List.of());
        var health = new DatabaseHealthService(mapper, "8.4.13.1");
        assertEquals(503, health.probe().httpStatus());
        assertEquals("VERSION_MISMATCH", health.probe().body().get("status"));
        when(mapper.databaseVersion()).thenThrow(new IllegalStateException("synthetic diagnostic"));
        assertEquals(Map.of("status", "DOWN", "errorCode", "DATABASE_UNAVAILABLE"), health.probe().body());
    }
}
