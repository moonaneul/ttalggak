package com.ssafy.scope.agreement;

import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.common.VersionGuard;
import com.ssafy.scope.draft.DraftHash;
import com.ssafy.scope.matching.MatchingAccess;
import com.ssafy.scope.notification.NotificationService;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Set;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

@Service
@Profile("db")
@Transactional(isolation = Isolation.READ_COMMITTED)
public class EarlyClosureService {
    private static final Set<String> OPEN_PHASES = Set.of("DEVELOPING", "REVIEWING", "REVIEW_ACCEPTED");

    enum Decision { ACCEPT, REJECT, WITHDRAW }
    record Propose(@NotNull @Min(0) Long expectedEpoch,
                   @NotBlank @Pattern(regexp = "[a-f0-9]{64}") String expectedBasisHash,
                   @NotBlank @Size(max = 2000) String reason, @Size(max = 2000) String remainingIssues,
                   @Size(max = 2000) String issueAgreement,
                   @NotBlank @Size(max = 2000) String paymentAgreement, @NotNull @AssertTrue Boolean confirm) {}
    record Respond(@NotNull Decision decision,
                   @NotBlank @Pattern(regexp = "[a-f0-9]{64}") String snapshotHash,
                   @NotNull @AssertTrue Boolean confirm) {}
    record OutstandingRequest(String requestId, long version, String status, String description) {}
    record Payment(String paymentId, long amountWon, String status, long version) {}
    record Basis(String revisionId, int version, String agreementHash, long epoch, String phase,
                 String deliveryId, Long deliveryEvidenceEpoch, String inspectionId, Long inspectionVersion,
                 Long settlementVersion, long agreedWon, long receivedWon, long remainingWon,
                 List<Payment> payments, List<OutstandingRequest> outstandingRequests) {}
    record Snapshot(Basis basis, String reason, String remainingIssues, String issueAgreement, String paymentAgreement) {}
    record Offer(String id, String status, String snapshotHash, Snapshot snapshot, boolean mine, boolean basisCurrent,
                 List<AgreementDtos.Receipt> decisions) {}
    record State(String phase, Basis basis, String basisHash, Offer proposal) {}

    private final DeliveryAccess access;
    private final AgreementMapper agreements;
    private final DeliveryMapper deliveries;
    private final SettlementMapper settlement;
    private final EarlyClosureMapper rows;
    private final IdempotentCommands commands;
    private final NotificationService notifications;
    private final DraftHash hashes;
    private final JsonMapper json;

    EarlyClosureService(DeliveryAccess access, AgreementMapper agreements, DeliveryMapper deliveries,
                        SettlementMapper settlement, EarlyClosureMapper rows, IdempotentCommands commands,
                        NotificationService notifications, DraftHash hashes, JsonMapper json) {
        this.access = access;
        this.agreements = agreements;
        this.deliveries = deliveries;
        this.settlement = settlement;
        this.rows = rows;
        this.commands = commands;
        this.notifications = notifications;
        this.hashes = hashes;
        this.json = json;
    }

    public State state(long workspace, Long proposalId) {
        var locked = access.lockExistingWork(workspace, null);
        var basis = OPEN_PHASES.contains(locked.space().phase()) ? basis(locked) : null;
        var proposal = proposalId == null ? rows.latest(workspace) : required(workspace, proposalId);
        return new State(locked.space().phase(), basis, basis == null ? null : hashes.canonical(basis),
                proposal == null ? null : view(locked, proposal, basis));
    }

    public Offer propose(long workspace, Propose input, String key) {
        var locked = access.lockExistingWork(workspace, null);
        long actor = locked.basis().actor().id();
        return commands.run(actor, "EARLY_CLOSURE_SUBMIT", key, List.of(workspace, input), Offer.class, () -> {
            var basis = basis(locked);
            VersionGuard.matches(basis.epoch(), input.expectedEpoch());
            if (!hashes.canonical(basis).equals(input.expectedBasisHash())) throw stale();
            String issues = input.remainingIssues() == null ? "" : input.remainingIssues().strip();
            String handling = input.issueAgreement() == null ? "" : input.issueAgreement().strip();
            if ((!basis.outstandingRequests().isEmpty() || !issues.isEmpty()) && handling.isEmpty())
                throw MatchingAccess.invalid("남은 업무 요청과 쟁점의 처리 합의를 적어 주세요.");
            var previous = rows.latest(workspace);
            if (previous != null && "PENDING".equals(previous.status())) {
                if (current(previous, basis)) throw conflict("응답을 기다리는 중도 종료안이 있어요.");
                if (agreements.terminal(previous.id(), "STALE") != 1) throw stale();
            }
            var snapshot = new Snapshot(basis, input.reason().strip(), issues, handling, input.paymentAgreement().strip());
            String encoded = json.writeValueAsString(snapshot);
            if (encoded.getBytes(StandardCharsets.UTF_8).length > 2 * 1024 * 1024)
                throw new ApiException(413, "SUMMARY_TOO_LARGE", "중도 종료안에 담을 업무 기록이 너무 많아요.");
            String hash = hashes.canonical(snapshot);
            long other = actor == locked.basis().clientId() ? locked.basis().developerId() : locked.basis().clientId();
            rows.submit(workspace, actor, other, MatchingAccess.id(basis.revisionId()),
                    basis.deliveryId() == null ? null : MatchingAccess.id(basis.deliveryId()), basis.epoch(),
                    encoded, hash);
            long id = rows.lastId();
            agreements.decide(workspace, id, actor, "SUBMIT", hash);
            notifications.earlyClosure(other, workspace, id, "PROPOSED");
            return view(locked, required(workspace, id), basis);
        });
    }

