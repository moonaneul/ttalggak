package com.ssafy.scope.reference;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = "spring.profiles.active=db")
@EnabledIfEnvironmentVariable(named = "RUN_REFERENCE_INTEGRATION", matches = "true")
class ReferenceProjectHttpIntegrationTest {
    @Value("${local.server.port}") int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired JsonMapper json;
    private final HttpClient http = HttpClient.newHttpClient();

    @Test
    void publicCatalogProjectsOnlyApprovedFieldsAndRevokesVisibility() throws Exception {
        assertEquals("ddalkkak_auth_test", jdbc.queryForObject("SELECT DATABASE()", String.class));
        try {
            new ResourceDatabasePopulator(new ClassPathResource("reference-catalog-fixture.sql"))
                    .execute(jdbc.getDataSource());

            JsonNode page = data("/reference-projects?limit=1");
            assertEquals("REF:90002", page.path("items").get(0).path("referenceProjectId").asText());
            assertEquals("90002", page.path("nextCursor").asText());
            assertTrue(page.path("items").get(0).path("budgetAmountWon").isNull());
            JsonNode next = data("/reference-projects?limit=1&cursor=90002");
            assertEquals("REF:90001", next.path("items").get(0).path("referenceProjectId").asText());
            assertTrue(next.path("nextCursor").isNull());
            assertEquals(1, data("/reference-projects?q=100%25").path("items").size());

            JsonNode detail = data("/reference-projects/REF:90001");
            assertEquals("HISTORICAL_REFERENCE", detail.path("recordKind").asText());
            assertEquals("9007199254740993", detail.path("budgetAmountWon").asText());
            assertEquals("EXCLUDED", detail.path("taxTreatment").asText());
            assertEquals(90, detail.path("periodDays").asInt());
            assertEquals("CONTRACT_DATE", detail.path("periodStartBasis").asText());
            assertTrue(detail.path("actualEndDate").isNull());
            assertTrue(detail.path("noticeNumber").isNull());
            assertEquals("https://example.invalid/reference/notice", detail.path("sourceUrl").asText());
            assertEquals("2쪽 사업 조건", detail.path("locator").asText());
            assertFalse(detail.toString().contains("internal-fixture-key"));
            assertFalse(detail.has("postingId"));
            assertEquals(404, get("/reference-projects/90001").statusCode());
            assertEquals(400, get("/postings/REF:90001").statusCode());
            for (int hidden : new int[]{90003, 90004, 90005, 90006}) {
                assertEquals(404, get("/reference-projects/REF:" + hidden).statusCode());
            }
            jdbc.update("UPDATE reference_documents SET rights_status='PROHIBITED' WHERE id=90001");
            assertEquals(404, get("/reference-projects/REF:90001").statusCode());
            assertEquals(0, data("/reference-projects").path("items").size());
        } finally {
            jdbc.update("DELETE FROM reference_evidence_links WHERE id BETWEEN 90001 AND 90006");
            jdbc.update("DELETE FROM reference_projects WHERE id BETWEEN 90001 AND 90006");
            jdbc.update("DELETE FROM reference_import_batches WHERE id IN (90001,90002)");
            jdbc.update("DELETE FROM reference_documents WHERE id BETWEEN 90001 AND 90003");
            jdbc.update("DELETE FROM reference_sources WHERE id=90001");
        }
    }

    private HttpResponse<String> get(String path) throws Exception {
        var request = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1" + path))
                .timeout(Duration.ofSeconds(10)).GET().build();
        return http.send(request, HttpResponse.BodyHandlers.ofString());
    }

    private JsonNode data(String path) throws Exception {
        var response = get(path);
        assertEquals(200, response.statusCode(), response.body());
        return json.readTree(response.body()).path("data");
    }
}
