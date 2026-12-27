package com.ssafy.scope.notification;

import com.ssafy.scope.auth.SessionActor;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.notification.persistence.NotificationMapper;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Profile("db")
public class NotificationService {
    private static final int BATCH_READ_LIMIT = 50;
    public record View(String id,String eventKey,String targetKind,String targetId,java.time.OffsetDateTime createdAt,java.time.OffsetDateTime readAt) {}
    public record Page(List<View> items, String nextCursor, int batchReadLimit) {}
    public record Unread(long unreadCount) {}
    public record Read(boolean read, long unreadCount) {}
    public record BatchRead(@NotNull @Size(min = 1, max = BATCH_READ_LIMIT)
            List<@NotNull @Pattern(regexp = "[1-9][0-9]{0,18}") String> notificationIds) {}
    private final NotificationMapper rows;
    public NotificationService(NotificationMapper rows){this.rows=rows;}

    public void developerRecommended(long developer, long posting) {
        rows.enqueue(developer, "AI_RECOMMENDED:" + posting, "POSTING", posting);
    }

    public void supportRequested(long developer, long invitation, long posting) {
        rows.enqueue(developer, "SUPPORT_INVITATION_RECEIVED:" + invitation, "POSTING", posting);
    }

    public void supportRequestDeclined(long client, long invitation, long posting) {
        rows.enqueue(client, "SUPPORT_INVITATION_DECLINED:" + invitation, "POSTING", posting);
    }

    public void supportRequestCanceled(long developer, long invitation, long posting) {
        rows.enqueue(developer, "SUPPORT_INVITATION_CANCELED:" + invitation, "POSTING", posting);
    }

    public void applicationReceived(long owner, long posting, long application) {
        rows.enqueue(owner, "APPLICATION_RECEIVED:" + posting + ":" + application, "APPLICATION", application);
    }

    public void applicationsNotSelected(long posting) {
        rows.applicantsNotSelected(posting, "APPLICATION_NOT_SELECTED:" + posting);
    }

    public void applicationRevised(long owner, long application, long revision) {
        rows.enqueue(owner, "APPLICATION_REVISED:" + revision, "APPLICATION", application);
    }

    public void postingRevised(long posting, long revision) {
        rows.applicants(posting, "POSTING_REVISED:" + posting + ":" + revision);
    }

    public void postingCanceled(long posting, long version) {
        rows.applicants(posting, "POSTING_CANCELED:" + posting + ":" + version);
    }

    public void applicationReconfirmationRequired(long posting, long revision) {
        rows.applicantsAwaitingReconfirmation(posting, "APPLICATION_RECONFIRM_REQUIRED:" + posting + ":" + revision);
    }

    public void clarificationAsked(long developer, long thread, long application) {
        rows.enqueue(developer, "CLARIFICATION_ASKED:" + thread, "APPLICATION", application);
    }

    public void clarificationReplied(long owner, long posting, long reply, long application) {
        rows.enqueue(owner, "CLARIFICATION_REPLIED:" + posting + ":" + reply, "APPLICATION", application);
    }

    public void selectionRequested(long developer, long offer, long application) {
        rows.enqueue(developer, "SELECTION_OFFER_RECEIVED:" + offer, "APPLICATION", application);
    }

    public void selectionAccepted(long client, long offer, long application, long workspace) {
        rows.enqueue(client, "SELECTION_OFFER_ACCEPTED:" + offer + ":" + workspace, "APPLICATION", application);
    }

    public void selectionDeclined(long client, long offer, long application, long posting) {
        rows.enqueue(client, "SELECTION_OFFER_DECLINED:" + offer + ":" + posting, "APPLICATION", application);
    }

    public void selectionCanceled(long developer, long offer, long application) {
        rows.enqueue(developer, "SELECTION_OFFER_CANCELED:" + offer, "APPLICATION", application);
    }

    public void directInvitationReceived(long developer, long invitation) {
        rows.enqueue(developer, "DIRECT_INVITATION_RECEIVED:" + invitation, "DIRECT_INVITATION", invitation);
    }

    public void directInvitationAccepted(long client, long invitation, long workspace) {
        rows.enqueue(client, "DIRECT_INVITATION_ACCEPTED:" + invitation + ":" + workspace, "DIRECT_INVITATION", invitation);
    }

    public void directInvitationDeclined(long client, long invitation) {
        rows.enqueue(client, "DIRECT_INVITATION_DECLINED:" + invitation, "DIRECT_INVITATION", invitation);
    }

    public void directInvitationCanceled(long developer, long invitation) {
        rows.enqueue(developer, "DIRECT_INVITATION_CANCELED:" + invitation, "DIRECT_INVITATION", invitation);
    }

    public void initialAgreementSubmitted(long responder, long proposal, String targetKind, long targetId) {
        rows.enqueue(responder, "INITIAL_AGREEMENT_SUBMITTED:" + proposal, targetKind, targetId);
    }

    public void initialAgreementConfirmed(long proposer, long proposal, long workspace) {
        rows.enqueue(proposer, "INITIAL_AGREEMENT_CONFIRMED:" + proposal, "WORKSPACE", workspace);
    }

    public void initialAgreementRejected(long proposer, long proposal, long workspace, String targetKind, long targetId) {
        rows.enqueue(proposer, "INITIAL_AGREEMENT_REJECTED:" + proposal + ":" + workspace, targetKind, targetId);
    }

