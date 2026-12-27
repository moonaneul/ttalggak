package com.ssafy.scope.workspace;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PendingReplyTest {
    @Test void openQuestionMovesTaskToApplicantUntilAnswered() {
        var pending = new DashboardMapper.ApplicationResponse(35, 25, "Project", 10, true);
        var dev = DashboardService.pendingApplication(pending, 20);
        assertEquals("ANSWER_CLARIFICATION", dev.myTasks().getFirst().code());
        assertEquals("35", dev.myTasks().getFirst().targetId());
        assertTrue(dev.myTasks().getFirst().canAct());
        assertTrue(dev.waitingForOther().isEmpty());
        var owner = DashboardService.pendingApplication(pending, 10);
        assertTrue(owner.myTasks().isEmpty());
        assertFalse(owner.waitingForOther().getFirst().canAct());
        var closed = new DashboardMapper.ApplicationResponse(35, 25, "Project", 10, false);
        assertEquals("REVIEW_APPLICATION", DashboardService.pendingApplication(closed, 10).myTasks().getFirst().code());
        assertTrue(DashboardService.pendingApplication(closed, 20).myTasks().isEmpty());
    }
}
