package com.ssafy.scope.agreement;

import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.VersionGuard;
import com.ssafy.scope.common.IdempotentCommands;
import java.util.List;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.*;

@Service
@Profile("db")
public class NegotiationService {
    private final ContractDraftService drafts;
    private final AgreementMapper agreements;
    private final NegotiationMapper rows;
    private final IdempotentCommands commands;

    public NegotiationService(ContractDraftService drafts, AgreementMapper agreements,
                              NegotiationMapper rows, IdempotentCommands commands) {
        this.drafts = drafts;
        this.agreements = agreements;
        this.rows = rows;
        this.commands = commands;
    }

    public record Command(String reason, Long expectedEpoch) {}
    public record Result(String workspaceId, String phase, long stateEpoch, String postingStatus) {}

    @Transactional(isolation=Isolation.READ_COMMITTED)
    public Result close(long workspace, Command input, String key, String requestId) {
        // Use the same participant and source locks as initial contract approval.
        var locked = drafts.lock(workspace, false, false);
        var basis = locked.basis();
        var space = locked.space();
        long actor = basis.actor().id();
        return commands.run(actor, "NEGOTIATION_CLOSE", key, List.of(workspace, input), Result.class, () -> {
            if (input.expectedEpoch() != null) VersionGuard.matches(space.stateEpoch(), input.expectedEpoch());
            if (!"NEGOTIATING".equals(space.phase()) || rows.close(workspace, space.stateEpoch()) != 1)
                throw new ApiException(409, "STATE_CONFLICT", "계약 확정 전 협의 중에만 종료할 수 있습니다.");

            agreements.stalePending(workspace);
            String status = null;
            if (basis.direct() == null) {
                long posting = basis.posting().id();
                long app = basis.head().id();
                if (rows.release(space.sourceOfferId(), posting, app) != 1 ||
                    rows.closeApplication(app) != 1 || rows.restore(posting) != 1)
                    throw new ApiException(409, "STATE_CONFLICT", "공고 또는 선정 상태를 다시 확인해 주세요.");
                status = rows.postingStatus(posting);
            }
            rows.audit(actor, workspace, input.reason().strip(), requestId);
            rows.notifyOther(actor == basis.clientId() ? basis.developerId() : basis.clientId(), workspace);
            return new Result(Long.toString(workspace), "NEGOTIATION_CLOSED", space.stateEpoch()+1, status);
        });
    }
}
