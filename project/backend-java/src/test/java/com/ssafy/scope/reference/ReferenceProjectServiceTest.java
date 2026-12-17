package com.ssafy.scope.reference;

import com.ssafy.scope.common.ApiException;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class ReferenceProjectServiceTest {
    private final ReferenceProjectMapper mapper = mock(ReferenceProjectMapper.class);
    private final ReferenceProjectService service = new ReferenceProjectService(mapper);

    @Test
    void skipsInvalidSourceRowsWhilePreservingTheNextVisibleResult() {
        String pattern = "%100!%!_!!%";
        var first = row(3, "https://example.invalid/notices/3");
        var second = row(2, "https://example.invalid/notices/2");
        when(mapper.search(pattern, null, 2)).thenReturn(List.of(row(5, "https://bad_host/5"), first));
        when(mapper.search(pattern, 3L, 2)).thenReturn(List.of(second));

        var result = service.search(" 100%_! ", null, 1);
        assertEquals("REF:3", result.items().getFirst().referenceProjectId());
        assertEquals("9007199254740993", result.items().getFirst().budgetAmountWon());
        assertEquals("3", result.nextCursor());

        var next = service.search("100%_!", 3L, 1);
        assertEquals("REF:2", next.items().getFirst().referenceProjectId());
        assertNull(next.nextCursor());
    }

    @Test
    void detailRetainsConfirmedTermsAndRejectsInvalidSources() {
        when(mapper.find(2L)).thenReturn(row(2L, "https://example.invalid/notices/2"));
        when(mapper.find(3L)).thenReturn(row(3L, "https://user@example.invalid/notices/3"));
        var result = service.get("REF:2");

        assertEquals("HISTORICAL_REFERENCE", result.recordKind());
        assertEquals("EXCLUDED", result.taxTreatment());
        assertEquals(90, result.periodDays());
        assertEquals("CONTRACT_DATE", result.periodStartBasis());
        assertEquals("2쪽 사업 조건", result.locator());
        assertNull(result.actualEndDate());
        assertThrows(ApiException.class, () -> service.get("REF:3"));
    }

    @Test
    void validatesLookupAndPagingBeforeQuerying() {
        assertThrows(ApiException.class, () -> service.get("2"));
        assertThrows(ApiException.class, () -> service.get("REF:9999999999999999999"));
        assertThrows(ApiException.class, () -> service.search("", null, 51));
        assertThrows(ApiException.class, () -> service.search("", 0L, 12));
        assertThrows(ApiException.class, () -> service.search("가".repeat(101), null, 12));
        verifyNoInteractions(mapper);
    }

    private static ReferenceProjectMapper.Row row(long id, String url) {
        return new ReferenceProjectMapper.Row(id, "합성 공개 사례", "시험 출처", url, "2쪽 사업 조건",
                null, null, 9007199254740993L, "EXCLUDED", 90, "CONTRACT_DATE", null, null);
    }
}
