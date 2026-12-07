package com.ssafy.scope.agreement;
import java.time.OffsetDateTime;import java.util.List;
import jakarta.validation.Valid;import jakarta.validation.constraints.*;
import tools.jackson.databind.JsonNode;
public final class ContractDraftDtos {
 private ContractDraftDtos() {}
 public enum Scope { INCLUDED,EXCLUDED,DEFERRED }
 public record OfferInput(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String applicationId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String applicationRevisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String postingRevisionId,@NotNull @Min(0)Long expectedApplicationVersion,@NotNull @Min(0)Long expectedPostingVersion,@NotNull OffsetDateTime expiresAt) {}
 public record Accept(@NotNull @Min(0)Long expectedApplicationVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String applicationRevisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String postingRevisionId) {}
 public record Offer(String offerId,String postingId,String applicationId,String postingRevisionId,String applicationRevisionId,String status,OffsetDateTime expiresAt,String workspaceId,boolean basisCurrent,long currentApplicationVersion) {}
 public record Create(@NotNull @Min(0)Long expectedEpoch,@NotNull @Min(0)Long expectedApplicationVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String postingRevisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String applicationRevisionId) {}
 public record Selection(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String replyId,@NotNull @Min(0)Long expectedThreadVersion,@NotBlank @Size(max=4000)String finalText,@NotNull Scope scopeType) {}
 // Full replacement of the selected set: omitted items revert to their original proposal basis.
 public record Apply(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String candidateRevisionId,@NotNull @Min(0)Long expectedDraftVersion,@NotNull @Min(0)Long expectedEpoch,@NotNull @Min(0)Long expectedApplicationVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String postingRevisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String applicationRevisionId,@NotNull @Size(max=50)List<@NotNull @Valid Selection> selections) {}
 public record Item(String requirementId,String postingItemId,String title,String text,String scopeType,String originalAnswerState,String threadId,String replyId,long additionalAmountWon,int additionalDays) {}
 public record Draft(String workspaceId,String revisionId,String status,long rowVersion,long stateEpoch,String postingRevisionId,String applicationRevisionId,long applicationVersion,boolean basisCurrent,long baseAmountWon,long totalAmountWon,int baseDurationDays,int durationDays,String snapshotHash,JsonNode terms,List<Item> items) {}
}
