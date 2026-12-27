package com.ssafy.scope.agreement;

import com.ssafy.scope.auth.Member;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.draft.DraftHash;
import com.ssafy.scope.notification.NotificationService;
import com.ssafy.scope.review.ReviewAccess;
import java.time.LocalDateTime;
import java.util.List;
import java.util.function.Supplier;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class EarlyClosureServiceTest {
    private final DeliveryAccess access = mock(DeliveryAccess.class);
    private final AgreementMapper agreements = mock(AgreementMapper.class);
    private final DeliveryMapper deliveries = mock(DeliveryMapper.class);
    private final SettlementMapper settlement = mock(SettlementMapper.class);
    private final EarlyClosureMapper rows = mock(EarlyClosureMapper.class);
    private final IdempotentCommands commands = mock(IdempotentCommands.class);
    private final NotificationService notifications = mock(NotificationService.class);
    private final JsonMapper json = JsonMapper.builder().build();
    private final EarlyClosureService service = new EarlyClosureService(access, agreements, deliveries, settlement,
            rows, commands, notifications, new DraftHash(json), json);
    private final LocalDateTime now = LocalDateTime.of(2026, 12, 18, 4, 0);

    @BeforeEach
    void setup() {
        when(commands.run(anyLong(), anyString(), anyString(), any(), eq(EarlyClosureService.Offer.class), any()))
                .thenAnswer(call -> call.<Supplier<EarlyClosureService.Offer>>getArgument(5).get());
        when(agreements.confirmedRevision(8)).thenReturn(9L);
        when(deliveries.current(8)).thenReturn(null);
        when(access.currentForExistingWork(any(), eq(9L))).thenReturn(new AgreementDtos.Confirmed(
                "8", "9", 2, "agreement", null, json.readTree("{\"amountWon\":100000}"), List.of()));
        when(rows.outstanding(8)).thenReturn(List.of(new EarlyClosureMapper.Request(27, 1, "WAITING", "합성 요청")));
        when(rows.lastId()).thenReturn(15L);
        when(access.lockExistingWork(8, null)).thenReturn(locked(31, "DEVELOPING"));
    }

    @Test
    void twoPartiesConfirmSameBasisAndClosureDoesNotReplaceContractOrPayments() {
        var proposal = submit();
        assertTrue(proposal.mine());
        assertEquals(100000, proposal.snapshot().basis().remainingWon());
        assertEquals("합성 요청", proposal.snapshot().basis().outstandingRequests().getFirst().description());
        assertEquals(List.of("SUBMIT"), proposal.decisions().stream().map(AgreementDtos.Receipt::action).toList());
        verify(rows, never()).close(anyLong(), anyLong(), anyLong(), anyLong());

        var answer = new EarlyClosureService.Respond(EarlyClosureService.Decision.ACCEPT, proposal.snapshotHash(), true);
        assertEquals(403, assertThrows(ApiException.class, () -> service.respond(8, 15, answer, "self")).status);

        when(access.lockExistingWork(8, null)).thenReturn(locked(32, "DEVELOPING"));
        when(rows.close(8, 9, 15, 2)).thenReturn(1);
        doAnswer(call -> {
            when(rows.lock(8, 15)).thenReturn(stored(proposal, "APPROVED"));
            when(agreements.decisions(15)).thenReturn(List.of(new AgreementMapper.Decision(31, "SUBMIT", proposal.snapshotHash(), now),
                    new AgreementMapper.Decision(32, "ACCEPT", proposal.snapshotHash(), now)));
            return 1;
        }).when(agreements).terminal(15, "APPROVED");
        assertEquals("APPROVED", service.respond(8, 15, answer, "respond").status());
        verify(rows).close(8, 9, 15, 2);
        verify(notifications).earlyClosure(31, 8, 15, "APPROVED");
        verify(settlement, never()).complete(anyLong(), anyLong());
        verify(settlement, never()).snapshotCreate(anyLong(), anyLong(), anyLong(), anyLong(), anyLong(), anyString(), anyString(), anyLong());
    }

    @Test
    void changesToOpenRequestsInvalidateAnEarlierClosureProposalEvenAtSameEpoch() {
        var proposal = submit();
        when(access.lockExistingWork(8, null)).thenReturn(locked(32, "DEVELOPING"));
        when(rows.outstanding(8)).thenReturn(List.of(new EarlyClosureMapper.Request(27, 2, "WAITING", "합성 요청")));
        var answer = new EarlyClosureService.Respond(EarlyClosureService.Decision.ACCEPT, proposal.snapshotHash(), true);
        assertEquals("STALE_REVISION", assertThrows(ApiException.class, () -> service.respond(8, 15, answer, "stale")).code);
        verify(agreements, never()).terminal(15, "APPROVED");
        verify(rows, never()).close(anyLong(), anyLong(), anyLong(), anyLong());
    }

    private EarlyClosureService.Offer submit() {
        doAnswer(call -> {
            String snapshot = call.getArgument(6);
            String hash = call.getArgument(7);
            when(rows.lock(8, 15)).thenReturn(new EarlyClosureMapper.Proposal(15, 31, 32, "PENDING", hash, snapshot));
            when(agreements.decisions(15)).thenReturn(List.of(new AgreementMapper.Decision(31, "SUBMIT", hash, now)));
            return null;
        }).when(rows).submit(eq(8L), eq(31L), eq(32L), eq(9L), isNull(), eq(2L), anyString(), anyString());
        var state = service.state(8, null);
        return service.propose(8, new EarlyClosureService.Propose(2L, state.basisHash(),
                "일정 변경", "", "남은 요청은 별도로 전달", "잔액은 별도 합의 일정에 지급", true), "submit");
    }

    private EarlyClosureMapper.Proposal stored(EarlyClosureService.Offer offer, String status) {
        return new EarlyClosureMapper.Proposal(15, 31, 32, status, offer.snapshotHash(), json.writeValueAsString(offer.snapshot()));
    }

    private static ContractDraftService.Locked locked(long actor, String phase) {
        var member = new Member(actor, "synthetic", "합성", null, "USER", "ACTIVE", 1);
        var invitation = new ReviewAccess.Direct(4, 31, 32, 1, "hash", "{}", null);
        return new ContractDraftService.Locked(new ReviewAccess.Basis(member, null, null, null, invitation),
                new ContractDraftMapper.Space(8, null, 4L, phase, 2));
    }
}
