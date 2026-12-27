package com.ssafy.scope.agreement;

import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.draft.DraftHash;
import com.ssafy.scope.draft.DraftDtos;
import com.ssafy.scope.posting.PostingMapper;
import com.ssafy.scope.review.ReviewAccess;
import com.ssafy.scope.review.ReviewMapper;
import java.time.LocalDate;
import java.util.*;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Internal, local-only CONTRACT_INTELLIGENCE basis. No controller, external IO,
 * model calls, workflow mutations or new DB schema. Locks use existing access rules. */
@Service @Profile("db")
@Transactional(isolation = Isolation.READ_COMMITTED)
public class ContractIntelligenceBasisService {
    private static final List<String> TERM_KEYS = List.of("paymentClause", "additionalCosts",
            "sourceCodeClause", "defectSupportClause", "cancellationClause");
    private final ContractDraftService drafts;
    private final ContractDraftMapper rows;
    private final AgreementMapper agreementRows;
    private final AgreementService agreements;
    private final DraftHash hashes;
    private final JsonMapper json;
    private final PostingMapper postings;
    private final ReviewMapper conversations;

    public ContractIntelligenceBasisService(ContractDraftService drafts, ContractDraftMapper rows,
            AgreementMapper agreementRows, AgreementService agreements, DraftHash hashes, JsonMapper json, PostingMapper postings, ReviewMapper conversations) {
        this.drafts = drafts;
        this.rows = rows;
        this.agreementRows = agreementRows;
        this.agreements = agreements;
        this.hashes = hashes;
        this.json = json;
        this.postings = postings;
        this.conversations = conversations;
    }

    public record Guard(String workspaceId, String revisionId, long rowVersion, long stateEpoch,
                        String snapshotHash) {}
    public record SourceItem(String sourceId, String title, String text, String kind, String audience,
                             String knowledgeState, String scopeState) {}
    public record Origin(String postingItemId, String draftItemId, String threadId, String replyId,
                         String originalAnswerState, String originalAnswerText, SourceItem sourceItem) {}
    public record ScopeItem(String requirementId, String title, String text, String kind, String scopeType,
                            long additionalAmountWon, int additionalDays, Origin origin) {}
    public record ProposalContext(String postingRevisionId, String applicationRevisionId,
                                  Long applicationVersion, String invitationId, String invitationSnapshotHash,
                                  String applicationHash, String workPlan, String additionalCosts,
                                  String availableStartProposal) {}
    public record Schedule(String taxType, String startMode, LocalDate startDate, LocalDate deliveryDueDate,
                           Integer reviewDays, Integer recheckDays, String reviewStartRule, LocalDate explicitReviewDate) {}
    public record Criterion(String criterionId, String requirementId, String inspectorType, String method,
                            String expectedResult, String environmentJson, boolean required) {}
    public record Payment(int sequenceNo, long amountWon, String conditionText, LocalDate dueDate) {}
    public record Basis(String schemaVersion, String dataBoundary, Guard guard, String actorRole,
                        String basisFormat, long baseAmountWon, int baseDurationDays, long amountWon,
                        int durationDays, List<ScopeItem> items, ProposalContext proposalContext,
                        Map<String,String> savedTerms, Schedule schedule, List<Criterion> criteria,
                        List<Payment> payments, String agreementState) {}

    /** Caller supplies only expected identifiers/version, never agreement facts.
     * re-capture before showing or using a result to reject stale results. */
    public Basis capture(long workspace, long revision, long expectedVersion, long expectedEpoch, String expectedHash) {
        return captureReview(workspace, revision, expectedVersion, expectedEpoch, expectedHash, false).basis();
    }

    // The clarification service stores one question per thread. Reply revisions
    // always address that root, never the previous revision of the answer.
    public record Exchange(String requirementId, String threadId, String messageId,
                           String replyToMessageId, String question, String answer) {}
    public record ReviewInput(Basis basis, List<Exchange> clarifications) {}