    public void initialAgreementWithdrawn(long responder, long proposal, long workspace, String targetKind, long targetId) {
        rows.enqueue(responder, "INITIAL_AGREEMENT_WITHDRAWN:" + proposal + ":" + workspace, targetKind, targetId);
    }

    public void workRequestReceived(long developer, long request, long workspace) {
        rows.enqueue(developer, "WORK_REQUEST_RECEIVED:" + request, "WORKSPACE", workspace);
    }

    public void changeProposalSubmitted(long responder, long proposal, long workspace) {
        rows.enqueue(responder, "CHANGE_PROPOSAL_SUBMITTED:" + proposal, "WORKSPACE", workspace);
    }

    public void changeAgreementConfirmed(long proposer, long proposal, long workspace) {
        rows.enqueue(proposer, "CHANGE_AGREEMENT_CONFIRMED:" + proposal, "WORKSPACE", workspace);
    }

    public void changeProposalRejected(long proposer, long proposal, long workspace) {
        rows.enqueue(proposer, "CHANGE_PROPOSAL_REJECTED:" + proposal, "WORKSPACE", workspace);
    }

    public void changeProposalWithdrawn(long responder, long proposal, long workspace) {
        rows.enqueue(responder, "CHANGE_PROPOSAL_WITHDRAWN:" + proposal, "WORKSPACE", workspace);
    }

    public void inspectionRequested(long client, long inspection, long workspace) {
        rows.enqueue(client, "INSPECTION_REQUESTED:" + inspection, "WORKSPACE", workspace);
    }

    public void inspectionCorrectionsRequested(long developer, long inspection, long workspace) {
        rows.enqueue(developer, "INSPECTION_CORRECTIONS_REQUESTED:" + inspection, "WORKSPACE", workspace);
    }

    public void inspectionAccepted(long developer, long inspection, long workspace) {
        rows.enqueue(developer, "INSPECTION_ACCEPTED:" + inspection, "WORKSPACE", workspace);
    }

    public void inspectionHelpRequested(long developer, long workspace, long inspection, long help) {
        rows.enqueue(developer, "INSPECTION_HELP_REQUESTED:" + inspection + ":" + help, "WORKSPACE", workspace);
    }

    public void inspectionHelpReplied(long client, long workspace, long inspection, long help, long reply) {
        rows.enqueue(client, "INSPECTION_HELP_REPLIED:" + inspection + ":" + help + ":" + reply, "WORKSPACE", workspace);
    }

    public void paymentRecorded(long developer, long payment, long workspace) {
        rows.enqueue(developer, "PAYMENT_RECORDED:" + payment, "WORKSPACE", workspace);
    }

    public void paymentConfirmed(long client, long payment, long workspace) {
        rows.enqueue(client, "PAYMENT_RECEIPT_CONFIRMED:" + payment, "WORKSPACE", workspace);
    }

    public void paymentDisputed(long client, long payment, long workspace) {
        rows.enqueue(client, "PAYMENT_RECHECK_REQUESTED:" + payment, "WORKSPACE", workspace);
    }

    public void projectCompleted(long developer, long workspace) {
        rows.enqueue(developer, "PROJECT_COMPLETED:" + workspace, "WORKSPACE", workspace);
    }

    public void earlyClosure(long recipient, long workspace, long proposal, String status) {
        rows.enqueue(recipient, "EARLY_CLOSURE_" + status + ":" + proposal, "WORKSPACE", workspace);
    }

    public void feedbackAvailable(long firstAuthor, long workspace) {
        rows.enqueue(firstAuthor, "FEEDBACK_AVAILABLE:" + workspace, "WORKSPACE", workspace);
    }

    public Unread unread() {
        return new Unread(rows.unreadCount(SessionActor.current().memberId()));
    }

    public Page list(Long cursor, int limit) {
        if(limit<1||limit>50||(cursor!=null&&cursor<1))throw new ApiException(400,"VALIDATION_FAILED","올바른 알림 조회 범위를 입력해 주세요.");
        var found=rows.list(SessionActor.current().memberId(),cursor,limit+1);
        var items=found.stream().limit(limit).map(x->new View(Long.toString(x.id()),x.eventKey(),x.targetKind(),x.targetId()==null?null:Long.toString(x.targetId()),x.createdAt().atOffset(java.time.ZoneOffset.UTC),x.readAt()==null?null:x.readAt().atOffset(java.time.ZoneOffset.UTC))).toList();
        return new Page(items, found.size() > limit ? items.getLast().id() : null, BATCH_READ_LIMIT);
    }

    @Transactional
    public Read read(long id) {
        return markRead(List.of(id));
    }

    @Transactional
    public Read readMany(BatchRead batch) {
        List<Long> ids;
        try {
            ids = batch.notificationIds().stream().map(Long::parseLong).distinct().toList();
        } catch (NumberFormatException exception) {
            throw new ApiException(400, "VALIDATION_FAILED", "올바른 알림 번호를 입력해 주세요.");
        }
        return markRead(ids);
    }

    private Read markRead(List<Long> ids) {
        long actor = SessionActor.current().memberId();
        if (rows.lockOwned(actor, ids).size() != ids.size()) throw ApiException.hidden();
        rows.readOwned(actor, ids);
        return new Read(true, rows.unreadCount(actor));
    }
}
