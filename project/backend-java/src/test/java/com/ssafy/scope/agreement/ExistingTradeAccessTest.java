package com.ssafy.scope.agreement;

import com.ssafy.scope.auth.Member;
import com.ssafy.scope.auth.MemberMapper;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.review.ReviewAccess;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class ExistingTradeAccessTest {
    private final Member client = member(31, "RESTRICTED");
    private final ReviewAccess.Basis basis = new ReviewAccess.Basis(client, null, null, null,
            new ReviewAccess.Direct(15, 31, 32, 1, "hash", "{}", null));

    @Test
    void confirmedTradeKeepsParticipantChecksAndInitialTradeNeedsActiveAccount() {
        var rows = mock(ContractDraftMapper.class);
        var direct = mock(DirectInvitationAccess.class);
        var drafts = new ContractDraftService(rows, null, null, null, null, null, null, null, direct, null);
        var access = new DeliveryAccess(new ChangeAccess(drafts, null, null, null), null, null, null);
        var space = new ContractDraftMapper.Space(20, null, 15L, "REVIEWING", 3);
        when(rows.space(20)).thenReturn(space);
        when(rows.lockSpace(20)).thenReturn(space);
        when(rows.memberCount(20, 31)).thenReturn(1);
        when(direct.authorize(15, false, false)).thenReturn(basis);
        assertEquals(basis, access.lockExistingWork(20, "CLIENT").basis());
        assertEquals(403, assertThrows(ApiException.class, () -> access.lockExistingWork(20, "DEVELOPER")).status);

        when(rows.memberCount(20, 31)).thenReturn(0);
        assertEquals(404, assertThrows(ApiException.class, () -> access.lockExistingWork(20, "CLIENT")).status);

        when(rows.space(20)).thenReturn(new ContractDraftMapper.Space(20, null, 15L, "NEGOTIATING", 1));
        when(direct.authorize(15, false, true)).thenThrow(new ApiException(403, "NEW_TRADE_NOT_ALLOWED", "계정 제한"));
        assertEquals("NEW_TRADE_NOT_ALLOWED", assertThrows(ApiException.class, () -> drafts.lock(20, false, true)).code);
    }

    @Test
    void confirmedDeliveryAllowsRestrictedPartiesAndChecksRevisionAndMemberStatus() {
        var members = mock(MemberMapper.class);
        var agreements = mock(AgreementService.class);
        var access = new DeliveryAccess(null, agreements, members, null);
        var locked = new ContractDraftService.Locked(basis, new ContractDraftMapper.Space(20, null, 15L, "REVIEWING", 3));
        var confirmed = new AgreementDtos.Confirmed("20", "42", 1, "agreement", null, null, List.of());
        when(agreements.confirmed(locked)).thenReturn(confirmed);
        when(members.findPublic(31)).thenReturn(client);
        when(members.findPublic(32)).thenReturn(member(32, "RESTRICTED"));

        assertSame(confirmed, access.currentForExistingWork(locked, 42));
        assertEquals("STALE_REVISION", assertThrows(ApiException.class, () -> access.current(locked, 42)).code);
        assertEquals("STALE_REVISION", assertThrows(ApiException.class, () -> access.currentForExistingWork(locked, 41)).code);
        when(members.findPublic(32)).thenReturn(member(32, "LOCKED"));
        assertEquals("STALE_REVISION", assertThrows(ApiException.class, () -> access.currentForExistingWork(locked, 42)).code);
    }

    private static Member member(long id, String status) {
        return new Member(id, "synthetic", "합성 회원", null, "USER", status, 1);
    }
}
