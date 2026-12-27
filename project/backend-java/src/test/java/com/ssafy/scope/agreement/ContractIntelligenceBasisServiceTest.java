package com.ssafy.scope.agreement;

import com.ssafy.scope.auth.Member;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.draft.DraftHash;
import com.ssafy.scope.posting.PostingMapper;
import com.ssafy.scope.review.ReviewAccess;
import java.time.LocalDateTime;
import java.util.List;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

/** Synthetic mapper fixtures; does not start the server or access any DB. */
class ContractIntelligenceBasisServiceTest {
    private final JsonMapper json = JsonMapper.builder().build();
    private final ContractDraftService drafts = mock(ContractDraftService.class);
    private final ContractDraftMapper rows = mock(ContractDraftMapper.class);
    private final AgreementMapper agreementRows = mock(AgreementMapper.class);
    private final AgreementService agreements = mock(AgreementService.class);
    private final PostingMapper postings = mock(PostingMapper.class);
    private final DraftHash hashes = new DraftHash(json);
    private final ContractIntelligenceBasisService service = new ContractIntelligenceBasisService(drafts, rows, agreementRows, agreements, hashes, json, postings, mock(com.ssafy.scope.review.ReviewMapper.class));

    @Test void authorizationFailureStopsBeforeRowsRead() {
        when(drafts.lock(1L, false, false)).thenThrow(ApiException.hidden());
        assertEquals("RESOURCE_NOT_FOUND", assertThrows(ApiException.class,
                () -> service.capture(1L, 2L, 7, 9, "a".repeat(64))).code);
        verifyNoInteractions(rows, agreementRows, agreements);
    }

    private String stubDirect(long actorId) {
        var actor = new Member(actorId, "synthetic", "synthetic", "not-used", "USER", "ACTIVE", 0);
        var direct = new ReviewAccess.Direct(31, 11, 12, 3, "d".repeat(64), """
                {"draftId":"10","title":"합성 요청","brief":"합성","items":[{"itemId":"opaque-draft-item","itemKey":"F1",
                "kind":"FEATURE","audience":"COMMON","title":"합성 원래 기능","text":"합성 원래 의뢰","state":"UNDECIDED"}],
                "budgetMode":"NEGOTIABLE","budgetAmountWon":null,"deadlineMode":"NEGOTIABLE","desiredCompletionDate":null,
                "rowVersion":3,"scopeHash":"synthetic","archived":false,"editable":false,"consultationAnswers":[]}
                """, LocalDateTime.of(2026,12,21,0,0));
        var basis = new ReviewAccess.Basis(actor, null, null, null, direct);
        var locked = new ContractDraftService.Locked(basis, new ContractDraftMapper.Space(1,null,31L,"NEGOTIATING",9));
        var terms = json.readTree("""
                {"basisFormat":"direct-invitation-contract-v1","invitationId":"31",
                "invitationSnapshotHash":"dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
                "baseAmountWon":1000000,"baseDurationDays":10}
                """);
        var item = new ContractDraftMapper.ItemRow(9007199254740993L,null,"합성 기능","합성 요구사항","FUNCTION","DEFERRED",
                "{\"draftItemId\":\"opaque-draft-item\"}",null,null,"합성 요구사항");
        var hash = hashes.canonical(java.util.Map.of("terms",terms,"items",List.of(item)));
        var row = new ContractDraftMapper.Revision(2,1,1,"DRAFT",1_000_000L,10,terms.toString(),hash,7);
        var view = new ContractDraftDtos.Draft("1","2","DRAFT",7,9,null,null,0,true,1_000_000,1_000_000,10,10,hash,terms,List.of());
        when(drafts.lock(1L,false,false)).thenReturn(locked);
        when(rows.latest(1L)).thenReturn(row);
        when(drafts.view(locked,row)).thenReturn(view);
        when(rows.items(1L,2L)).thenReturn(List.of(item));
        when(drafts.snapshot(terms,List.of(item))).thenReturn(hash);
        when(agreementRows.criteria(2L)).thenReturn(List.of());
        when(agreementRows.payments(2L)).thenReturn(List.of());
        return hash;
    }

    @Test void directDraftKeepsOpaqueIdAndDoesNotInventDefaults() {
        var hash = stubDirect(12);
        var value = service.capture(1,2,7,9,hash);
        assertEquals("DEVELOPER",value.actorRole());
        assertEquals("9007199254740993",value.items().getFirst().requirementId());
        assertEquals("opaque-draft-item",value.items().getFirst().origin().draftItemId());
        assertEquals("합성 원래 의뢰",value.items().getFirst().origin().sourceItem().text());
        assertEquals("DEFERRED",value.items().getFirst().scopeType());
        assertEquals("DRAFT_TERMS_INCOMPLETE",value.agreementState());
        assertNull(value.schedule());
        assertTrue(value.savedTerms().isEmpty());
        assertTrue(value.criteria().isEmpty());
        assertTrue(value.payments().isEmpty());
        verifyNoInteractions(agreements);
    }

    @Test void staleVersionOrHashNeverProducesBasis() {
        var hash = stubDirect(11);
        assertEquals("STALE_REVISION",assertThrows(ApiException.class,()->service.capture(1,2,8,9,hash)).code);
        assertEquals("STALE_REVISION",assertThrows(ApiException.class,()->service.capture(1,2,7,9,"e".repeat(64))).code);
        verifyNoInteractions(agreementRows, agreements);
    }
}
