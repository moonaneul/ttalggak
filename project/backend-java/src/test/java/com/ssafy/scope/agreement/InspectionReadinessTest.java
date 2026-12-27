package com.ssafy.scope.agreement;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import java.util.LinkedHashMap;
import com.ssafy.scope.draft.DraftHash;
import tools.jackson.databind.json.JsonMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class InspectionReadinessTest {
    private final AgreementMapper.Criterion required = criterion(10, true);
    private final AgreementMapper.Criterion optional = criterion(11, false);
    private final DeliveryMapper.Artifact evidence = new DeliveryMapper.Artifact(30, "합성 증빙", "https://example.com/test");

    @Test
    void reviewNeedsPassingRequiredChecksAndAtLeastOneArtifact() {
        var criteria = List.of(required, optional);
        var passing = new DeliveryMapper.Check(20, 10, "PASS", "정상 작동");
        assertNotNull(DeliveryService.reviewRequestBlock(criteria, List.of(passing), List.of()));
        for (var result : List.of("FAIL", "NOT_RUN")) {
            var incomplete = new DeliveryMapper.Check(20, 10, result, "확인 기록");
            assertNotNull(DeliveryService.reviewRequestBlock(criteria, List.of(incomplete), List.of(evidence)));
        }
        assertNull(DeliveryService.reviewRequestBlock(criteria, List.of(passing), List.of(evidence)));
    }

    @Test
    void noCriteriaMissingObservationBlockedAndFailureHaveDifferentRemedies() {
        var confirmed = delivery(LocalDateTime.of(2026, 12, 18, 4, 0));
        var absent = InspectionService.acceptanceBlock(confirmed, List.of(), Map.of(), false);
        assertTrue(absent.contains("기준이 없어요"));
        assertEquals(absent, InspectionService.acceptanceBlock(confirmed, List.of(optional), Map.of(), false));
        var criteria = List.of(required);
        assertTrue(InspectionService.acceptanceBlock(confirmed, criteria, Map.of(), false).contains("확인하지 않은"));
        for (String state : List.of("BLOCKED", "EVIDENCE_PENDING", "FAIL", "RECHECK")) {
            var observation = new DeliveryMapper.Observation(21, 10, 31, state, "항목 확인", "[]", 1);
            String reason = InspectionService.acceptanceBlock(confirmed, criteria, Map.of(10L, observation), false);
            assertTrue(reason.contains(List.of("FAIL", "RECHECK").contains(state) ? "수정 결과" : "도움이나 증빙"));
        }
    }

    @Test
    void acceptanceNeedsAccessAndAResponseToEveryOpenHelpRequest() {
        var criteria = List.of(required, optional);
        var passed = new DeliveryMapper.Observation(19, 10, 31, "PASS", "정상", "[]", 1);
        var observations = Map.of(10L, passed);
        assertNotNull(InspectionService.acceptanceBlock(delivery(null), criteria, observations, false));
        var confirmed = delivery(LocalDateTime.of(2026, 12, 18, 4, 0));
        assertNotNull(InspectionService.acceptanceBlock(confirmed, criteria, observations, true));
        assertNull(InspectionService.acceptanceBlock(confirmed, criteria, observations, false));
        var mapper = mock(DeliveryMapper.class);
        when(mapper.helpItems(13)).thenReturn(List.of(new DeliveryMapper.HelpItem(10, 1)));
        var open = new DeliveryMapper.Help(13, 8, 9, 15, 16, "OPEN", 1);
        var waiting = new DeliveryMapper.Observation(18, 10, 31, "BLOCKED", "확인 어려움", "[]", 1);
        assertTrue(InspectionService.unresolvedHelp(mapper, List.of(open), Map.of(10L, waiting)));
        assertFalse(InspectionService.unresolvedHelp(mapper, List.of(open), observations));
        var blocked = new DeliveryMapper.Observation(21, 11, 31, "BLOCKED", "확인 어려움", "[]", 2);
        assertNotNull(InspectionService.acceptanceBlock(confirmed, criteria, Map.of(10L, passed, 11L, blocked), false));
    }

    @Test
    void legacyDeliveryHashRemainsValidAndNewCheckDetailsAreBoundToIt() {
        var mapper = mock(DeliveryMapper.class);
        var row = delivery(null);
        var checks = List.of(new DeliveryMapper.Check(20, 10, "PASS", "정상 작동"));
        when(mapper.artifacts(row.id())).thenReturn(List.of(evidence));
        when(mapper.checks(row.id())).thenReturn(checks);
        when(mapper.corrections(row.id())).thenReturn(List.of());
        var json = JsonMapper.builder().build();
        var hashes = new DraftHash(json);
        var service = new DeliveryService(mapper, null, null, null, null, null, hashes, json, null);
        var legacy = new LinkedHashMap<String,Object>();
        legacy.put("workspaceId",row.workspaceId());
        legacy.put("revisionId",row.revisionId());
        legacy.put("deliveryNo",row.deliveryNo());
        legacy.put("releaseRef",row.releaseRef());
        legacy.put("notes",row.notes());
        legacy.put("previousDeliveryId",row.previousDeliveryId());
        legacy.put("artifacts",List.of(evidence));
        legacy.put("checks",checks);
        legacy.put("corrections",List.of());
        String oldHash = hashes.canonical(legacy);
        assertEquals(oldHash,service.hash(row));
        when(mapper.checkDetails(row.workspaceId(),row.submittedBy(),row.id()))
                .thenReturn("{\"10\":{\"testEnvironment\":\"Chrome\",\"testInput\":\"합성 입력\",\"evidenceArtifactIds\":[\"30\"]}}");
        String newHash = service.hash(row);
        assertNotEquals(oldHash,newHash);
        when(mapper.checkDetails(row.workspaceId(),row.submittedBy(),row.id()))
                .thenReturn("{\"10\":{\"testEnvironment\":\"Chrome\",\"testInput\":\"다른 입력\",\"evidenceArtifactIds\":[\"30\"]}}");
        assertNotEquals(newHash,service.hash(row));
    }

    private static AgreementMapper.Criterion criterion(long id, boolean required) {
        return new AgreementMapper.Criterion(id, 9, "criterion", "CLIENT", "직접 실행", "정상", "{}", required);
    }

    private static DeliveryMapper.Row delivery(LocalDateTime confirmed) {
        return new DeliveryMapper.Row(15, 8, 9, 32, 1, "SUBMITTED", "demo", "합성 납품", null, 0,
                "hash", LocalDateTime.of(2026, 12, 18, 3, 0), confirmed);
    }
}
