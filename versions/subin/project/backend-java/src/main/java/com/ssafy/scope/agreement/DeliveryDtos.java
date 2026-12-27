package com.ssafy.scope.agreement;
import java.time.*;import java.util.List;import jakarta.validation.Valid;import jakarta.validation.constraints.*;import com.fasterxml.jackson.annotation.JsonInclude;
public final class DeliveryDtos {
 private DeliveryDtos() {}
 public enum CheckResult { PASS,FAIL,NOT_RUN }
 public enum ObservationResult { UNCHECKED,PASS,FAIL,BLOCKED,EVIDENCE_PENDING,RECHECK }
 public record Artifact(@NotBlank @Size(max=160)String label,@NotBlank @Size(max=1000)String url) {}
 public record CheckVerification(@NotBlank @Size(max=1000)String testEnvironment,
                                 @NotBlank @Size(max=2000)String testInput,
                                 @NotNull @Size(max=20)List<@NotNull @Min(0) @Max(19)Integer> evidenceArtifactIndices) {}
 public record Check(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String criterionId,@NotNull CheckResult result,@NotBlank @Size(max=2000)String evidence,
                     @JsonInclude(JsonInclude.Include.NON_NULL) @Valid CheckVerification verification) {}
 public record Correction(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String criterionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String workRequestId,@NotBlank @Size(max=2000)String correctionText,@NotBlank @Size(max=2000)String verificationText,@Min(0) @Max(19)Integer evidenceArtifactIndex) {}
 public record Create(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String revisionId,@NotNull @Min(0)Long expectedEpoch,@Pattern(regexp="[1-9][0-9]{0,18}")String previousDeliveryId,@NotBlank @Size(max=120)String releaseRef,@NotBlank @Size(max=2000)String notes,@NotNull @Size(min=1,max=20)List<@NotNull @Valid Artifact> artifacts,@NotNull @Size(min=1,max=150)List<@NotNull @Valid Check> checks,@NotNull @Size(max=150)List<@NotNull @Valid Correction> corrections) {}
 public record Proof(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String revisionId,@NotNull @Min(0)Long expectedEpoch,@NotBlank @Pattern(regexp="[a-f0-9]{64}")String expectedDeliveryHash) {}
 public record ArtifactView(String artifactId,String label,String url) {}
 public record CheckVerificationView(String testEnvironment,String testInput,List<String> evidenceArtifactIds) {}
 public record CheckView(String criterionId,String result,String evidence,
                        @JsonInclude(JsonInclude.Include.NON_NULL) CheckVerificationView verification) {}
 public record CorrectionView(String correctionId,String criterionId,String workRequestId,String previousDeliveryId,String originInspectionId,int observedSequence,String observedProblem,String correctionText,String verificationText,String artifactId) {}
 public record View(String deliveryId,String workspaceId,String revisionId,int deliveryNo,String status,String previousDeliveryId,String releaseRef,String notes,String deliveryHash,long evidenceEpoch,long stateEpoch,boolean basisCurrent,OffsetDateTime submittedAt,OffsetDateTime accessConfirmedAt,List<ArtifactView> artifacts,List<CheckView> checks,List<CorrectionView> corrections) {}
 public record Page(List<View> items,String nextCursor) {}
 public record Observation(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String criterionId,@NotNull ObservationResult result,@Size(max=2000)String actualResult,@NotNull @Size(max=20)List<@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String> evidenceArtifactIds) {}
 public record Record(@NotNull @Min(0)Long expectedVersion,@NotNull @Min(0)Long expectedEpoch,@NotNull @Size(min=1,max=150)List<@NotNull @Valid Observation> observations) {}
 public record Decide(@NotNull @Min(0)Long expectedVersion,@NotNull @Min(0)Long expectedEpoch,@NotNull @AssertTrue Boolean confirmAcceptance) {}
 public record CorrectionsRequested(@NotNull @Min(0)Long expectedVersion,@NotNull @Min(0)Long expectedEpoch,@NotNull @Size(min=1,max=150)List<@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String> criterionIds,@NotBlank @Size(max=2000)String message) {}
 public record CriterionView(String criterionId,String requirementId,String title,String inspectorType,String method,String expectedResult,String environmentNote,boolean required,String result,String actualResult,int observationSequence,List<String> evidenceArtifactIds,String developerResult,String developerEvidence) {}
 public record FixView(String workRequestId,String criterionId,int observedSequence,String status) {}
 public record ReviewTiming(String startRule,OffsetDateTime startsAt,int durationDays,boolean recheck) {}
 public record Inspection(String inspectionId,String workspaceId,String revisionId,String deliveryId,int attemptNo,String status,long rowVersion,long stateEpoch,boolean basisCurrent,OffsetDateTime reviewDeadlineAt,View delivery,List<CriterionView> criteria,List<String> correctionRequestIds,List<String> helpRequestIds,List<FixView> correctionRequests,ReviewTiming reviewTiming,String acceptanceBlockReason) {}
 public record History(List<Inspection> items,String nextCursor) {}
 public record HelpInput(@NotNull @Min(0)Long expectedVersion,@NotNull @Min(0)Long expectedEpoch,@NotNull @Size(min=1,max=150)List<@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String> criterionIds) {}
 public record HelpReply(@NotNull @Min(0)Long expectedVersion,@NotNull @Min(0)Long expectedInspectionVersion,@NotNull @Min(0)Long expectedEpoch,@NotBlank @Size(max=2000)String instructions,@NotBlank @Size(max=2000)String evidenceText) {}
 public record HelpResponse(String responseId,String respondedBy,String instructions,String evidenceText,OffsetDateTime createdAt) {}
 public record Help(String helpRequestId,String inspectionId,String deliveryId,String status,long rowVersion,long inspectionVersion,long stateEpoch,boolean basisCurrent,List<String> criterionIds,List<HelpResponse> responses,String nextCursor) {}
 public record GuideStart(@NotNull @Min(0)Long expectedVersion,@NotNull @Min(0)Long expectedEpoch,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String revisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String deliveryId,@NotNull @Min(0)Long expectedEvidenceEpoch,@NotNull @AssertTrue Boolean allowAiUse,@NotBlank @Size(max=40)String consentVersion) {}
 public record Guide(String inspectionId,String deliveryId,long inspectionVersion,long evidenceEpoch,boolean basisCurrent,com.ssafy.scope.consultation.ConsultationDtos.Result job) {}
}
