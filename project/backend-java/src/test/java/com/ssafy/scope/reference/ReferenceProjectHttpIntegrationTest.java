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
            assertTrue(detail.path("contractTotalWon").isNull());
            assertEquals("EXCLUDED", detail.path("taxTreatment").asText());
            assertEquals(90, detail.path("periodDays").asInt());
            assertEquals("CONTRACT_DATE", detail.path("periodStartBasis").asText());
            assertTrue(detail.path("periodStartDetail").isNull());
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
            verifyContractEvidence();
            verifyStartDateEvidence();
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

    private void verifyStartDateEvidence() throws Exception {
        jdbc.update("UPDATE reference_projects SET period_days=30, period_start_basis='UNKNOWN' WHERE id=90001");
        jdbc.update("UPDATE reference_evidence_links SET locator='합성 자료 2쪽 · 착수일부터 30일' WHERE id=90001");
        String terms = "\"periodDays\",\"periodStartBasis\"";
        String grant = "\"periodStartDetail\"";
        String value = "{\"periodStartDetail\":\"START_DATE\"}";
        String approved = terms + "," + grant + "," + value;
        setEvidence(approved);
        var detail = data("/reference-projects/REF:90001");
        assertEquals("UNKNOWN", detail.path("periodStartBasis").asText());
        assertEquals("START_DATE", detail.path("periodStartDetail").asText());
        assertEquals(detail, data("/reference-projects?limit=1&cursor=90002").path("items").get(0));

        for (String invalid : new String[]{terms + "," + grant, terms + "," + value,
                "\"periodDays\"," + grant + "," + value, "\"periodStartBasis\"," + grant + "," + value,
                approved + "," + value, terms + "," + grant + "," + grant + "," + value,
                terms + "," + grant + ",{\"periodStartDetail\":\"START_DATE\",\"other\":1}"}) {
            setEvidence(invalid);
            assertTrue(data("/reference-projects/REF:90001").path("periodStartDetail").isNull());
        }
        setEvidence(approved);
        jdbc.update("UPDATE reference_projects SET period_start_basis='START_NOTICE' WHERE id=90001");
        var notice = data("/reference-projects/REF:90001");
        assertEquals("START_NOTICE", notice.path("periodStartBasis").asText());
        assertTrue(notice.path("periodStartDetail").isNull());
    }

    private void verifyContractEvidence() throws Exception {
        String grant = "\"contractTotalWon\"";
        String value = "{\"contractTotalWon\":\"9007199254740995\"}";
        setEvidence(grant + "," + value);
        var detail = data("/reference-projects/REF:90001");
        assertEquals("9007199254740995", detail.path("contractTotalWon").asText());
        assertTrue(detail.path("budgetAmountWon").isNull());
        assertTrue(detail.path("taxTreatment").isNull());
        assertTrue(detail.path("periodDays").isNull());
        assertEquals(detail, data("/reference-projects?limit=1&cursor=90002").path("items").get(0));

        // Remove only the grant, then exercise unapproved, duplicate and malformed values.
        for (String invalid : new String[]{value, grant, grant + "," + value + "," + value,
                grant + "," + grant + "," + value, grant + ",{\"contractTotalWon\":15}",
                grant + ",{\"contractTotalWon\":\"12\",\"other\":\"34\"}", grant + ",{\"budgetAmountWon\":\"15\"}",
                grant + ",{\"contractTotalWon\":\"1.5\"}", grant + ",{\"contractTotalWon\":\"9223372036854775808\"}"}) {
            setEvidence(invalid);
            assertTrue(data("/reference-projects/REF:90001").path("contractTotalWon").isNull());
            assertTrue(data("/reference-projects?limit=1&cursor=90002").path("items").get(0).path("contractTotalWon").isNull());
        }
        setEvidence("\"budgetAmountWon\"," + grant + ",{\"contractTotalWon\":\"0\"}");
        var both = data("/reference-projects/REF:90001");
        assertEquals("9007199254740993", both.path("budgetAmountWon").asText());
        assertEquals("0", both.path("contractTotalWon").asText());
    }

    private void setEvidence(String fields) {
        String approved = "[\"title\",\"sourceName\",\"sourceUrl\",\"locator\"," + fields + "]";
        jdbc.update("UPDATE reference_evidence_links SET approved_fields_json=? WHERE id=90001", approved);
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
