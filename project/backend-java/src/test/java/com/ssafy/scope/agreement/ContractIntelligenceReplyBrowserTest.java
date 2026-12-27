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
@EnabledIfEnvironmentVariable(named="CONTRACT_BROWSER_DIST",matches=".+")
class ContractIntelligenceReplyBrowserTest extends AgreementFlowFixture {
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
    private String syntheticLogin(Browser actor){
        String login=jdbc.queryForObject("SELECT login_id FROM members WHERE id=?",String.class,actor.id);
        assertTrue(login!=null && login.matches("m_[a-f0-9]{12}"));
        return login;
    }

    @Test void twoRolesFromQuestionsToReview() throws Exception {
        var run=Path.of(System.getenv("CONTRACT_PAYMENT_DB_DIR"));
        assertEquals("ddalkkak_auth_test",jdbc.queryForObject("SELECT DATABASE()",String.class));
        assertEquals(run.resolve("mysql-data").toRealPath(),
                Path.of(jdbc.queryForObject("SELECT @@datadir",String.class)).toRealPath());
        for(int variant=0;variant<3;variant++){
            var c=scenario();
            profile(c.owner(),true);
            profile(c.developer(),true);
            runBrowser(c,run,variant);
            verifyAgreement(c,variant);
            assertTrue(REQUESTS.isEmpty(),"No calls to shared AI service");
        }
    }

