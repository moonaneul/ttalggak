package com.ssafy.scope.report;

import com.ssafy.scope.auth.AccessPolicy;
import com.ssafy.scope.auth.Member;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.ApiExceptionHandler;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.posting.PostingMapper;
import java.time.LocalDateTime;
import java.util.List;
import java.util.function.Supplier;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ReportServiceTest {
    private final AccessPolicy access = mock(AccessPolicy.class);
    private final PostingMapper postings = mock(PostingMapper.class);
    private final ReportMapper reports = mock(ReportMapper.class);
    private final IdempotentCommands commands = mock(IdempotentCommands.class);
    private final ReportService service = new ReportService(access, postings, reports, commands);
    private static final LocalDateTime TIME = LocalDateTime.of(2026, 12, 17, 12, 0);

    @BeforeEach
    void runCommandBodies() {
        when(commands.run(anyLong(), anyString(), anyString(), any(), eq(ReportService.Receipt.class), any()))
                .thenAnswer(invocation -> invocation.<Supplier<ReportService.Receipt>>getArgument(5).get());
        when(reports.pendingReport(9, 30)).thenReturn(null);
    }

    @Test
    void recordsOnlyThePublicPostingSnapshotAndStopsStaleSubmissions() {
        when(access.lockUser()).thenReturn(member(9, "USER"));
        when(postings.publicDetail(30)).thenReturn(posting(8));
        when(reports.lastId()).thenReturn(60L);

        var result = service.receive(submission("5"), "one");
        assertEquals(new ReportService.Receipt("60", ReportService.Status.RECEIVED), result);
        verify(reports).receive(9, 30, 5, "합성 공고", "SPAM", "공고 제목 관련 신고");
        verify(postings).publicDetail(30);
        verifyNoMoreInteractions(postings);
        assertEquals("STALE_REVISION", assertThrows(ApiException.class,
                () -> service.receive(submission("4"), "stale")).code);
        verify(reports, times(1)).receive(anyLong(), anyLong(), anyLong(), anyString(), anyString(), anyString());
    }

    @Test
    void ownAndHiddenPostingsCannotBeReportedAndPendingReportsAreReused() {
        when(access.lockUser()).thenReturn(member(9, "USER"));
        assertEquals(404, assertThrows(ApiException.class, () -> service.receive(submission("5"), "hidden")).status);
        when(postings.publicDetail(30)).thenReturn(posting(9));
        assertEquals(404, assertThrows(ApiException.class, () -> service.receive(submission("5"), "own")).status);
        when(postings.publicDetail(30)).thenReturn(posting(8));
        when(reports.pendingReport(9, 30)).thenReturn(60L);
        assertEquals("60", service.receive(submission("5"), "duplicate").reportId());
        verify(reports, never()).receive(anyLong(), anyLong(), anyLong(), anyString(), anyString(), anyString());
    }

    @Test
    void guideDecisionRecordsItsReasonAndDoesNotChangeTradeState() {
        when(access.requireAdmin(true)).thenReturn(member(11, "ADMIN"));
        when(reports.lock(60)).thenReturn(new ReportMapper.DecisionBasis(30, "RECEIVED", null));
        when(reports.resolve(60)).thenReturn(1);
        var decision = new ReportService.Decision(ReportService.Resolution.GUIDANCE, "  합성 검토 사유  ");

        assertEquals(ReportService.Status.RESOLVED, service.resolve(60, decision, "decision").status());
        var order = inOrder(access, reports);
        order.verify(access).requireAdmin(true);
        order.verify(reports).lock(60);
        order.verify(reports).resolve(60);
        order.verify(reports).recordGuidance(11, 60, 30, "RECEIVED", null, "합성 검토 사유");
        when(reports.lock(60)).thenReturn(new ReportMapper.DecisionBasis(30, "RESOLVED", "GUIDANCE"));
        assertEquals(409, assertThrows(ApiException.class, () -> service.resolve(60, decision, "repeat")).status);
        verify(reports, times(1)).recordGuidance(anyLong(), anyLong(), anyLong(), anyString(), isNull(), anyString());
        verifyNoInteractions(postings);
    }

    @Test
    void onlyAdminCanReadPagedReportDataIncludingStoredReason() {
        when(access.requireAdmin(false)).thenThrow(new ApiException(403, "ACTION_NOT_ALLOWED", "관리자 계정"));
        assertEquals(403, assertThrows(ApiException.class, () -> service.page(null, null, 1)).status);
        verifyNoInteractions(reports);

        doReturn(member(11, "ADMIN")).when(access).requireAdmin(false);
        when(reports.page("RESOLVED", 62L, 2)).thenReturn(List.of(resolved(61), resolved(60)));
        var page = service.page(ReportService.Status.RESOLVED, 62L, 1);
        assertEquals("61", page.nextCursor());
        assertEquals("합성 검토 사유", page.items().getFirst().resolutionReason());
        verifyNoInteractions(postings);
    }

    @Test
    void httpIntakeValidatesSupportedTargetsAndReturnsTheReceipt() throws Exception {
        when(access.lockUser()).thenReturn(member(9, "USER"));
        when(postings.publicDetail(30)).thenReturn(posting(8));
        when(reports.lastId()).thenReturn(60L);
        var http = MockMvcBuilders.standaloneSetup(new ReportController(service))
                .setControllerAdvice(new ApiExceptionHandler()).build();
        http.perform(post("/api/v1/reports").contentType(MediaType.APPLICATION_JSON).header("Idempotency-Key", "submit")
                .content("""
                        {"targetKind":"POSTING","targetId":"30","reasonCode":"SPAM","expectedPostingRevisionId":"5"}
                        """))
                .andExpect(status().isCreated()).andExpect(jsonPath("$.data.reportId").value("60"));
        http.perform(post("/api/v1/reports").contentType(MediaType.APPLICATION_JSON).header("Idempotency-Key", "invalid")
                .content("""
                        {"targetKind":"WORKSPACE","targetId":"30","reasonCode":"SPAM"}
                        """))
                .andExpect(status().isBadRequest());
        verify(reports, times(1)).receive(anyLong(), anyLong(), anyLong(), anyString(), anyString(), anyString());
    }

    private static ReportService.Submit submission(String revision) {
        return new ReportService.Submit("POSTING", "30", ReportService.Reason.SPAM, " 공고 제목 관련 신고 ", revision);
    }

    private static PostingMapper.Row posting(long owner) {
        return new PostingMapper.Row(30, owner, 5, 1, 1, "OPEN", "합성 의뢰인", "합성 공고", "WEB", "NEW",
                "NEGOTIABLE", null, "NEGOTIABLE", null, TIME, "hash", "{}");
    }

    private static ReportMapper.Row resolved(long id) {
        return new ReportMapper.Row(id, TIME, "POSTING", 30, "합성 공고", "5", "SPAM", "신고 내용",
                "RESOLVED", "GUIDANCE", "합성 검토 사유");
    }

    private static Member member(long id, String role) {
        return new Member(id, "synthetic", "합성 계정", null, role, "ACTIVE", 1);
    }
}
