package com.ssafy.scope.workspace;

import java.time.OffsetDateTime;
import java.util.List;

public final class DashboardDtos {
    private DashboardDtos() {}
    public record Action(String code,String label,String responsibleSide,String targetType,String targetId,
                         String detailApi,boolean canAct,OffsetDateTime dueAt,boolean overdue,String blockedReason) {}
    public record Project(String workspaceId,String title,String entryRoute,String mySide,String phase,
                          long stateEpoch,boolean archived,String counterpartId,String counterpartNickname,
                          String currentRevisionId,Integer contractVersion,Long agreedAmountWon,Integer durationDays,
                          String currentDeliveryId,Action nextAction) {}
    public record ArchiveState(String workspaceId, boolean archived) {}
    public record Projects(List<Project> items,String nextCursor,OffsetDateTime evaluatedAt) {}
    public record TaskGroup(String scopeKind,String scopeId,String workspaceId,String title,String mySide,String phase,
                            List<Action> myTasks,List<Action> waitingForOther,List<String> notices) {}
    public record Tasks(List<TaskGroup> items,String nextCursor,int pageMyTaskCount,int pageWaitingCount,
                        OffsetDateTime evaluatedAt) {}
}
