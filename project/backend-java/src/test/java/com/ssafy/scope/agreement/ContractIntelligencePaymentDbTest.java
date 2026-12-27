package com.ssafy.scope.agreement;

import java.nio.file.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import tools.jackson.databind.JsonNode;
import static org.junit.jupiter.api.Assertions.*;

/** Only the newly initialized synthetic MySQL database may run this test. */
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT, properties={
        "spring.profiles.active=db", "app.contract-intelligence.enabled=true",
        "app.contract-intelligence.port=${CONTRACT_AI_PORT}"})
@EnabledIfEnvironmentVariable(named="CONTRACT_PAYMENT_DB_DIR",matches=".+")
class ContractIntelligencePaymentDbTest extends AgreementFlowFixture {
    // Replay this pinned synthetic corpus without changing authentication, business or production clocks.
    private static final boolean REPLAY="1".equals(System.getenv("CONTRACT_AI_REPLAY_20261221"));
    private static final LocalDate CORPUS_DATE=REPLAY ? LocalDate.of(2026,12,21)
            : LocalDate.now(ZoneId.of("Asia/Seoul"));
    @TestConfiguration(proxyBeanMethods=false)
    @ConditionalOnProperty(name="CONTRACT_AI_REPLAY_20261221",havingValue="1")
    static class CorpusTime {
        @Bean Clock contractReviewClock(){
            var zone=ZoneId.of("Asia/Seoul");
            return Clock.fixed(CORPUS_DATE.atStartOfDay(zone).toInstant(),zone);
        }
    }
    private Map<String,Object> guard(JsonNode draft){
        return Map.of("expectedDraftVersion",draft.get("rowVersion").asLong(),
                "expectedEpoch",draft.get("stateEpoch").asLong(),
                "expectedSnapshotHash",draft.get("snapshotHash").asText());
    }

    private JsonNode read(Browser actor,JsonNode draft,String action) throws Exception {
        var response=actor.call("POST",draftPath(draft)+"/contract-intelligence/"+action,guard(draft),null,true);
        ok(response);
        assertTrue(response.headers().firstValue("Cache-Control").orElse("").contains("no-store"));
        var result=data(response);
        assertEquals(CORPUS_DATE.toString(),result.at("/legalEvidence/asOfKst").asText());
        assertEquals(System.getenv("CONTRACT_AI_SNAPSHOT_SHA256"),result.at("/legalEvidence/snapshotSha256").asText());
        assertFalse(result.get("allowCommit").asBoolean());
        assertEquals(draft.get("snapshotHash"),result.at("/preview/guard/snapshotHash"));
        assertEquals(draft.get("totalAmountWon").asLong(),result.at("/preview/facts/amountWon").asLong());
        assertEquals(draft.get("durationDays").asInt(),result.at("/preview/facts/durationDays").asInt());
        return result;
    }

    private List<Object> dbState(long revision) {
        return List.of(
            jdbc.queryForList("SELECT * FROM agreement_revisions WHERE id=?",revision),
            jdbc.queryForList("SELECT * FROM payment_terms WHERE revision_id=? ORDER BY sequence_no",revision),
            jdbc.queryForList("SELECT id,status,snapshot_hash FROM proposals WHERE candidate_revision_id=? ORDER BY id",revision));
    }

    private String syntheticLogin(Browser actor){
        String login=jdbc.queryForObject("SELECT login_id FROM members WHERE id=?",String.class,actor.id);
        assertTrue(login!=null && login.matches("m_[a-f0-9]{12}"));
        return login;
    }

