package com.ssafy.scope.workspace;

import com.ssafy.scope.auth.AccessPolicy;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

@RestController
@Profile("db")
public class WorkspaceController {
    public record View(String workspaceId, String phase, String mySide, String currentRevisionId,
                       String currentDeliveryId, long stateEpoch) {}
    public record ArchiveRequest(JsonNode archived) {}

    private final AccessPolicy access;
    private final DashboardService dashboard;
    private final WorkspaceHistoryService history;
    private final WorkspaceProgressService progress;

    public WorkspaceController(AccessPolicy access, DashboardService dashboard, WorkspaceHistoryService history, WorkspaceProgressService progress) {
        this.history = history;
        this.progress = progress;
        this.access = access;
        this.dashboard = dashboard;
    }

    @GetMapping("/api/v1/workspaces/{workspaceId}")
    public ApiResponse<View> get(@PathVariable String workspaceId, HttpServletRequest request) {
        var x = access.requireWorkspace(id(workspaceId), null);
        return ApiResponse.of(new View(Long.toString(x.id()), x.phase(), x.side(),
                x.currentRevisionId() == null ? null : x.currentRevisionId().toString(),
                x.currentDeliveryId() == null ? null : x.currentDeliveryId().toString(), x.stateEpoch()), request);
    }

    @GetMapping("/api/v1/workspaces/{workspaceId}/history")
    public ApiResponse<WorkspaceHistoryService.Page> history(@PathVariable String workspaceId,
            @RequestParam(required = false) String cursor, @RequestParam(defaultValue = "20") int limit,
            HttpServletRequest request) {
        return ApiResponse.of(history.page(id(workspaceId), cursor, limit), request);
    }

    @PostMapping("/api/v1/workspaces/{workspaceId}/progress")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<WorkspaceProgressService.Shared> shareProgress(@PathVariable String workspaceId,
            @Valid @RequestBody WorkspaceProgressService.Share input,
            @RequestHeader(value = "Idempotency-Key", required = false) String key, HttpServletRequest request) {
        return ApiResponse.of(progress.share(id(workspaceId), input, key), request);
    }

    @PutMapping("/api/v1/workspaces/{workspaceId}/my-archive")
    public ApiResponse<DashboardDtos.ArchiveState> archive(@PathVariable String workspaceId,
            @RequestBody ArchiveRequest input, HttpServletRequest request) {
        if (input.archived() == null || !input.archived().isBoolean()) {
            throw new ApiException(400, "VALIDATION_FAILED", "보관 여부를 true 또는 false로 보내 주세요.");
        }
        return ApiResponse.of(dashboard.setArchive(id(workspaceId), input.archived().asBoolean()), request);
    }

    private static long id(String raw) {
        try {
            long id = Long.parseLong(raw);
            if (id > 0) return id;
        } catch (NumberFormatException ignored) {
            // Invalid and unknown workspace identifiers share the same response.
        }
        throw ApiException.hidden();
    }
}
