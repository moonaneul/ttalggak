package com.ssafy.scope;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_MYSQL_INTEGRATION", matches="true")
class MySqlFixtureIntegrationTest {
    @Autowired DatabaseProbeMapper mapper;
    @Autowired JdbcTemplate jdbc;
    @Value("${local.server.port}") int port;
    @Value("${MYSQL_TEST_FIXTURE:legacy}") String fixture;
    @Test void nativeMyBatisAndJdbcReachThePinnedFixtureAndHealthIsUp() throws Exception {
        Map<String, Object> counts = mapper.selectFixtureCounts();
        var expected = switch (fixture) {
            case "legacy" -> Map.of("memberCount", 22L, "workspaceCount", 10L, "confirmedVersionCount", 12L);
            case "v3", "v3-windows" -> Map.of("memberCount", 2L, "workspaceCount", 1L, "confirmedVersionCount", 1L);
            default -> throw new IllegalArgumentException("Unknown MySQL test fixture: " + fixture);
        };
        expected.forEach((key, count) -> assertEquals(count.longValue(), ((Number) counts.get(key)).longValue(), key));
        String pinnedPackage = fixture.equals("v3-windows") ? "8.4.13.0" : "8.4.13.1";
        assertEquals(pinnedPackage, jdbc.queryForObject("SELECT @@version_with_update", String.class));
        assertEquals("+00:00", jdbc.queryForObject("SELECT @@session.time_zone", String.class));
        HttpResponse<String> response = HttpClient.newHttpClient().send(HttpRequest.newBuilder(
            URI.create("http://127.0.0.1:" + port + "/api/v1/health")).GET().build(), HttpResponse.BodyHandlers.ofString());
        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains("\"databasePackageVersion\":\"" + pinnedPackage + "\""));
        assertTrue(response.body().contains("\"status\":\"UP\""));
    }
}