    private void verifyBrowser(Flow flow,JsonNode draft,Path run) throws Exception {
        var command=new ProcessBuilder(System.getenv("CONTRACT_BROWSER_NODE"),"tests/contract-browser.mjs")
                .directory(Path.of(System.getenv("CONTRACT_BROWSER_FRONTEND")).toFile())
                .redirectErrorStream(true).redirectOutput(run.resolve("browser.log").toFile());
        command.environment().keySet().removeIf(key->!Set.of("SYSTEMROOT","WINDIR","PATH","TMP","TEMP","USERPROFILE",
            "LOCALAPPDATA","APPDATA","PROGRAMFILES","PROGRAMFILES(X86)","COMSPEC","SYSTEMDRIVE","NUMBER_OF_PROCESSORS",
            "CONTRACT_BROWSER_EXE","CONTRACT_BROWSER_DIST","CONTRACT_BROWSER_PORT").contains(key.toUpperCase(Locale.ROOT)));
        var profileRoot=Path.of(System.getenv("CONTRACT_BROWSER_DIST")).getParent().toString();
        command.environment().put("TEMP",profileRoot);
        command.environment().put("TMP",profileRoot);
        var payload=json.writeValueAsBytes(Map.of("port",port,"app",flow.c().application().path("applicationId").asText(),
                "workspace",draft.path("workspaceId").asText(),"revision",draft.path("revisionId").asText(),
                "owner",syntheticLogin(flow.c().owner()),
                "developer",syntheticLogin(flow.c().developer())));
        var child=command.start();
        try {
            try(var input=child.getOutputStream()){input.write(payload);}
            assertTrue(child.waitFor(690,java.util.concurrent.TimeUnit.SECONDS),"Contract browser timeout");
            for(var line:Files.readAllLines(run.resolve("browser.log")))
                if(line.matches("(PASS |CONTRACT_BROWSER_FAILED )[A-Za-z_0-9 ]{1,80}")) System.out.println(line);
            assertEquals(0,child.exitValue(),"Check contract browser stage in test output");
        } finally {
            if(child.isAlive()){
                child.descendants().forEach(ProcessHandle::destroy);
                child.destroyForcibly();
            }
        }
        Files.write(run.resolve("browser.json"),json.writeValueAsBytes(Map.of("status","BROWSER_PASS",
              "workspaceId",draft.path("workspaceId").asText(),"revisionId",draft.path("revisionId").asText(),
              "snapshotHash",draft.path("snapshotHash").asText(),"ownerReviews",13,"developerReadOnly",true,
              "developerReviews",2,"unsavedEditClearsResult",true)),StandardOpenOption.CREATE_NEW);
    }

