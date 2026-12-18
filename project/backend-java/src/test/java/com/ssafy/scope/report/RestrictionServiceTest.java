package com.ssafy.scope.report;

import com.ssafy.scope.auth.AccessPolicy;
import com.ssafy.scope.auth.Member;
import com.ssafy.scope.auth.MemberMapper;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.ApiExceptionHandler;
import com.ssafy.scope.common.ConcurrentCommandRetry;
import com.ssafy.scope.common.IdempotentCommands;
import java.util.function.Supplier;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import tools.jackson.databind.json.JsonMapper;

import static com.ssafy.scope.report.RestrictionService.Kind.*;
import static com.ssafy.scope.report.RestrictionService.Status.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class RestrictionServiceTest {
    private final AccessPolicy access = mock(AccessPolicy.class);
    private final MemberMapper members = mock(MemberMapper.class);
    private final RestrictionMapper rows = mock(RestrictionMapper.class);
    private final ReportMapper reports = mock(ReportMapper.class);
    private final IdempotentCommands commands = mock(IdempotentCommands.class);
    private final JsonMapper json = JsonMapper.builder().build();
    private final RestrictionService service = new RestrictionService(access, members, rows, reports, commands, json);

    @BeforeEach
    void runCommandBodies() {
        when(commands.run(anyLong(), eq("TRADE_RESTRICTION"), anyString(), any(), eq(RestrictionService.Result.class), any()))
                .thenAnswer(call -> call.<Supplier<RestrictionService.Result>>getArgument(5).get());
        when(access.requireAdmin(true)).thenReturn(new Member(11, "admin", "합성 관리자", null, "ADMIN", "ACTIVE", 3));
    }

    @Test
    void memberRestrictionPausesRecruitmentAndReleaseDoesNotReopen() {
        when(members.lock(31)).thenReturn(member("ACTIVE"), member("RESTRICTED"));
        when(rows.updateMember(31, "ACTIVE", "RESTRICTED")).thenReturn(1);
        when(rows.updateMember(31, "RESTRICTED", "ACTIVE")).thenReturn(1);
        when(rows.pauseMemberRecruitment(31)).thenReturn(2);
        when(rows.expirePausedRecruitment(31)).thenReturn(1);

        var restricted = service.change(new RestrictionService.Change(MEMBER, "31", ACTIVE, RESTRICTED, "  제한 사유  ", null), "restrict");
        assertEquals(RESTRICTED, restricted.target().status());
        assertEquals(2, restricted.pausedOrExpiredPostingCount());
        var released = service.change(new RestrictionService.Change(MEMBER, "31", RESTRICTED, ACTIVE, "해제 사유", null), "release");
        assertEquals(ACTIVE, released.target().status());
        assertEquals(1, released.pausedOrExpiredPostingCount());

        var order = inOrder(access, rows);
        var after = ArgumentCaptor.forClass(String.class);
        order.verify(access).requireAdmin(true);
        order.verify(rows).updateMember(31, "ACTIVE", "RESTRICTED");
        order.verify(rows).pauseMemberRecruitment(31);
        order.verify(rows).audit(eq(11L), isNull(), eq("MEMBER"), eq(31L), eq("TRADE_RESTRICTED"), eq("제한 사유"),
                eq("{\"restrictionStatus\":\"ACTIVE\"}"), after.capture());
        assertEquals(2, json.readTree(after.getValue()).path("pausedOrExpiredPostingCount").asInt());
        order.verify(access).requireAdmin(true);
        order.verify(rows).updateMember(31, "RESTRICTED", "ACTIVE");
        order.verify(rows).expirePausedRecruitment(31);
        order.verify(rows).audit(eq(11L), isNull(), eq("MEMBER"), eq(31L), eq("TRADE_RESTRICTION_RELEASED"),
                eq("해제 사유"), anyString(), anyString());
        verifyNoMoreInteractions(rows);
    }

    @Test
    void postingRestrictionsPreserveMatchingAndReleaseHonorsTheDeadline() {
        when(rows.lockPosting(30)).thenReturn(posting("OPEN", false, false), posting("PAUSED", true, true));
        when(rows.lockPosting(32)).thenReturn(new RestrictionMapper.Posting(32, "합성 공고", "MATCHED", false, true));
        when(rows.updatePosting(30, true, "PAUSED")).thenReturn(1);
        when(rows.updatePosting(30, false, "EXPIRED")).thenReturn(1);
        when(rows.updatePosting(32, true, "MATCHED")).thenReturn(1);

        assertEquals("PAUSED", service.change(postChange(ACTIVE, RESTRICTED), "restrict").target().postingStatus());
        assertEquals("EXPIRED", service.change(postChange(RESTRICTED, ACTIVE), "release").target().postingStatus());
        assertEquals("MATCHED", service.change(
                new RestrictionService.Change(POSTING, "32", ACTIVE, RESTRICTED, "합성 검토", null), "matched").target().postingStatus());
        verifyNoInteractions(members);
    }

    @Test
    void staleTargetAndDeniedAdministratorDoNotRecordAnAction() {
        when(rows.lockPosting(30)).thenReturn(posting("PAUSED", true, false));
        assertEquals(409, assertThrows(ApiException.class,
                () -> service.change(postChange(ACTIVE, RESTRICTED), "stale")).status);
        var denied = new ApiException(403, "ACTION_NOT_ALLOWED", "운영 권한 필요");
        doThrow(denied).when(access).requireAdmin(true);
        doThrow(denied).when(access).requireAdmin(false);
        assertEquals(403, assertThrows(ApiException.class, () -> service.lookup(POSTING, "30")).status);
        assertEquals(403, assertThrows(ApiException.class,
                () -> service.change(postChange(RESTRICTED, ACTIVE), "denied")).status);
        verify(rows).lockPosting(30);
        verifyNoMoreInteractions(rows);
        verifyNoInteractions(members);
    }

    @Test
    void httpExposesMinimalTargetAndRequiresAnActionReason() throws Exception {
        when(members.findPublic(31)).thenReturn(member("ACTIVE"));
        var http = MockMvcBuilders.standaloneSetup(new RestrictionController(service, new ConcurrentCommandRetry()))
                .setControllerAdvice(new ApiExceptionHandler()).build();
        http.perform(get("/api/v1/admin/restrictions").param("targetKind", "MEMBER").param("targetId", "31"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.label").value("합성 회원"))
                .andExpect(jsonPath("$.data.loginId").doesNotExist()).andExpect(jsonPath("$.data.passwordHash").doesNotExist());
        http.perform(get("/api/v1/admin/restrictions").param("targetKind", "MEMBER"))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.error.code").value("VALIDATION_FAILED"));
        http.perform(post("/api/v1/admin/restrictions").contentType(MediaType.APPLICATION_JSON)
                        .header("Idempotency-Key", "blank")
                        .content("""
                                {"targetKind":"MEMBER","targetId":"31","expectedStatus":"ACTIVE","newStatus":"RESTRICTED","reason":" "}
                                """))
                .andExpect(status().isBadRequest());
        verifyNoInteractions(rows, commands);
        verify(access, times(2)).requireAdmin(false);
        verify(access, never()).requireAdmin(true);
    }

    @Test
    void restrictionLinksAndResolvesOnlyTheMatchingReport() {
        when(reports.lock(60)).thenReturn(new ReportMapper.DecisionBasis("REVIEW",100,"31","RECEIVED",null));
        when(members.lock(31)).thenReturn(member("ACTIVE"));
        when(rows.updateMember(31,"ACTIVE","RESTRICTED")).thenReturn(1);
        when(reports.resolve(60,"RESTRICTION")).thenReturn(1);
        assertEquals(400,assertThrows(ApiException.class,()->service.change(
                new RestrictionService.Change(MEMBER,"32",ACTIVE,RESTRICTED,"다른 대상","60"),"bad")).status);
        assertEquals(RESTRICTED,service.change(
                new RestrictionService.Change(MEMBER,"31",ACTIVE,RESTRICTED,"신고 조치","60"),"good").target().status());
        verify(rows).audit(eq(11L),eq(60L),eq("MEMBER"),eq(31L),eq("TRADE_RESTRICTED"),eq("신고 조치"),anyString(),anyString());
        verify(reports).resolve(60,"RESTRICTION");
    }

    private static RestrictionService.Change postChange(RestrictionService.Status previous, RestrictionService.Status next) {
        return new RestrictionService.Change(POSTING, "30", previous, next, "합성 검토", null);
    }

    private static RestrictionMapper.Posting posting(String status, boolean restricted, boolean expired) {
        return new RestrictionMapper.Posting(30, "합성 공고", status, restricted, expired);
    }

    private static Member member(String status) {
        return new Member(31, "synthetic", "합성 회원", null, "USER", status, 7);
    }
}
