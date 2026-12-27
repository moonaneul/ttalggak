package com.ssafy.scope.agreement;

import java.net.http.HttpResponse;
import java.util.LinkedHashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.test.context.SpringBootTest;
import tools.jackson.databind.JsonNode;
import static org.junit.jupiter.api.Assertions.*;

/** Real Spring HTTP + separate synthetic MySQL + actual local FastAPI.
 * Reuses the existing agreement fixture without touching the five-task code. */
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties={"spring.profiles.active=db","app.contract-intelligence.enabled=true"})
@EnabledIfEnvironmentVariable(named="RUN_CONTRACT_INTELLIGENCE_DB_INTEGRATION",matches="true")
class ContractIntelligenceDbHttpIntegrationTest extends AgreementFlowFixture {
    private Map<String,Object> guard(JsonNode draft) {
        return new LinkedHashMap<>(Map.of("expectedDraftVersion",draft.path("rowVersion").asLong(),
                "expectedEpoch",draft.path("stateEpoch").asLong(),
                "expectedSnapshotHash",draft.path("snapshotHash").asText()));
    }
    private String previewPath(JsonNode d){return draftPath(d)+"/contract-intelligence/preview";}
    private HttpResponse<String> preview(Browser browser,JsonNode draft)throws Exception{
        return browser.call("POST",previewPath(draft),guard(draft),null,true);
    }
    private JsonNode checked(HttpResponse<String> response,JsonNode draft,String expectedAgreementState)throws Exception{
        ok(response);
        assertTrue(response.headers().firstValue("Cache-Control").orElse("").contains("no-store"));
        JsonNode result=data(response);
        assertEquals("CONTRACT_INTELLIGENCE",result.path("task").asText());
        assertEquals("PREVIEW_ONLY_MODEL_NOT_CONFIGURED",result.path("status").asText());
        assertFalse(result.path("modelCalled").asBoolean());assertFalse(result.path("allowCommit").asBoolean());
        var p=result.path("preview");var facts=p.path("facts");
        assertEquals(expectedAgreementState,p.path("agreementState").asText());
        assertEquals(draft.path("snapshotHash").asText(),p.path("guard").path("snapshotHash").asText());
        assertEquals(draft.path("totalAmountWon").asLong(),facts.path("amountWon").asLong());
        assertEquals(draft.path("durationDays").asInt(),facts.path("durationDays").asInt());
        assertFalse(facts.path("items").isEmpty());
        assertEquals(12,result.path("legalEvidence").path("topics").size());
        assertEquals("NOT_EXECUTED",result.path("legalEvidence").path("legalDecision").asText());
        return result;
    }
    @Test void participantsPreviewVerifiedDraftAndIncompleteTermsWithoutMutatingIt()throws Exception{
        var f=flow();var d=currentDraft(f);
        var owner=checked(preview(f.c().owner(),d),d,"DRAFT_TERMS_INCOMPLETE");
        var developer=checked(preview(f.c().developer(),d),d,"DRAFT_TERMS_INCOMPLETE");
        assertEquals(owner.path("preview").path("facts"),developer.path("preview").path("facts"));
        assertTrue(owner.path("preview").path("facts").path("schedule").isNull());
        assertTrue(owner.path("preview").path("facts").path("savedTerms").isEmpty());
        assertTrue(owner.path("preview").path("unresolved").size()>0);
        assertEquals(d,currentDraft(f),"Preview must not change the draft");
    }
    @Test void denyForeignWorkspaceAndStaleVersionAndCsrf()throws Exception{
        var f=flow();var d=currentDraft(f);var outsider=member();
        error(preview(outsider,d),404,"RESOURCE_NOT_FOUND");
        var stale=guard(d);stale.put("expectedDraftVersion",d.path("rowVersion").asLong()+1);
        error(f.c().owner().call("POST",previewPath(d),stale,null,true),409,"STALE_REVISION");
        stale=guard(d);stale.put("expectedEpoch",d.path("stateEpoch").asLong()+1);
        error(f.c().developer().call("POST",previewPath(d),stale,null,true),409,"STALE_REVISION");
        assertEquals(403,f.c().owner().call("POST",previewPath(d),guard(d),null,false).statusCode());
        assertEquals(d,currentDraft(f));
    }
    @Test void preserveSavedTermsAndRejectPreviousSnapshot()throws Exception{
        var f=flow();var old=currentDraft(f);var saved=complete(f);var d=currentDraft(saved);
        error(preview(saved.c().owner(),old),409,"STALE_REVISION");
        var result=checked(preview(saved.c().owner(),d),d,"SAVED_DRAFT_TERMS");
        var facts=result.path("preview").path("facts");
        assertEquals(5,facts.path("savedTerms").size());
        assertTrue(facts.path("schedule").isObject());
        assertFalse(facts.path("criteria").isEmpty());
        assertEquals(1,facts.path("payments").size());
        assertEquals(d,currentDraft(saved));
    }
}
