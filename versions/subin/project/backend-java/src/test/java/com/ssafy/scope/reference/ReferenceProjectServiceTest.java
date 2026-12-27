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
        assertNull(result.items().getFirst().contractTotalWon());
        assertEquals("3", result.nextCursor());

        var next = service.search("100%_!", 3L, 1);
        assertEquals("REF:2", next.items().getFirst().referenceProjectId());
        assertNull(next.nextCursor());
    }

    @Test
    void contractAmountsRemainIndependentDecimalStringsOnBothRoutes() {
        for (String amount : List.of("0", "9007199254740995", "9223372036854775807")) {
            var evidence = row(2, "https://example.invalid/notices/2", amount);
            when(mapper.find(2L)).thenReturn(evidence);
            when(mapper.search(null, null, 2)).thenReturn(List.of(evidence));
            var detail = service.get("REF:2");
            assertEquals(amount, detail.contractTotalWon());
            assertEquals("9007199254740993", detail.budgetAmountWon());
            assertEquals(detail, service.search("", null, 1).items().getFirst());
        }
    }

    @Test
    void malformedOrOutOfRangeTotalsNeverReplaceTheBudget() {
        for (String amount : List.of("", "01", "+1", "-1", " 1", "1.5", "1e3", "1,000", "1원", "12\n",
                "9223372036854775808", "10000000000000000000")) {
            when(mapper.find(2L)).thenReturn(row(2, "https://example.invalid/notices/2", amount));
            var detail = service.get("REF:2");
            assertNull(detail.contractTotalWon());
            assertEquals("9007199254740993", detail.budgetAmountWon());
        }
    }

    @Test
    void startDateRequiresApprovedDurationAndMatchingSourceWithoutChangingTheBasis() {
        String locator = "합성 자료 2쪽 · 착수일부터 30일";
        var evidence = duration(30, "UNKNOWN", "START_DATE", locator);
        when(mapper.find(2L)).thenReturn(evidence);
        when(mapper.search(null, null, 2)).thenReturn(List.of(evidence));
        var item = service.get("REF:2");
        assertEquals("UNKNOWN", item.periodStartBasis());
        assertEquals("START_DATE", item.periodStartDetail());
        assertEquals(30, item.periodDays());
        assertEquals(item, service.search("", null, 1).items().getFirst());
        assertNull(item.actualStartDate());
        assertNull(item.contractTotalWon());

        for (var invalid : List.of(
                duration(30, "START_NOTICE", "START_DATE", locator),
                duration(30, null, "START_DATE", locator),
                duration(30, "UNKNOWN", null, locator),
                duration(30, "UNKNOWN", "start_date", locator),
                duration(null, "UNKNOWN", "START_DATE", locator),
                duration(31, "UNKNOWN", "START_DATE", locator),
                duration(30, "UNKNOWN", "START_DATE", "착수일부터 300일"),
                duration(30, "UNKNOWN", "START_DATE", "착수 통보일부터 30일"),
                duration(30, "UNKNOWN", "START_DATE", "착수일부터 30일이 아닌 계약일부터 30일"),
                duration(30, "UNKNOWN", "START_DATE", "착수일부터 30일 · 착수일부터 45일"))) {
            when(mapper.find(2L)).thenReturn(invalid);
            var result = service.get("REF:2");
            assertNull(result.periodStartDetail());
            assertEquals(invalid.periodStartBasis(), result.periodStartBasis());
        }
    }

    private static ReferenceProjectMapper.Row duration(Integer days, String basis, String detail, String locator) {
        return new ReferenceProjectMapper.Row(2, "합성 사례", "합성 원문", "https://example.invalid/2", locator,
                null, null, null, null, null, days, basis, detail, null, null);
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
        assertNull(result.periodStartDetail());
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
        return row(id, url, null);
    }

    private static ReferenceProjectMapper.Row row(long id, String url, String contractTotalWon) {
        return new ReferenceProjectMapper.Row(id, "합성 공개 사례", "시험 출처", url, "2쪽 사업 조건",
                null, null, 9007199254740993L, contractTotalWon, "EXCLUDED", 90, "CONTRACT_DATE", null, null, null);
    }
}
