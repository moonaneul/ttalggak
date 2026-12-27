package com.ssafy.scope.draft;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

public final class DraftDtos {
    private DraftDtos() {}
    public enum Kind { FEATURE, CONDITION }
    public enum Audience { CUSTOMER, OWNER, COMMON }
    public enum State { KNOWN, UNDECIDED, EXCLUDED }
    public enum BudgetMode { NEGOTIABLE, AMOUNT }
    public enum DeadlineMode { NEGOTIABLE, DATE }
    public record ItemInput(
        @Size(max=120) String itemId,
        @Pattern(regexp="[a-z][a-z0-9_-]{0,39}") String itemKey,
        @NotNull Kind kind, @NotNull Audience audience,
        @NotBlank @Size(max=160) String title,
        @NotNull @Size(max=2000) String text, @NotNull State state) {}
    public record SaveDraft(
        @Min(0) Long expectedVersion,
        @NotNull @Size(max=160) String title,
        @NotNull @Size(max=4000) String brief,
        @NotNull @Size(max=50) List<@NotNull @Valid ItemInput> items,
        @NotNull BudgetMode budgetMode,
        @DecimalMin("1") @DecimalMax("999999999999999") @Digits(integer=15,fraction=0) BigDecimal budgetAmountWon,
        @NotNull DeadlineMode deadlineMode, LocalDate desiredCompletionDate,
        @com.fasterxml.jackson.annotation.JsonInclude(com.fasterxml.jackson.annotation.JsonInclude.Include.NON_NULL) Boolean discardConsultationAnswers) {}
    public record ItemCommand(@NotNull @Min(0) Long expectedVersion,@NotNull @Valid ItemInput item) {}
    public record ItemView(String itemId,String itemKey,Kind kind,Audience audience,String title,String text,State state) {}
    public record ConsultationAnswer(String aiRunId,String questionId,String questionText,String answerText) {}
    // Owner-only provenance. Neither posting snapshots nor AI payloads contain this field.
    public record AppliedSource(String draftItemId,String aiRunId,long draftVersion,List<String> answerRefs) {}
    public record Content(String schemaVersion,String brief,List<ItemView> items,BudgetMode budgetMode,
        Long budgetAmountWon,DeadlineMode deadlineMode,LocalDate desiredCompletionDate,List<ConsultationAnswer> consultationAnswers,
        List<AppliedSource> appliedSources) {
        public Content {
            consultationAnswers=consultationAnswers==null?List.of():List.copyOf(consultationAnswers);
            appliedSources=appliedSources==null?List.of():List.copyOf(appliedSources);
        }
        public Content(String schemaVersion,String brief,List<ItemView> items,BudgetMode budgetMode,Long amount,DeadlineMode deadlineMode,LocalDate date){this(schemaVersion,brief,items,budgetMode,amount,deadlineMode,date,List.of(),List.of());}
    }
    public record DraftView(String draftId,String title,String brief,List<ItemView> items,BudgetMode budgetMode,
        Long budgetAmountWon,DeadlineMode deadlineMode,LocalDate desiredCompletionDate,long rowVersion,
        String scopeHash,boolean archived,boolean editable,List<ConsultationAnswer> consultationAnswers,List<AppliedSource> appliedSources) {}
    public record DraftSummary(String draftId,String title,long rowVersion,int featureCount,int conditionCount,boolean archived,boolean editable) {}
    public record DraftPage(List<DraftSummary> items,String nextCursor) {}
    public record Archived(String draftId,long rowVersion,boolean archived) {}
}
