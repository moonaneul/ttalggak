package com.ssafy.scope.agreement;
import java.time.*;import java.util.List;import jakarta.validation.Valid;import jakarta.validation.constraints.*;
import tools.jackson.databind.JsonNode;
import com.fasterxml.jackson.annotation.JsonInclude;
public final class ChangeDtos {
 private ChangeDtos() {}
 public record RequestInput(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String baseRevisionId,@NotNull @Min(0)Long expectedEpoch,@NotBlank @Size(max=4000)String description,LocalDate desiredBy,@NotNull @Size(max=100)List<@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String> targetRequirementIds) {}
 public record EditRequest(@NotNull @Min(0)Long expectedVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String baseRevisionId,@NotNull @Min(0)Long expectedEpoch,@NotBlank @Size(max=4000)String description,LocalDate desiredBy,@NotNull @Size(max=100)List<@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String> targetRequirementIds) {}
 public record Cancel(@NotNull @Min(0)Long expectedVersion) {}
 public record WorkRequest(String workRequestId,String workspaceId,String baseRevisionId,String requesterId,String kind,String status,String description,LocalDate desiredBy,long rowVersion,long stateEpoch,boolean basisCurrent,List<String> targetRequirementIds,String originInspectionId) {}
 public record RequestPage(List<WorkRequest> items,String nextCursor) {}
 public enum ManualKind { QUESTION, CORRECTION, CHANGE, UNKNOWN }
 public enum CorrectionAction { START_WORK, SUBMIT_RESULT, CONFIRM, REQUEST_REWORK }
 public record Classification(@NotNull @Min(0) Long expectedVersion, @NotNull @Min(0) Long expectedEpoch,
                              @NotNull ManualKind kind) {}
 public record CorrectionCommand(@NotNull @Min(0) Long expectedVersion, @NotNull @Min(0) Long expectedEpoch,
                                 @NotNull CorrectionAction action, @Size(max=2000) String note,
                                 @Size(max=1000) String evidenceUrl) {}
 public record RequestEvent(String id, String type, String actorId, OffsetDateTime createdAt, JsonNode detail) {}
 public record RequestEvents(List<RequestEvent> items, String nextCursor) {}
 public record AnalysisStart(@NotNull @Min(0)Long expectedVersion,@NotNull @Min(0)Long expectedEpoch,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String baseRevisionId,@NotNull @AssertTrue Boolean allowAiUse,@NotBlank @Size(max=40)String consentVersion) {}
 public enum RequestKind { CHANGE,CORRECTION }
 public enum Kind { FUNCTION,QUALITY,DELIVERABLE }
 public record Criterion(@NotNull AgreementDtos.Inspector inspectorType,@NotBlank @Size(max=2000)String method,@NotBlank @Size(max=2000)String expectedResult,@NotBlank @Size(max=2000)String environmentNote) {}
 public record Patch(@Pattern(regexp="[1-9][0-9]{0,18}")String requirementId,@NotBlank @Size(max=160)String title,@NotBlank @Size(max=2000)String text,@NotNull Kind kind,@NotNull ContractDraftDtos.Scope scopeType,@NotNull @Size(max=10)List<@NotNull @Valid Criterion> criteria) {}
 public record Conditions(@NotNull AgreementDtos.Tax taxType,@NotNull AgreementDtos.StartMode startMode,LocalDate startDate,@NotNull @Min(1) @Max(3650)Integer reviewDays,@NotNull @Min(1) @Max(3650)Integer recheckDays,@NotNull AgreementDtos.ReviewStart reviewStartRule,LocalDate explicitReviewDate,@NotBlank @Size(max=2000)String paymentClause,LocalDate paymentDueDate,@NotBlank @Size(max=2000)String additionalCosts,@NotBlank @Size(max=2000)String sourceCodeClause,@NotBlank @Size(max=2000)String defectSupportClause,@NotBlank @Size(max=2000)String cancellationClause) {}
 public record DraftInput(@NotNull @Min(0)Long expectedRequestVersion,@NotNull @Min(0)Long expectedEpoch,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String baseRevisionId,@NotNull RequestKind requestKind,@NotBlank @Size(max=2000)String classificationReason,@NotNull @Min(-999999999999999L) @Max(999999999999999L)Long amountDeltaWon,@NotNull Integer durationDeltaDays,@NotNull @Size(max=50)List<@NotNull @Valid Patch> patches,@Valid Conditions conditions,@Pattern(regexp="[1-9][0-9]{0,18}")String aiRunId,
                          @JsonInclude(JsonInclude.Include.NON_NULL) @Pattern(regexp="[1-9][0-9]{0,18}")String counterProposalId) {}
 public record Analysis(String workRequestId,long requestVersion,String baseRevisionId,boolean basisCurrent,com.ssafy.scope.consultation.ConsultationDtos.Result job) {}
}