    private void verifyAgreement(Case c,int variant) {
        var app=c.application().path("applicationId").asLong();
        var workspace=jdbc.queryForObject("""
                SELECT w.id FROM workspaces w JOIN selection_offers o ON o.id=w.source_offer_id
                WHERE o.application_id=? AND w.phase='CLOSED_NORMAL'
                """,Long.class,app);
        assertEquals(List.of("CHANGES_REQUESTED","ACCEPTED"),jdbc.queryForList("""
                SELECT i.status FROM inspections i JOIN deliveries d ON d.id=i.delivery_id
                JOIN workspaces w ON w.id=i.workspace_id AND w.current_revision_id=i.revision_id
                WHERE w.id=? AND d.workspace_id=w.id AND d.revision_id=w.current_revision_id
                  AND d.submitted_by=? AND i.client_id=? AND d.access_confirmed_at IS NOT NULL
                  AND d.submitted_at IS NOT NULL AND (i.attempt_no=1 OR w.current_delivery_id=d.id)
                ORDER BY i.attempt_no
                """,String.class,workspace,c.developer().id,c.owner().id));
        assertEquals(2,jdbc.queryForObject("""
                SELECT COUNT(DISTINCT r.criterion_id) FROM inspections i JOIN inspection_results r ON i.id=r.inspection_id
                WHERE i.workspace_id=? AND i.status='ACCEPTED' AND r.observed_by=? AND r.result='PASS'
                """,Integer.class,workspace,c.owner().id));
        assertEquals(variant==2?2:1,jdbc.queryForObject("""
                SELECT COUNT(*) FROM work_requests q JOIN delivery_corrections f ON f.work_request_id=q.id
                JOIN inspection_results r ON r.inspection_id=f.origin_inspection_id AND r.criterion_id=f.criterion_id
                  AND r.sequence_no=q.origin_observed_sequence AND r.result IN ('FAIL','RECHECK')
                JOIN deliveries d ON d.id=f.delivery_id AND d.previous_delivery_id=f.previous_delivery_id
                JOIN delivery_artifacts a ON a.id=f.artifact_id AND a.delivery_id=d.id
                JOIN workspaces w ON w.id=d.workspace_id AND w.current_delivery_id=d.id
                WHERE w.id=? AND q.origin_delivery_id=d.previous_delivery_id AND q.origin_criterion_id=f.criterion_id
                  AND q.origin_inspection_id=f.origin_inspection_id AND q.requester_id=? AND q.status='DONE'
                  AND q.completed_at IS NOT NULL AND f.correction_text=CONCAT(r.actual_result,' 해결')
                """,Integer.class,workspace,c.owner().id));
        long total=variant==0?3010000L:3020000L;
        assertEquals(1,jdbc.queryForObject("""
                SELECT COUNT(*) FROM workspaces w JOIN settlements s ON s.workspace_id=w.id
                JOIN completion_snapshots c ON c.workspace_id=w.id AND c.settlement_id=s.id
                JOIN inspections i ON i.id=s.inspection_id AND i.status='ACCEPTED'
                WHERE w.id=? AND s.status='COMPLETE' AND s.agreed_total=? AND c.created_by=?
                  AND w.closed_at>=s.completed_at AND c.inspection_id=i.id
                  AND w.current_delivery_id=c.delivery_id AND s.delivery_id=c.delivery_id
                  AND i.delivery_id=c.delivery_id AND w.current_revision_id=c.revision_id
                  AND s.revision_id=c.revision_id AND i.revision_id=c.revision_id
                  AND JSON_EXTRACT(c.summary_json,'$.settlement.receivedTotalWon')=s.agreed_total
                  AND JSON_EXTRACT(c.summary_json,'$.settlement.remainingWon')=0
                  AND JSON_EXTRACT(c.summary_json,'$.settlement.pendingTotalWon')=0
                  AND JSON_EXTRACT(c.summary_json,'$.settlement.unresolvedDisputes')=0
                """,Integer.class,workspace,total,c.owner().id));
        var receipts=jdbc.queryForList("""
                SELECT CONCAT(CAST(p.amount AS SIGNED),':',p.status,':',e.decision,':',IFNULL(old.status,'-'))
                FROM payment_records p JOIN payment_receipt_events e ON e.payment_record_id=p.id
                JOIN settlements s ON s.id=p.settlement_id AND s.workspace_id=p.workspace_id
                JOIN agreement_revisions r ON r.id=s.revision_id AND p.agreement_hash=r.snapshot_hash
                LEFT JOIN payment_records old ON old.id=p.supersedes_record_id AND old.settlement_id=s.id
                WHERE p.workspace_id=? AND p.recorded_by=? AND e.actor_id=? ORDER BY p.id
                """,String.class,workspace,c.owner().id,c.developer().id);
        assertEquals(switch(variant){
            case 0 -> List.of("1000000:CONFIRMED:CONFIRM:-","2010000:CONFIRMED:CONFIRM:-");
            case 1 -> List.of("3020000:CONFIRMED:CONFIRM:-");
            default -> List.of("1200000:DISPUTED:DISPUTE:-","3020000:CONFIRMED:CONFIRM:DISPUTED");
        },receipts);
        assertEquals(receipts.size(),jdbc.queryForObject("SELECT COUNT(*) FROM payment_records WHERE workspace_id=?",Integer.class,workspace));
        var feedback=jdbc.queryForList("""
                SELECT CONCAT(f.author_id,':',f.recipient_id,':',JSON_LENGTH(f.tags))
                FROM project_feedback f JOIN completion_snapshots c ON c.workspace_id=f.workspace_id
                WHERE f.workspace_id=? AND CHAR_LENGTH(f.body) BETWEEN 1 AND 300
                  AND f.submitted_at>=c.created_at AND LOCATE(f.body,CAST(c.summary_json AS CHAR))=0
                ORDER BY f.id
                """,String.class,workspace);
        String fromOwner=c.owner().id+":"+c.developer().id+":"+List.of(3,0,1).get(variant);
        String fromDeveloper=c.developer().id+":"+c.owner().id+":"+List.of(1,2,3).get(variant);
        assertEquals(variant==1?List.of(fromDeveloper,fromOwner):List.of(fromOwner,fromDeveloper),feedback);
        if(variant==2) assertEquals(300,jdbc.queryForObject(
                "SELECT CHAR_LENGTH(body) FROM project_feedback WHERE workspace_id=? AND author_id=?",
                Integer.class,workspace,c.owner().id));
        int reports=variant==2?2:1;
        assertEquals(reports,jdbc.queryForObject("""
                SELECT COUNT(*) FROM reports r JOIN project_feedback f ON f.id=r.target_id
                WHERE r.target_kind='REVIEW' AND f.workspace_id=?
                """,Integer.class,workspace));
        var reporters=jdbc.queryForList("""
                SELECT r.reporter_id FROM reports r JOIN project_feedback f ON f.id=r.target_id
                WHERE r.target_kind='REVIEW' AND r.status='RECEIVED' AND f.workspace_id=?
                  AND f.reported_at IS NOT NULL AND f.reported_by=r.reporter_id AND f.recipient_id=r.reporter_id
                  AND f.report_reason=r.reason_code AND r.reason_code=?
                  AND JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json,'$.reviewAuthorId'))=CAST(f.author_id AS CHAR)
                  AND JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json,'$.reviewText'))=f.body
                  AND COALESCE(JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json,'$.evidenceUrl')),'')=
                      CASE WHEN ?=1 THEN '' ELSE CONCAT('https://example.com/synthetic-report/',IF(r.reporter_id=?,0,1)) END
                ORDER BY r.id
                """,Long.class,workspace,List.of("SPAM","ABUSE","OTHER").get(variant),variant,c.owner().id);
        assertEquals(switch(variant){
            case 0 -> List.of(c.owner().id);
            case 1 -> List.of(c.developer().id);
            default -> List.of(c.owner().id,c.developer().id);
        },reporters);
        var decisions=jdbc.queryForList("""
                SELECT CONCAT(p.status,':',d.action,':',d.actor_id)
                FROM proposals p JOIN proposal_decisions d ON d.proposal_id=p.id AND d.workspace_id=p.workspace_id
                JOIN agreement_revisions r ON r.id=p.candidate_revision_id AND r.workspace_id=p.workspace_id
                JOIN workspaces w ON w.id=p.workspace_id
                WHERE p.workspace_id=? AND p.kind='INITIAL' AND p.snapshot_hash=d.snapshot_hash
                    AND p.snapshot_hash=r.snapshot_hash AND
                    ((p.status='REJECTED' AND r.status='FROZEN' AND r.confirmed_at IS NULL)
                    OR (p.status='APPROVED' AND r.status='CONFIRMED' AND w.current_revision_id=r.id
                        AND r.version_no=1 AND r.confirmed_at IS NOT NULL))
                ORDER BY d.id
                """,String.class,workspace);
        assertEquals(List.of("REJECTED:SUBMIT:"+c.owner().id,"REJECTED:REJECT:"+c.developer().id,
                "APPROVED:SUBMIT:"+c.owner().id,"APPROVED:ACCEPT:"+c.developer().id),decisions);
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM agreement_revisions WHERE workspace_id=? AND status='CONFIRMED'",Integer.class,workspace));
    }

