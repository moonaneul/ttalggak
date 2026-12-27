package com.ssafy.scope.posting;

import java.time.LocalDateTime;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class PostingSummaryTest {
    private final PostingMapper mapper = mock(PostingMapper.class);
    private final PostingService service = new PostingService(null,null,null,mapper,null,null,null);

    private PostingMapper.Row row(long id) {
        return new PostingMapper.Row(id, 17, id+10, 1, 1, "OPEN", "테스트", "공고", "WEB", "NEW",
                "NEGOTIABLE", null, "NEGOTIABLE", null, LocalDateTime.of(2030,1,1,0,0), "hash", "{}");
    }

    @Test void totalsAreBatchedForVisiblePostingsOnly() {
        when(mapper.search(null,null,3,"OPEN","LATEST",null)).thenReturn(List.of(row(8),row(7),row(6)));
        when(mapper.applicantTotals(List.of(8L,7L))).thenReturn(List.of(new PostingMapper.ApplicantTotal(7,4)));
        var page = service.search(null,null,2,"OPEN","LATEST");
        assertEquals("7", page.nextCursor());
        assertEquals(List.of(0L,4L),page.items().stream().map(PostingDtos.Summary::applicantCount).toList());
        assertEquals("테스트",page.items().get(0).ownerNickname());
        assertNull(page.items().get(0).budgetAmountWon());
        verify(mapper).applicantTotals(List.of(8L,7L));
    }

    @Test void emptyPageSkipsAggregation() {
        assertTrue(service.search(null,null,2,"OPEN","LATEST").items().isEmpty());
        verify(mapper, never()).applicantTotals(anyList());
    }
}
