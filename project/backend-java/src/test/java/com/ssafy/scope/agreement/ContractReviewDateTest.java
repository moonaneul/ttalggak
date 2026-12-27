package com.ssafy.scope.agreement;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import org.junit.jupiter.api.Test;

import static com.ssafy.scope.agreement.ContractIntelligencePreviewService.legalDate;
import static org.junit.jupiter.api.Assertions.*;

class ContractReviewDateTest {
    private static final LocalDate DAY = LocalDate.of(2026, 12, 24);

    @Test void defaultTracksActualDay() {
        assertEquals("2026-12-24", legalDate("", "", DAY));
        assertEquals("2026-12-25", legalDate("", "127.0.0.1", DAY.plusDays(1)));
    }

    @Test void onlyLocalDemoCanRequestEarlierLaw() {
        assertEquals("2026-12-22", legalDate("2026-12-22", "127.0.0.1", DAY));
        for (String address : new String[]{"", "0.0.0.0", "192.168.0.5"}) {
            assertThrows(IllegalArgumentException.class, () -> legalDate("2026-12-22", address, DAY));
        }
    }

    @Test void rejectsFutureAndUnparseableDates() {
        for (String date : new String[]{"2026-12-25", "today", "20261222"}) {
            assertThrows(IllegalArgumentException.class, () -> legalDate(date, "127.0.0.1", DAY));
        }
        assertThrows(DateTimeParseException.class, () -> legalDate("2026-02-30", "127.0.0.1", DAY));
    }
}