    public Offer respond(long workspace, long proposalId, Respond input, String key) {
        var locked = access.lockExistingWork(workspace, null);
        long actor = locked.basis().actor().id();
        return commands.run(actor, "EARLY_CLOSURE_RESPOND", key, List.of(workspace, proposalId, input), Offer.class, () -> {
            var proposal = required(workspace, proposalId);
            long responder = input.decision() == Decision.WITHDRAW ? proposal.proposerId() : proposal.responderId();
            if (actor != responder) throw new ApiException(403, "ACTION_NOT_ALLOWED", "이 종료안에 응답할 수 있는 당사자가 필요합니다.");
            if (!"PENDING".equals(proposal.status())) throw conflict("이미 처리된 중도 종료안이에요.");
            var snapshot = verified(proposal);
            if (!proposal.snapshotHash().equals(input.snapshotHash())) throw stale();
            var proof = agreements.decisions(proposalId);
            if (proof.size() != 1 || proof.getFirst().actorId() != proposal.proposerId()
                    || !"SUBMIT".equals(proof.getFirst().action()) || !proposal.snapshotHash().equals(proof.getFirst().snapshotHash()))
                throw stale();
            var basis = basis(locked);
            if (input.decision() == Decision.ACCEPT && !snapshot.basis().equals(basis)) throw stale();
            String status = switch (input.decision()) {
                case ACCEPT -> "APPROVED";
                case REJECT -> "REJECTED";
                case WITHDRAW -> "WITHDRAWN";
            };
            if (agreements.terminal(proposalId, status) != 1) throw stale();
            agreements.decide(workspace, proposalId, actor, input.decision().name(), proposal.snapshotHash());
            if (input.decision() == Decision.ACCEPT && rows.close(workspace, MatchingAccess.id(basis.revisionId()),
                    proposalId, basis.epoch()) != 1) throw stale();
            long other = actor == proposal.proposerId() ? proposal.responderId() : proposal.proposerId();
            notifications.earlyClosure(other, workspace, proposalId, status);
            return view(locked, required(workspace, proposalId), basis);
        });
    }

    private Basis basis(ContractDraftService.Locked locked) {
        var space = locked.space();
        if (!OPEN_PHASES.contains(space.phase())) throw conflict("진행 중인 확정 계약에서 중도 종료를 협의할 수 있어요.");
        Long revision = agreements.confirmedRevision(space.id());
        if (revision == null) throw stale();
        var agreement = access.currentForExistingWork(locked, revision);
        Long deliveryId = deliveries.current(space.id());
        var delivery = deliveryId == null ? null : deliveries.find(deliveryId);
        var inspection = deliveryId == null ? null : deliveries.forDelivery(deliveryId);
        var row = settlement.forSpace(space.id());
        var payments = row == null ? List.<Payment>of() : settlement.payments(row.id()).stream()
                .map(p -> new Payment(Long.toString(p.id()), p.amount(), p.status(), p.rowVersion())).toList();
        var requests = rows.outstanding(space.id()).stream()
                .map(r -> new OutstandingRequest(Long.toString(r.id()), r.rowVersion(), r.status(), r.description())).toList();
        long total = agreement.contract().path("amountWon").longValue();
        long received = payments.stream().filter(p -> "CONFIRMED".equals(p.status())).mapToLong(Payment::amountWon).sum();
        if (received > total) throw stale();
        return new Basis(agreement.revisionId(), agreement.versionNo(), agreement.snapshotHash(), space.stateEpoch(), space.phase(),
                deliveryId == null ? null : deliveryId.toString(), delivery == null ? null : delivery.evidenceEpoch(),
                inspection == null ? null : Long.toString(inspection.id()), inspection == null ? null : inspection.rowVersion(),
                row == null ? null : row.rowVersion(), total, received, total - received, payments, requests);
    }

    private EarlyClosureMapper.Proposal required(long workspace, long id) {
        var proposal = rows.lock(workspace, id);
        if (proposal == null) throw ApiException.hidden();
        return proposal;
    }

    private boolean current(EarlyClosureMapper.Proposal proposal, Basis basis) {
        return basis != null && verified(proposal).basis().equals(basis);
    }

    private Snapshot verified(EarlyClosureMapper.Proposal proposal) {
        var snapshot = json.readValue(proposal.snapshotJson(), Snapshot.class);
        if (!hashes.canonical(snapshot).equals(proposal.snapshotHash())) throw stale();
        return snapshot;
    }

    private Offer view(ContractDraftService.Locked locked, EarlyClosureMapper.Proposal proposal, Basis basis) {
        var snapshot = verified(proposal);
        var receipts = agreements.decisions(proposal.id()).stream().map(receipt -> new AgreementDtos.Receipt(
                Long.toString(receipt.actorId()), receipt.action(), receipt.snapshotHash(),
                receipt.createdAt().atOffset(java.time.ZoneOffset.UTC))).toList();
        return new Offer(Long.toString(proposal.id()), proposal.status(), proposal.snapshotHash(), snapshot,
                proposal.proposerId() == locked.basis().actor().id(),
                "PENDING".equals(proposal.status()) && basis != null && snapshot.basis().equals(basis), receipts);
    }

    private static ApiException stale() {
        return new ApiException(409, "STALE_REVISION", "계약·납품·검수 또는 미지급 내역이 바뀌었어요. 최신 기준을 확인해 주세요.");
    }

    private static ApiException conflict(String message) {
        return new ApiException(409, "STATE_CONFLICT", message);
    }
}
