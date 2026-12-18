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
                new WorkspaceHistoryMapper.Row(time, 110, 9007199254740993L, "INSPECTION_ACCEPTED", 2),
                new WorkspaceHistoryMapper.Row(time, 80, 9007199254740993L, "INSPECTION_STARTED", 2),
                new WorkspaceHistoryMapper.Row(time, 110, 81L, "CORRECTION_REQUESTED", 1),
                new WorkspaceHistoryMapper.Row(time, 60, 81L, "DELIVERED", 1),
                new WorkspaceHistoryMapper.Row(time, 50, 81L, "CONTRACT_CONFIRMED", 1)));

        var items = new WorkspaceHistoryService(access, mapper).page(12L, null, 20).items();

        verify(access).requireWorkspace(12L, null);
        assertEquals("9007199254740993", items.get(0).inspectionId());
        assertEquals(items.get(0).inspectionId(), items.get(1).inspectionId());
        assertEquals("81", items.get(2).inspectionId());
        assertNull(items.get(3).inspectionId());
        assertNull(items.get(4).inspectionId());
    }
}
