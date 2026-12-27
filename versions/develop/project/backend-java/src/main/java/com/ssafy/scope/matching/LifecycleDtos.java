package com.ssafy.scope.matching;
import java.time.*;import java.util.List;import java.util.Map;
import jakarta.validation.Valid;import jakarta.validation.constraints.*;
import com.ssafy.scope.draft.DraftDtos;
import com.ssafy.scope.matching.MatchingDtos.Answer;
import com.ssafy.scope.posting.PostingDtos;
import tools.jackson.databind.JsonNode;

public final class LifecycleDtos {
 private LifecycleDtos() {}
 public record PostingItem(@NotBlank @Pattern(regexp="[a-z][a-z0-9_-]{0,39}")String itemKey,@NotNull DraftDtos.Kind kind,@NotNull DraftDtos.Audience audience,@NotBlank @Size(max=160)String title,@NotNull @Size(max=2000)String text,@NotNull DraftDtos.State state) {}
 public record RevisePosting(@NotNull @Min(0)Long expectedPostingVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String basePostingRevisionId,@NotBlank @Size(max=160)String title,@NotBlank @Size(max=4000)String brief,@NotNull @Size(min=1,max=50)List<@NotNull @Valid PostingItem> items,@NotNull DraftDtos.BudgetMode budgetMode,@Min(1) @Max(999999999999999L)Long budgetAmountWon,@NotNull DraftDtos.DeadlineMode deadlineMode,LocalDate desiredCompletionDate) {}
 public record PostingProof(@NotNull @Min(0)Long expectedPostingVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String basePostingRevisionId) {}
 public record ReopenPosting(@NotNull @Min(0)Long expectedPostingVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String basePostingRevisionId,@NotNull OffsetDateTime recruitDeadline) {}
 public record ReviseApplication(@NotNull @Min(0)Long expectedApplicationVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String baseApplicationRevisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String postingRevisionId,@NotNull @AssertTrue Boolean confirmCurrentPosting,@NotNull @Min(1) @Max(999999999999999L)Long quoteAmountWon,@NotNull @Min(1)Integer durationDays,LocalDate availableStartDate,@NotNull @Size(max=50)List<@NotNull @Valid Answer> answers,@NotBlank @Size(max=4000)String workPlan,@NotBlank @Size(max=4000)String additionalCosts) {}
 public record WithdrawApplication(@NotNull @Min(0)Long expectedApplicationVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}")String baseApplicationRevisionId,@NotBlank @Size(max=900)String reason) {}
 public record PostingRevision(String postingRevisionId,int revisionNo,boolean current,String snapshotHash,PostingDtos.Snapshot snapshot) {}
 public record PostingHistory(String postingId,String status,List<PostingRevision> items,String nextCursor) {}
 public record ApplicationRevision(String applicationRevisionId,int revisionNo,String postingRevisionId,boolean current,long quoteAmountWon,int durationDays,LocalDate availableStartDate,List<MatchingDtos.Answer> answers,String workPlan,String additionalCosts,JsonNode profileSnapshot,String snapshotHash,OffsetDateTime submittedAt,Map<String,String> itemTitles) {}
 public record ApplicationHistory(String applicationId,String status,String route,String sourceInvitationId,List<ApplicationRevision> items,String nextCursor) {}
}