    public ReviewInput captureReview(long workspace, long revision, long expectedVersion, long expectedEpoch,
                                     String expectedHash, boolean includeReplies) {
        var locked = drafts.lock(workspace, false, false);
        var latest = rows.latest(workspace);
        if (latest == null || latest.id() != revision || latest.workspaceId() != workspace
                || !"DRAFT".equals(latest.status()) || !"NEGOTIATING".equals(locked.space().phase())
                || expectedHash == null || !Objects.equals(latest.snapshotHash(), expectedHash)
                || !expectedHash.matches("[a-f0-9]{64}") || latest.rowVersion() != expectedVersion
                || locked.space().stateEpoch() != expectedEpoch) throw ReviewAccess.stale();
        var view = drafts.view(locked, latest);
        if (!view.basisCurrent()) throw ReviewAccess.stale();
        boolean direct = locked.basis().direct() != null;
        drafts.current(locked, expectedEpoch, direct ? null : view.applicationVersion(),
                view.postingRevisionId(), view.applicationRevisionId());
        var rawItems = rows.items(workspace, revision);
        var terms = view.terms();
        if (terms.path("change").isObject()) throw ApiException.hidden();
        var format = terms.path("basisFormat").asText();
        if (!(direct ? "direct-invitation-contract-v1" : "proposal-contract-draft-v1").equals(format))
            throw ReviewAccess.stale();
        boolean supplemented = terms.path("supplement").isObject();
        String verifiedHash = supplemented ? hashes.canonical(agreements.snapshot(locked, latest))
                : drafts.snapshot(terms, rawItems);
        if (!verifiedHash.equals(expectedHash)) throw ReviewAccess.stale();

        // Preserve the original posted/invited request independently from the
        // selected clarification text. Do not trust browser-side projections.
        var sourceItems = new LinkedHashMap<String,SourceItem>();
        if (direct) {
            var source = json.readValue(locked.basis().direct().snapshotJson(), DraftDtos.DraftView.class);
            for (var s : source.items()) {
                var value = new SourceItem(s.itemId(), s.title(), s.text(), s.kind().name(), s.audience().name(), s.state().name(), null);
                if (sourceItems.put(value.sourceId(), value) != null) throw ReviewAccess.stale();
            }
        } else {
            for (var s : postings.items(locked.basis().posting().revisionId())) {
                var value = new SourceItem(Long.toString(s.id()), s.title(), s.requirementText(), s.itemType(), s.audience(), s.knowledgeState(), s.scopeState());
                if (sourceItems.put(value.sourceId(), value) != null) throw ReviewAccess.stale();
            }
        }

        var items = new ArrayList<ScopeItem>();
        var ids = new HashSet<Long>();
        long amount = view.baseAmountWon();
        long days = view.baseDurationDays();
        for (var item : rawItems) {
            if (!ids.add(item.requirementId()) || !Set.of("INCLUDED", "EXCLUDED", "DEFERRED").contains(item.scopeType()))
                throw ReviewAccess.stale();
            var details = json.readTree(item.detailsJson());
            long add = details.path("additionalAmountWon").asLong(0);
            int addDays = details.path("additionalDays").asInt(0);
            amount = Math.addExact(amount, add);
            days = Math.addExact(days, addDays);
            String sourceId = direct ? nullable(details, "draftItemId") : id(item.postingItemId());
            var original = sourceItems.remove(sourceId);
            if (original == null) throw ReviewAccess.stale();
            var origin = new Origin(id(item.postingItemId()), nullable(details, "draftItemId"),
                    id(item.threadId()), id(item.replyId()), nullable(details, "originalAnswerState"),
                    nullable(details, "originalAnswerText"), original);
            items.add(new ScopeItem(Long.toString(item.requirementId()), item.name(), item.description(), item.kind(),
                    item.scopeType(), add, addDays, origin));
        }
        if (items.isEmpty() || !sourceItems.isEmpty() || amount != view.totalAmountWon() || days != view.durationDays()) throw ReviewAccess.stale();
        var proposal = new ProposalContext(view.postingRevisionId(), view.applicationRevisionId(),
                direct ? null : view.applicationVersion(), nullable(terms,"invitationId"),
                nullable(terms,"invitationSnapshotHash"), nullable(terms,"applicationHash"),
                nullable(terms,"workPlan"), nullable(terms,"additionalCosts"), nullable(terms,"availableStartProposal"));
        // Before supplementing: DB contains defaults, not agreed conditions.
        // Never convert those defaults into AI-confirmed facts.
        var saved = new LinkedHashMap<String,String>();
        Schedule schedule = null;
        var criteria = new ArrayList<Criterion>();
        var payments = new ArrayList<Payment>();
        var sourceCriteria = agreementRows.criteria(revision);
        var sourcePayments = agreementRows.payments(revision);
        if (supplemented) {
            var s = agreementRows.terms(revision);
            if (s == null) throw ReviewAccess.stale();
            for (String name : TERM_KEYS) {
                String value = nullable(terms.path("supplement"), name);
                if (value == null || value.isBlank()) throw ReviewAccess.stale();
                saved.put(name, value);
            }
            schedule = new Schedule(s.taxType(), s.startMode(), s.startDate(), s.deliveryDueDate(),
                    s.reviewDays(), s.recheckDays(), s.reviewStartRule(), s.explicitReviewDate());
            var included = new HashSet<String>();
            for (var item : items) {
                if ("DEFERRED".equals(item.scopeType())) throw ReviewAccess.stale();
                if ("INCLUDED".equals(item.scopeType())) included.add(item.requirementId());
            }
            var covered = new HashSet<String>();
            for (var c : sourceCriteria) {
                String requirement = Long.toString(c.requirementId());
                if (!included.contains(requirement)) throw ReviewAccess.stale();
                covered.add(requirement);
                criteria.add(new Criterion(Long.toString(c.id()), requirement, c.inspectorType(), c.method(),
                        c.expectedResult(), c.environmentJson(), c.isRequired()));
            }
            for (var p : sourcePayments) payments.add(new Payment(p.sequenceNo(), p.amount(), p.conditionText(), p.dueDate()));
            if (included.isEmpty() || !covered.equals(included) || payments.size() != 1
                    || payments.getFirst().amountWon() != view.totalAmountWon()
                    || !payments.getFirst().conditionText().equals(saved.get("paymentClause"))) throw ReviewAccess.stale();
        } else if (!sourceCriteria.isEmpty() || !sourcePayments.isEmpty()) throw ReviewAccess.stale();

        long actor = locked.basis().actor().id();
        if (actor != locked.basis().clientId() && actor != locked.basis().developerId()) throw ApiException.hidden();
        String role = actor == locked.basis().clientId() ? "CLIENT" : "DEVELOPER";
        var basis = new Basis("contract-intelligence-basis-v1", "LOCAL_ONLY_UNAPPROVED_FOR_EXTERNAL_TRANSFER",
                new Guard(Long.toString(workspace), Long.toString(revision), expectedVersion, expectedEpoch, expectedHash),
                role, format, view.baseAmountWon(), view.baseDurationDays(), view.totalAmountWon(), view.durationDays(),
                List.copyOf(items), proposal, Collections.unmodifiableMap(saved), schedule, List.copyOf(criteria),
                List.copyOf(payments), supplemented ? "SAVED_DRAFT_TERMS" : "DRAFT_TERMS_INCOMPLETE");
        if (json.writeValueAsBytes(basis).length > 240_000)
            throw new ApiException(413, "AI_INPUT_TOO_LARGE", "계약 원문이 처리 한도를 초과했습니다. 자동으로 자르지 않습니다.");
        var links = new ArrayList<Exchange>();
        if (includeReplies && !direct) {
            for (var item : rawItems) {
                if (!"INCLUDED".equals(item.scopeType())) continue;
                if (item.threadId() == null && item.replyId() == null) continue;
                if (item.threadId() == null || item.replyId() == null) throw ReviewAccess.stale();
                var t = conversations.thread(item.threadId());
                var r = conversations.latest(item.threadId());
                var context = locked.basis();
                // drafts.view has already checked thread version and current application.
                if (t == null || r == null || t.id() != item.threadId() || r.id() != item.replyId()
                        || t.applicationId() != context.head().id() || r.applicationId() != t.applicationId()
                        || t.postingRevisionId() != context.posting().revisionId()
                        || !Objects.equals(t.applicationRevisionId(), context.head().revisionId())
                        || !Objects.equals(item.postingItemId(), t.postingItemId())
                        || t.askedBy() != context.clientId() || r.answeredBy() != context.developerId()
                        || !"ANSWERED".equals(t.status()) || r.threadId() != t.id()) throw ReviewAccess.stale();
                links.add(new Exchange(Long.toString(item.requirementId()), Long.toString(t.id()),
                        "r-" + r.id(), "q-" + t.id(), t.questionText(), r.answerText()));
            }
        }
        return new ReviewInput(basis, List.copyOf(links));
    }

    private static String nullable(JsonNode node, String field) {
        var value = node.path(field);
        return value.isMissingNode() || value.isNull() ? null : value.asText();
    }

    private static String id(Long value) { return value == null ? null : Long.toString(value); }
}
