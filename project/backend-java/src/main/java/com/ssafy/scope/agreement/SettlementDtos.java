package com.ssafy.scope.agreement;

import java.time.*;
import java.util.List;
import jakarta.validation.constraints.*;
import com.fasterxml.jackson.annotation.JsonInclude;
import tools.jackson.databind.JsonNode;

public final class SettlementDtos {
    private SettlementDtos() {}
    public record Create(
        @NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String revisionId,
        @NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String deliveryId,
        @NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String inspectionId,
        @NotBlank @Pattern(regexp="[a-f0-9]{64}") String expectedAgreementHash,
        @NotBlank @Pattern(regexp="[a-f0-9]{64}") String expectedDeliveryHash,
        @NotNull @Min(0) Long expectedInspectionVersion,
        @NotNull @Min(0) Long expectedEpoch) {}
    public record Payment(
        @NotNull @Min(0) Long expectedVersion, @NotNull @Min(0) Long expectedEpoch,
        @NotBlank @Pattern(regexp="[a-f0-9]{64}") String basisHash,
        @NotNull @Min(1) @Max(999999999999999L) Long amountWon,
        @NotNull LocalDate paidOn, @NotBlank @Size(max=500) String methodMemo,
        @Pattern(regexp="[1-9][0-9]{0,18}") String supersedesRecordId,
        @JsonInclude(JsonInclude.Include.NON_NULL) @Size(max=1000) String evidenceUrl) {}
    public enum ReceiptDecision { CONFIRM, DISPUTE }
    public record Receipt(
        @NotNull @Min(0) Long expectedVersion, @NotNull @Min(0) Long expectedEpoch,
        @NotBlank @Pattern(regexp="[a-f0-9]{64}") String basisHash,
        @NotNull @Min(0) Long expectedPaymentVersion,
        @NotNull ReceiptDecision decision, @Size(max=900) String reason) {}
    public record Finish(
        @NotNull @Min(0) Long expectedVersion, @NotNull @Min(0) Long expectedEpoch,
        @NotBlank @Pattern(regexp="[a-f0-9]{64}") String basisHash,
        @NotNull @AssertTrue Boolean confirmComplete) {}
    public record PaymentView(String paymentRecordId, String recordedBy, long amountWon,
        LocalDate paidOn, String methodMemo, String status, long rowVersion,
        String supersedesRecordId, String agreementHash, OffsetDateTime createdAt,
        String receiptActorId, String receiptDecision, String receiptReason, OffsetDateTime receiptAt,
        @JsonInclude(JsonInclude.Include.NON_NULL) String evidenceUrl) {}
    public record View(String settlementId, String workspaceId, String revisionId, String deliveryId,
        String inspectionId, long agreedTotalWon, String agreementHash, String deliveryHash,
        String basisHash, String status, long rowVersion, long stateEpoch, boolean basisCurrent,
        long receivedTotalWon, long pendingTotalWon, long remainingWon, int unresolvedDisputes,
        OffsetDateTime completedAt, List<PaymentView> payments) {}
    public record Completion(String workspaceId, String snapshotHash, OffsetDateTime completedAt, JsonNode summary) {}
}
