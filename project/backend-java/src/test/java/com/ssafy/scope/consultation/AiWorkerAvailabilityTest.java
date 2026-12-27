package com.ssafy.scope.consultation;

import com.ssafy.scope.auth.*;
import com.ssafy.scope.common.*;
import com.ssafy.scope.draft.*;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class AiWorkerAvailabilityTest {
    @ParameterizedTest
    @CsvSource({"CONSULT,consult","RECOMMEND,recommend","COMPARE,compare","CHANGE,change","REVIEW_GUIDE,review-guide"})
    void matchesGlobalAndPerTaskWorkerConfiguration(AiWorkerAvailability.Task task, String flag) {
        var env = new MockEnvironment();
        var availability = new AiWorkerAvailability(env);
        availability.requireEnabled(task);
        env.setProperty("app.ai." + flag + "-worker.enabled", "false");
        assertThrows(ApiException.class, () -> availability.requireEnabled(task));
        for (var other : AiWorkerAvailability.Task.values()) {
            if (other != task) availability.requireEnabled(other);
        }
        env.setProperty("app.ai." + flag + "-worker.enabled", "true");
        env.setProperty("app.ai.worker.enabled", "false");
        assertThrows(ApiException.class, () -> availability.requireEnabled(task));
    }

    @Test void disabledConsultationDoesNotQueueSpendQuotaOrWriteFiles() {
        var members = mock(MemberMapper.class);
        var drafts = mock(DraftService.class);
        var runs = mock(ConsultationMapper.class);
        var store = mock(AiSnapshotStore.class);
        var json = JsonMapper.builder().build();
        var commands = new IdempotentCommands(mock(IdempotencyMapper.class), json);
        var availability = new AiWorkerAvailability(new MockEnvironment().withProperty("app.ai.worker.enabled", "false"));
        var service = new ConsultationTransactions(members, mock(DraftMapper.class), drafts, runs,
                mock(ConsultationInputBuilder.class), commands, store, mock(ConsultationPolicy.class),
                json, mock(ConsultResponseValidator.class), 20, availability);
        when(members.lock(1L)).thenReturn(new Member(1L,"client","test",null,"USER","ACTIVE",0L));
        when(drafts.consultationBasis(3L,1L)).thenReturn(new DraftDtos.DraftView(
                "3","예약","예약 화면",List.of(),DraftDtos.BudgetMode.NEGOTIABLE,null,
                DraftDtos.DeadlineMode.NEGOTIABLE,null,1L,"hash",false,true,List.of(),List.of()));
        var start = new ConsultationDtos.Start(1L, true, ConsultationPolicy.VERSION);
        SecurityContextHolder.getContext().setAuthentication(UsernamePasswordAuthenticationToken.authenticated(
                new SessionActor(1L,0L,"USER"), null, List.of()));
        try {
            var failure = assertThrows(ApiException.class, () -> service.start(3L, start, "disabled"));
            assertEquals(503, failure.status);
            assertEquals("AI_SERVICE_NOT_CONFIGURED", failure.code);
            verify(runs).active(1L,3L);
            verifyNoMoreInteractions(runs);
            verifyNoInteractions(store);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
