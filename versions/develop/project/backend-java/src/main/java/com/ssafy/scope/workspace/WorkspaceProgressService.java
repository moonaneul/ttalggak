package com.ssafy.scope.workspace;

import com.ssafy.scope.auth.AccessPolicy;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
@Profile("db")
public class WorkspaceProgressService {
    public record Share(
            @NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String expectedRevisionId,
            @NotBlank @Size(max=2000) String note) {}
    public record Shared(String eventId) {}

    private final AccessPolicy access;
    private final WorkspaceHistoryMapper rows;
    private final IdempotentCommands commands;

    public WorkspaceProgressService(AccessPolicy access, WorkspaceHistoryMapper rows, IdempotentCommands commands) {
        this.access = access;
        this.rows = rows;
        this.commands = commands;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public Shared share(long workspace, Share input, String key) {
        var actor = access.lockUser();
        var basis = rows.lockProgress(workspace, actor.id());
        if (basis == null) throw ApiException.hidden();
        if (!"DEVELOPER".equals(basis.side())) {
            throw new ApiException(403, "ACTION_NOT_ALLOWED", "개발자만 진행 상황을 공유할 수 있습니다.");
        }
        return commands.run(actor.id(), "WORKSPACE_PROGRESS_SHARE", key, List.of(workspace, input), Shared.class, () -> {
            if (basis.archived() || !"DEVELOPING".equals(basis.phase())) {
                throw new ApiException(409, "STATE_CONFLICT", "개발 진행 중인 프로젝트에서 진행 상황을 공유해 주세요.");
            }
            if (basis.revisionId() == null || !basis.revisionId().toString().equals(input.expectedRevisionId())) {
                throw new ApiException(409, "STALE_REVISION", "현재 확정 계약을 다시 확인해 주세요.");
            }
            rows.share(workspace, actor.id(), basis.revisionId(), input.note().strip(), UUID.randomUUID().toString());
            return new Shared("170-" + rows.lastId());
        });
    }
}