    private void runBrowser(Case c,Path run,int variant) throws Exception {
        var log=run.resolve("browser-"+variant+".log");
        var command=new ProcessBuilder(System.getenv("CONTRACT_BROWSER_NODE"),"tests/contract-reply-browser.mjs")
                .directory(Path.of(System.getenv("CONTRACT_BROWSER_FRONTEND")).toFile())
                .redirectErrorStream(true).redirectOutput(log.toFile());
        command.environment().keySet().removeIf(key->!Set.of("SYSTEMROOT","WINDIR","PATH","TMP","TEMP","USERPROFILE",
            "LOCALAPPDATA","APPDATA","PROGRAMFILES","PROGRAMFILES(X86)","COMSPEC","SYSTEMDRIVE","NUMBER_OF_PROCESSORS",
            "CONTRACT_BROWSER_EXE","CONTRACT_BROWSER_DIST","CONTRACT_BROWSER_PORT").contains(key.toUpperCase(Locale.ROOT)));
        var profileRoot=Path.of(System.getenv("CONTRACT_BROWSER_DIST")).getParent().toString();
        command.environment().put("TEMP",profileRoot);
        command.environment().put("TMP",profileRoot);
        var payload=json.writeValueAsBytes(Map.of("port",port,"app",c.application().path("applicationId").asText(),
                "posting",c.posting().path("postingId").asText(),"variant",variant,"output",run.toString(),
                "owner",syntheticLogin(c.owner()),"developer",syntheticLogin(c.developer())));
        var child=command.start();
        try {
            try(var input=child.getOutputStream()){input.write(payload);}
            assertTrue(child.waitFor(420,java.util.concurrent.TimeUnit.SECONDS),"Contract browser timeout");
            assertEquals(0,child.exitValue(),"Check "+log);
            System.out.println("REPLY_BROWSER_PASS "+variant);
        } finally {
            if(child.isAlive()){
                child.descendants().forEach(ProcessHandle::destroy);
                child.destroyForcibly();
            }
        }
    }
}
