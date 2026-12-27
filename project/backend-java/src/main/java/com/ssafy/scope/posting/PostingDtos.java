package com.ssafy.scope.posting;
import java.time.*;
import java.util.List;
import jakarta.validation.constraints.*;
import com.ssafy.scope.draft.DraftDtos;
public final class PostingDtos {
    private PostingDtos() {}
    public record Publish(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String draftId,@NotNull @Min(0) Long expectedDraftVersion,@NotNull OffsetDateTime recruitDeadline,@NotNull @AssertTrue Boolean confirmPublicContent) {}
    // An allowlist: private consultation answers and raw AI results never enter the public snapshot.
    public record Snapshot(String schemaVersion,long sourceDraftVersion,String sourceScopeHash,String title,String brief,List<DraftDtos.ItemView> items,DraftDtos.BudgetMode budgetMode,Long budgetAmountWon,DraftDtos.DeadlineMode deadlineMode,LocalDate desiredCompletionDate) {}
    public record Item(String itemId,String itemKey,DraftDtos.Kind kind,DraftDtos.Audience audience,String title,String text,DraftDtos.State state) {}
    public record Detail(String postingId,String postingRevisionId,int revisionNo,long rowVersion,String status,String ownerNickname,String title,String brief,String serviceType,String developmentType,List<Item> items,DraftDtos.BudgetMode budgetMode,Long budgetAmountWon,DraftDtos.DeadlineMode deadlineMode,LocalDate desiredCompletionDate,OffsetDateTime recruitDeadline,String snapshotHash,List<String> matchingRoutes) {}
    public record Summary(String postingId,String postingRevisionId,String title,String status,DraftDtos.BudgetMode budgetMode,Long budgetAmountWon,DraftDtos.DeadlineMode deadlineMode,LocalDate desiredCompletionDate,OffsetDateTime recruitDeadline,
                          long applicantCount,String ownerNickname) {}
    public record Page(List<Summary> items,String nextCursor) {}
}
