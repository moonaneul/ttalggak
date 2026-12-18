package com.ssafy.scope.workspace;

import com.ssafy.scope.auth.AccessPolicy;
import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class WorkspaceHistoryServiceTest {
    @Test
    void onlyInspectionMilestonesLinkToTheirExactInspection() {
        var access = mock(AccessPolicy.class);
        var mapper = mock(WorkspaceHistoryMapper.class);
        var time = LocalDateTime.of(2026, 12, 17, 12, 0);
        when(mapper.find(12L, null, 0, 0L, 21)).thenReturn(List.of(
                new WorkspaceHistoryMapper.Row(time, 110, 9007199254740993L, "INSPECTION_ACCEPTED", 2, null),
                new WorkspaceHistoryMapper.Row(time, 80, 9007199254740993L, "INSPECTION_STARTED", 2, null),
                new WorkspaceHistoryMapper.Row(time, 110, 81L, "CORRECTION_REQUESTED", 1, null),
                new WorkspaceHistoryMapper.Row(time, 60, 81L, "DELIVERED", 1, null),
                new WorkspaceHistoryMapper.Row(time, 50, 81L, "CONTRACT_CONFIRMED", 1, null)));

        var items = new WorkspaceHistoryService(access, mapper).page(12L, null, 20).items();

        verify(access).requireWorkspace(12L, null);
        assertEquals("9007199254740993", items.get(0).inspectionId());
        assertEquals(items.get(0).inspectionId(), items.get(1).inspectionId());
        assertEquals("81", items.get(2).inspectionId());
        assertNull(items.get(3).inspectionId());
        assertNull(items.get(4).inspectionId());
    }

    @Test
    void progressNoteAndCursorUseTheSharedContractVersion() {
        var access = mock(AccessPolicy.class);
        var mapper = mock(WorkspaceHistoryMapper.class);
        var time = LocalDateTime.of(2026, 12, 18, 2, 0);
        var shared = new WorkspaceHistoryMapper.Row(time, 170, 17L, "PROGRESS_SHARED", 2, "진행 내용을 공유했습니다.");
        var earlier = new WorkspaceHistoryMapper.Row(time, 50, 16L, "CHANGE_CONFIRMED", 2, null);
        when(mapper.find(12L, null, 0, 0L, 2)).thenReturn(List.of(shared, earlier));
        when(mapper.find(12L, time, 170, 17L, 2)).thenReturn(List.of(earlier));

        var history = new WorkspaceHistoryService(access, mapper);
        var first = history.page(12L, null, 1);
        var event = first.items().getFirst();
        assertEquals("170-17", event.eventId());
        assertEquals("진행 내용을 공유했습니다.", event.note());
        assertEquals(2, event.sequenceNo());
        assertNull(event.inspectionId());

        var next = history.page(12L, first.nextCursor(), 1);
        assertEquals("50-16", next.items().getFirst().eventId());
        assertNull(next.items().getFirst().note());
        assertNull(next.nextCursor());
    }
}
