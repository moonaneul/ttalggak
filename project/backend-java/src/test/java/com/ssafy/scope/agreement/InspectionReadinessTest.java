package com.ssafy.scope.agreement;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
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

    private static AgreementMapper.Criterion criterion(long id, boolean required) {
        return new AgreementMapper.Criterion(id, 9, "criterion", "CLIENT", "직접 실행", "정상", "{}", required);
    }

    private static DeliveryMapper.Row delivery(LocalDateTime confirmed) {
        return new DeliveryMapper.Row(15, 8, 9, 32, 1, "SUBMITTED", "demo", "합성 납품", null, 0,
                "hash", LocalDateTime.of(2026, 12, 18, 3, 0), confirmed);
    }
}
