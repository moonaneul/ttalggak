package com.ssafy.scope.agreement;
import java.time.*;import java.util.List;
import jakarta.validation.Valid;import jakarta.validation.constraints.*;import tools.jackson.databind.JsonNode;
public final class AgreementDtos {
 private AgreementDtos() {}
 public enum Tax { INCLUDED,EXCLUDED,EXEMPT }
 public enum StartMode { AGREED_START,FIXED_DATE }
 public enum ReviewStart { SUBMISSION,ACCESS_CONFIRMED,EXPLICIT_DATE }
 public enum Inspector { CLIENT,DEVELOPER,EXTERNAL_REPORT }
 public record CriterionInput(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String requirementId,@NotNull Inspector inspectorType,@NotBlank @Size(max=2000)String method,@NotBlank @Size(max=2000)String expectedResult,@NotBlank @Size(max=2000)String environmentNote) {}
 public record Supplement(@NotNull @Min(0)Long expectedDraftVersion,@NotNull @Min(0)Long expectedEpoch,@Min(0)Long expectedApplicationVersion,@Pattern(regexp="[1-9][0-9]{0,18}")String postingRevisionId,@Pattern(regexp="[1-9][0-9]{0,18}")String applicationRevisionId,@NotNull Tax taxType,@NotNull StartMode startMode,LocalDate startDate,@NotNull @Min(1) @Max(3650)Integer reviewDays,@NotNull @Min(1) @Max(3650)Integer recheckDays,@NotNull ReviewStart reviewStartRule,LocalDate explicitReviewDate,@NotBlank @Size(max=2000)String paymentClause,LocalDate paymentDueDate,@NotBlank @Size(max=2000)String additionalCosts,@NotBlank @Size(max=2000)String sourceCodeClause,@NotBlank @Size(max=2000)String defectSupportClause,@NotBlank @Size(max=2000)String cancellationClause,@NotNull @Size(min=1,max=150)List<@NotNull @Valid CriterionInput> criteria) {}
 public record CreateProposal(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String candidateRevisionId,@NotNull @Min(0)Long expectedDraftVersion,@NotNull @Min(0)Long expectedEpoch,@NotBlank @Pattern(regexp="[a-f0-9]{64}")String expectedPreviewHash) {}
 public record Submit(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String expectedCandidateRevisionId,@NotNull @Min(0)Long expectedCandidateRowVersion,@NotNull @Min(0)Long expectedEpoch,@NotBlank @Pattern(regexp="[a-f0-9]{64}")String expectedPreviewHash,@NotNull @AssertTrue Boolean confirmAgreement,@NotNull OffsetDateTime expiresAt) {}
 public record Decision(@NotBlank @Pattern(regexp="[a-f0-9]{64}")String snapshotHash,@NotNull @Min(0)Long expectedEpoch,@NotNull @AssertTrue Boolean confirmAgreement) {}
 // Older clients sent confirmAgreement=true for every decision. Only /accept may grant consent.
 public record NonAcceptance(
     @NotBlank @Pattern(regexp="[a-f0-9]{64}") String snapshotHash,
     @NotNull @Min(0) Long expectedEpoch,
     Boolean confirmAgreement) {
  Decision asDecision(){return new Decision(snapshotHash,expectedEpoch,false);}
 }
 // Earlier persisted REJECT/WITHDRAW fingerprints contain true. The action still determines consent.
 static Decision fingerprint(Decision input,String action){
  return action.equals("ACCEPT")?input:new Decision(input.snapshotHash(),input.expectedEpoch(),true);
 }
 public record Receipt(String actorId,String action,String snapshotHash,OffsetDateTime createdAt) {}
 public record View(String proposalId,String workspaceId,String revisionId,String status,String proposerId,String responderId,String snapshotHash,long candidateRowVersion,long stateEpoch,boolean basisCurrent,boolean canAccept,OffsetDateTime expiresAt,JsonNode contract,List<Receipt> decisions) {}
 public record Page(List<View> items,String nextCursor) {}
 public record Confirmed(String workspaceId,String revisionId,int versionNo,String snapshotHash,OffsetDateTime confirmedAt,JsonNode contract,List<Receipt> decisions) {}
 public record Version(String revisionId,int versionNo,String snapshotHash,OffsetDateTime confirmedAt,
                       long amountWon,int durationDays) {}
 public record Versions(String workspaceId,String currentRevisionId,List<Version> items,String nextCursor) {}
}
