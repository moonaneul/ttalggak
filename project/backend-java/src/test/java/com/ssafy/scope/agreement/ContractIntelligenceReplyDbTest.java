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
class ContractIntelligenceReplyDbTest extends AgreementFlowFixture {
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

    private JsonNode exchange(Case c,int item,String question,String answer) throws Exception {
        var body=new LinkedHashMap<>(askBody(refresh(c),null));
        body.put("itemId",c.posting().path("items").get(item).path("itemId").asText());
        body.put("question",question);
        var sent=c.owner().call("POST",appPath(c)+"/clarifications",body,key(),true);
        assertEquals(201,sent.statusCode(),sent.body());
        var thread=data(sent);
        var reply=new LinkedHashMap<>(replyBody(refresh(c),thread,0,0));
        reply.put("answer",answer);
        var response=c.developer().call("POST",threadPath(thread)+"/replies",reply,key(),true);
        assertEquals(201,response.statusCode(),response.body());
        return data(response);
    }

    @Test void selectedThreadsReachOnlyTheirOwnClause() throws Exception {
        var run=Path.of(System.getenv("CONTRACT_PAYMENT_DB_DIR"));
        assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));
        assertEquals(run.resolve("mysql-data").toRealPath(),
                Path.of(jdbc.queryForObject("SELECT @@datadir",String.class)).toRealPath());
        var c=scenario();
        var a=exchange(c,0,"검수 장비를 정합니다.","그럼 어떤 걸로?");
        var b=exchange(c,1,"버그 접수 창구를 정합니다.","그럼 어디로?");
        var offer=accepted(refresh(c));
        var first=draft(c,offer);
        var selected=applySet(c,offer,first,List.of(selection(b),selection(a)));
        var flow=complete(new Flow(c,offer,selected));
        checkTopics(flow,selected,Map.of("ACCEPTANCE","CHECK_METHOD","DEFECT","FIX_PROCESS"));
    }

    @Test void revisedReplyDoesNotFollowAnotherItemsQuestion() throws Exception {
        var run=Path.of(System.getenv("CONTRACT_PAYMENT_DB_DIR"));
        assertEquals(run.resolve("mysql-data").toRealPath(),
                Path.of(jdbc.queryForObject("SELECT @@datadir",String.class)).toRealPath());
        var c=scenario();
        var original=exchange(c,1,"검수 오차 기준은 어떻게 정할까요?","검수 장비는 어떤 걸로?");
        exchange(c,0,"계약 종료 자료 인계를 검토합니다.","그럼 누가?");
        var other=exchange(c,0,"중도 종료 정산 시점을 정합니다.","언제?");
        var body=new LinkedHashMap<>(replyBody(refresh(c),original,0,0));
        body.put("answer","그럼 몇 건까지?");
        var corrected=c.developer().call("POST",threadPath(original)+"/replies",body,key(),true);
        assertEquals(201,corrected.statusCode(),corrected.body());
        var latest=data(corrected);
        assertNotEquals(selection(original).get("replyId"),selection(latest).get("replyId"));
        var offer=accepted(refresh(c));
        var first=draft(c,offer);
        var applied=applySet(c,offer,first,List.of(selection(latest),selection(other)));
        var flow=complete(new Flow(c,offer,applied));
        checkTopics(flow,applied,Map.of("ACCEPTANCE","CHECK_RESULT","EXIT_TERMS","EXIT_SETTLEMENT"));
    }

    @Test void twoActiveQuestionsForOneClauseAreHeld() throws Exception {
        var run=Path.of(System.getenv("CONTRACT_PAYMENT_DB_DIR"));
        assertEquals(run.resolve("mysql-data").toRealPath(),
                Path.of(jdbc.queryForObject("SELECT @@datadir",String.class)).toRealPath());
        var c=scenario();
        var first=exchange(c,0,"검수 기기를 논의합니다.","어떤 걸로?");
        var second=exchange(c,1,"검수 통과 기준을 정합니다.","몇 건까지?");
        var offer=accepted(refresh(c));
        var applied=applySet(c,offer,draft(c,offer),List.of(selection(first),selection(second)));
        var flow=complete(new Flow(c,offer,applied));
        checkTopics(flow,applied,Map.of("ACCEPTANCE","HELD"));
    }

    private void checkTopics(Flow flow,JsonNode selected,Map<String,String> expected) throws Exception {
        var c=flow.c();
        var d=currentDraft(flow);
        var outsider=member();
        for(String topic:new TreeSet<>(expected.keySet())){
            String action="clauses/"+topic+"/";
            String path=draftPath(d)+"/contract-intelligence/"+action;
            error(outsider.call("POST",path+"start",guard(d),null,true),404,"RESOURCE_NOT_FOUND");
            error(c.owner().call("POST",path+"start",guard(selected),null,true),409,"STALE_REVISION");
            var actor=topic.equals("DEFECT")?c.developer():c.owner();
            var result=read(actor,d,action+"start");
            for(int n=0;n<90 && "RUNNING".equals(result.at("/clauseReview/status").asText());n++){
                Thread.sleep(1000);
                result=read(actor,d,action+"poll");
            }
            if ("HELD".equals(expected.get(topic))) {
                assertEquals("HELD",result.at("/clauseReview/status").asText());
                assertTrue(result.at("/clauseReview/check").isNull());
                assertTrue(result.at("/clauseReview/citations").isEmpty());
            } else {
                assertEquals(expected.get(topic),result.at("/clauseReview/check").asText());
            }
            assertTrue(REQUESTS.isEmpty(),"No requests to the shared AI service");
            assertFalse(result.toString().contains("그럼"));
            assertEquals(d,currentDraft(flow));
            System.out.println("SELECTED_REPLY_PASS "+topic);
        }
    }
}