    @Test void participantCanReviewWithoutMutationOrCrossContractDisclosure() throws Exception {
        var run=Path.of(System.getenv("CONTRACT_PAYMENT_DB_DIR"));
        assertEquals(CORPUS_DATE.toString(),json.readTree(Files.readAllBytes(run.resolve("request.json"))).path("asOfKst").asText());
        System.out.println((REPLAY ? "SYNTHETIC_LEGAL_SNAPSHOT_REPLAY " : "LIVE_KST_LEGAL_SNAPSHOT ")+CORPUS_DATE);
        assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));
        assertEquals(Integer.valueOf(System.getenv("DB_PORT")),jdbc.queryForObject("SELECT @@port",Integer.class));
        assertEquals(run.resolve("mysql-data").toRealPath(),
                Path.of(jdbc.queryForObject("SELECT @@datadir",String.class)).toRealPath());
        var flow=flow();
        var previous=currentDraft(flow);
        var owner=flow.c().owner();
        var developer=flow.c().developer();
        var terms=supplementBody(flow);
        String clause="메뉴 화면 검수를 마치고 의뢰인의 내부 결재가 완료되면 대금을 일괄 지급합니다.";
        terms.put("paymentClause",clause);
        terms.put("paymentDueDate",null);
        if("1".equals(System.getenv("CONTRACT_AI_CLAUSES_ENABLED"))){
            terms.put("sourceCodeClause","소스코드와 설치 안내서를 전달합니다. 개인정보 접근 권한과 보호조치는 별도 협의합니다. 비밀자료 반환 절차는 미정입니다.");
            terms.put("defectSupportClause","검수에서 발견한 오류의 수정 범위는 별도 합의합니다. 계약 불이행 시 손해배상 범위는 추가로 협의합니다.");
            terms.put("cancellationClause","계약 종료 시 정산 기준은 별도 합의합니다. 분쟁 시 관할법원에 관한 합의는 별도 문서로 남깁니다.");
        }
        ok(owner.call("PATCH",draftPath(flow.draft()),terms,key(),true));
        var draft=currentDraft(flow);
        long revision=draft.get("revisionId").asLong();
        var before=dbState(revision);
        var outsider=member();
        String path=draftPath(draft)+"/contract-intelligence/payment/";
        for(String action:List.of("start","poll")){
            error(outsider.call("POST",path+action,guard(draft),null,true),404,"RESOURCE_NOT_FOUND");
            assertEquals(403,owner.call("POST",path+action,guard(draft),null,false).statusCode());
            error(owner.call("POST",path+action,guard(previous),null,true),409,"STALE_REVISION");
        }
        var preview=read(owner,draft,"preview");
        assertEquals(CORPUS_DATE.toString(),preview.at("/legalEvidence/asOfKst").asText());
        var partner=read(developer,draft,"preview");
        assertEquals(preview.at("/preview/facts"),partner.at("/preview/facts"));
        assertNotEquals(preview.at("/preview/basisDigest"),partner.at("/preview/basisDigest"));
        assertEquals(clause,preview.at("/preview/facts/payments/0/conditionText").asText());
        assertTrue(preview.at("/preview/facts/payments/0/dueDate").isNull());
        var started=read(owner,draft,"payment/start");
        assertEquals("RUNNING",started.at("/paymentReview/status").asText());
        for(int i=0;i<76;i++){
            Thread.sleep(3000);
            var result=read(owner,draft,"payment/poll");
            assertEquals(preview.get("preview"),result.get("preview"));
            var review=result.get("paymentReview");
            var status=review.get("status").asText();
            if("RUNNING".equals(status)) continue;
            assertTrue(Set.of("REVIEW_REQUIRED","HELD").contains(status));
            assertFalse(review.get("allowCommit").asBoolean());
            assertTrue(review.at("/timing/dueDate").isNull());
            assertTrue(review.at("/timing/mentionsApproval").asBoolean());
            assertEquals("NOT_DETERMINED",review.get("legalValidity").asText());
            if("HELD".equals(status)) assertTrue(review.get("question").isNull());
            else assertFalse(review.get("citations").isEmpty());
            assertEquals(before,dbState(revision));
            assertEquals(draft,currentDraft(flow));
            assertTrue(REQUESTS.isEmpty(),"No calls to shared AI fixture");
            var output=Map.of("preview",Map.of("response",preview),"started",Map.of("response",started),
                    "final",Map.of("response",result));
            Files.write(run.resolve("db-wire.json"),json.writeValueAsBytes(output),StandardOpenOption.CREATE_NEW);
            if("1".equals(System.getenv("CONTRACT_AI_CLAUSES_ENABLED"))){
                var reviews=new LinkedHashMap<String,Object>();
                for(String topic: new TreeSet<>(ContractIntelligenceResponseValidator.CLAUSES.keySet())){
                    String action="clauses/"+topic+"/";
                    for(String method:List.of("start","poll")){
                        String url=draftPath(draft)+"/contract-intelligence/"+action+method;
                        error(outsider.call("POST",url,guard(draft),null,true),404,"RESOURCE_NOT_FOUND");
                        assertEquals(403,owner.call("POST",url,guard(draft),null,false).statusCode());
                        error(owner.call("POST",url,guard(previous),null,true),409,"STALE_REVISION");
                    }
                    var first=read(owner,draft,action+"start");
                    assertEquals("RUNNING",first.at("/clauseReview/status").asText());
                    for(int n=0;n<76;n++){
                        Thread.sleep(3000);
                        var last=read(owner,draft,action+"poll");
                        assertEquals(preview.get("preview"),last.get("preview"));
                        var state=last.at("/clauseReview/status").asText();
                        if("RUNNING".equals(state)) continue;
                        assertEquals(topic,last.at("/clauseReview/topic").asText());
                        boolean factOnly=ContractIntelligenceResponseValidator.CLAUSES.get(topic).citation()==null
                                ||Set.of("DATA_DISPOSAL","LOSS_PROOF","FIX_PROCESS").contains(last.at("/clauseReview/check").asText());
                        if(factOnly) assertTrue(last.at("/clauseReview/citations").isEmpty());
                        assertTrue("HELD".equals(state)||(factOnly?"FACT_ONLY":"REVIEW_REQUIRED").equals(state));
                        assertEquals(before,dbState(revision));
                        assertEquals(draft,currentDraft(flow));
                        assertTrue(REQUESTS.isEmpty());
                        reviews.put(topic,Map.of("started",Map.of("response",first),"final",Map.of("response",last)));
                        System.out.println("CLAUSE_DB_CHECK "+topic+" "+state);
                        break;
                    }
                    assertTrue(reviews.containsKey(topic),"Clause review timeout");
                }
                Files.write(run.resolve("clauses.json"),json.writeValueAsBytes(Map.of("preview",Map.of("response",preview),"reviews",reviews)),StandardOpenOption.CREATE_NEW);
                if(System.getenv("CONTRACT_BROWSER_FRONTEND")!=null){
                    verifyBrowser(flow,draft,run);
                    assertEquals(before,dbState(revision));
                    assertEquals(draft,currentDraft(flow));
                    assertTrue(REQUESTS.isEmpty());
                    System.out.println("CONTRACT_BROWSER_ROLES_AND_IMMUTABILITY_PASS");
                }
            }
            System.out.println("PAYMENT_DB_ACCESS_AND_IMMUTABILITY_PASS "+status);
            return;
        }
        fail("Payment review timeout");
    }
}
