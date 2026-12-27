package com.ssafy.scope.agreement;

import com.ssafy.scope.auth.Member;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.review.ReviewAccess;
import java.util.function.Supplier;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

import static com.ssafy.scope.agreement.ChangeDtos.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class WorkRequestWorkflowTest {
    private final ChangeMapper changes = mock(ChangeMapper.class);
    private final ChangeAccess access = mock(ChangeAccess.class);
    private final DeliveryAccess existingWork = mock(DeliveryAccess.class);
    private final ContractDraftMapper contractRows = mock(ContractDraftMapper.class);
    private final AgreementMapper agreements = mock(AgreementMapper.class);
    private final IdempotentCommands commands = mock(IdempotentCommands.class);
    private final JsonMapper json = JsonMapper.builder().build();
    private final ChangeService service = new ChangeService(changes, access, contractRows, agreements, null, null,
            commands, null, json, null, existingWork);

    @BeforeEach
    void sendCommands() {
        when(commands.run(anyLong(), anyString(), anyString(), any(), eq(WorkRequest.class), any()))
                .thenAnswer(call -> call.<Supplier<WorkRequest>>getArgument(5).get());
    }

    @Test
    void manualClassificationChangesOnlyTheRequest() {
        var before = row("UNKNOWN", "WAITING", 1, null);
        var after = row("CORRECTION", "WAITING", 2, null);
        when(access.request(15)).thenReturn(before);
        when(changes.lockRequest(15)).thenReturn(before);
        when(changes.request(15)).thenReturn(after);
        when(existingWork.lockExistingWork(8, null)).thenReturn(locked(32));
        when(changes.classify(15, 1, "CORRECTION")).thenReturn(1);

        assertEquals("CORRECTION", service.classify(15, new Classification(1L, 2L, ManualKind.CORRECTION), "classify").kind());
        verify(changes).event(eq(32L), eq(8L), anyString(), eq("CLASSIFIED"), eq(15L),
                argThat(detail -> json.readTree(detail).path("previousKind").asText().equals("UNKNOWN")));
        verifyNoInteractions(contractRows, agreements);
    }

    @Test
    void resultNeedsClientConfirmationAndReworkUsesTheSameRequest() {
        var before = row("CORRECTION", "WAITING", 1, null);
        var waiting = row("CORRECTION", "AWAITING_CHECK", 2, null);
        var rework = row("CORRECTION", "DISCUSSING", 3, null);
        var resubmitted = row("CORRECTION", "AWAITING_CHECK", 4, null);
        var approved = row("CORRECTION", "DONE", 5, null);
        when(access.request(15)).thenReturn(before);
        when(existingWork.lockExistingWork(8, "DEVELOPER")).thenReturn(locked(32));
        when(existingWork.lockExistingWork(8, "CLIENT")).thenReturn(locked(31));
        when(changes.lockRequest(15)).thenReturn(before, waiting, rework, resubmitted);
        when(changes.request(15)).thenReturn(waiting, rework, resubmitted, approved);
        when(changes.correction(15, 1, "WAITING", "AWAITING_CHECK")).thenReturn(1);
        when(changes.correction(15, 2, "AWAITING_CHECK", "DISCUSSING")).thenReturn(1);
        when(changes.correction(15, 3, "DISCUSSING", "AWAITING_CHECK")).thenReturn(1);
        when(changes.correction(15, 4, "AWAITING_CHECK", "DONE")).thenReturn(1);

        assertEquals("AWAITING_CHECK", service.correction(15, command(CorrectionAction.SUBMIT_RESULT, 1), "result").status());
        assertEquals("DISCUSSING", service.correction(15, command(CorrectionAction.REQUEST_REWORK, 2), "rework").status());
        assertEquals("AWAITING_CHECK", service.correction(15, command(CorrectionAction.SUBMIT_RESULT, 3), "resubmit").status());
        assertEquals("DONE", service.correction(15, command(CorrectionAction.CONFIRM, 4), "confirm").status());
        verify(changes, times(2)).event(eq(32L), eq(8L), anyString(), eq("SUBMIT_RESULT"), eq(15L), anyString());
        verify(changes).event(eq(31L), eq(8L), anyString(), eq("REQUEST_REWORK"), eq(15L), anyString());
        verify(changes).event(eq(31L), eq(8L), anyString(), eq("CONFIRM"), eq(15L), anyString());
        verifyNoInteractions(contractRows, agreements);
    }

    @Test
    void oldVersionsAndInspectionCorrectionsCannotUseTheGeneralWorkflow() {
        var inspection = row("CORRECTION", "WAITING", 2, 31L);
        when(access.request(15)).thenReturn(inspection);
        when(existingWork.lockExistingWork(8, "DEVELOPER")).thenReturn(locked(32));
        when(changes.lockRequest(15)).thenReturn(inspection);

        assertEquals("STALE_REVISION", assertThrows(ApiException.class,
                () -> service.correction(15, command(CorrectionAction.SUBMIT_RESULT, 1), "stale")).code);
        assertEquals("STATE_CONFLICT", assertThrows(ApiException.class,
                () -> service.correction(15, command(CorrectionAction.SUBMIT_RESULT, 2), "inspection")).code);
        verify(changes, never()).correction(anyLong(), anyLong(), anyString(), anyString());
        verify(changes, never()).event(anyLong(), anyLong(), anyString(), anyString(), anyLong(), anyString());
    }

    private static CorrectionCommand command(CorrectionAction action, long version) {
        return new CorrectionCommand(version, 2L, action, "합성 확인 내용", null);
    }

    private static ChangeMapper.Request row(String kind, String status, long version, Long inspectionId) {
        return new ChangeMapper.Request(15, 8, 9, 31, kind, status, "합성 요청", null, version, inspectionId);
    }

    private static ContractDraftService.Locked locked(long actor) {
        var member = new Member(actor, "synthetic", "합성", null, "USER", "ACTIVE", 1);
        var invitation = new ReviewAccess.Direct(4, 31, 32, 1, "hash", "{}", null);
        return new ContractDraftService.Locked(new ReviewAccess.Basis(member, null, null, null, invitation),
                new ContractDraftMapper.Space(8, null, 4L, "DEVELOPING", 2));
    }
}
