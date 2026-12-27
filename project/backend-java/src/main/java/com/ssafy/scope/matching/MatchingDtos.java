package com.ssafy.scope.matching;
import java.time.*;
import java.util.List;
import java.util.Map;
import tools.jackson.databind.JsonNode;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import com.ssafy.scope.consultation.ConsultationDtos;
public final class MatchingDtos {
    private MatchingDtos() {}
    public record RecommendationStart(@NotNull @Min(0) Long expectedVersion,@NotNull @AssertTrue Boolean allowAiUse,@NotBlank @Size(max=40) String consentVersion) {}
    public record Invite(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String postingRevisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String recipientId,@NotBlank @Size(max=4000) String message,@Min(1) @Max(8760) Integer responseHours,@Pattern(regexp="[1-9][0-9]{0,18}") String aiRunId) {}
    public record Adjust(@NotNull @Min(1) Long expectedVersion,@NotNull @Min(1) @Max(8760) Integer responseHours) {}
    public record Decision(@NotNull @Min(1) Long expectedVersion) {}
    public record Invitation(String invitationId,String postingId,String postingRevisionId,String senderId,String recipientId,String aiRunId,String route,String message,int responseHours,OffsetDateTime expiresAt,String status,long rowVersion,String recipientNickname) {}
    public record InvitationPage(List<Invitation> items,String nextCursor) {}
    public enum AnswerState { INCLUDED,EXCLUDED,DISCUSS,UNANSWERED }
    public record Answer(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String itemId,@NotNull AnswerState state,@Size(max=2000) String text) {}
    public record ApplicationSubmit(@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String postingRevisionId,@Pattern(regexp="[1-9][0-9]{0,18}") String invitationId,@NotNull @Min(1) @Max(999999999999999L) Long quoteAmountWon,@NotNull @Min(1) Integer durationDays,LocalDate availableStartDate,@NotNull @Size(max=50) List<@NotNull @Valid Answer> answers,@NotBlank @Size(max=4000) String workPlan,@NotBlank @Size(max=4000) String additionalCosts) {}
    public record Application(String applicationId,String applicationRevisionId,String postingId,String postingRevisionId,String applicantId,String invitationId,String route,String status,long rowVersion,long quoteAmountWon,int durationDays,LocalDate availableStartDate,List<Answer> answers,String workPlan,String additionalCosts,String snapshotHash,OffsetDateTime submittedAt,JsonNode profileSnapshot,Map<String,String> itemTitles,String closeReason) {}
    public record PendingSelection(String offerId, OffsetDateTime expiresAt) {}
    public record ApplicationSummary(String applicationId, String applicationRevisionId, String postingId,
            String postingRevisionId, String applicantId, String route, String status, long rowVersion,
            long quoteAmountWon, int durationDays, LocalDate availableStartDate, OffsetDateTime submittedAt,
            String applicantNickname, String closeReason, PendingSelection pendingSelection) {}
    public record ApplicationPage(List<ApplicationSummary> items,String nextCursor) {}
    public record CandidateRequest(String invitationId, String status) {}
    public record CandidateApplication(String applicationId, String status) {}
    public record ExperienceEvidence(String sourceId, String title, List<String> descriptions) {}
    public record Developer(String memberId, String nickname, String headline, List<String> skills,
            List<String> experienceTitles, List<String> reasons, List<String> matchedItemIds, List<String> unverifiedItemIds,
            CandidateRequest supportRequest, CandidateApplication application,
            String recommendationSource, int matchPercent, List<String> matchedKeywords, int keywordCount,
            List<ExperienceEvidence> citedExperiences, Integer relatedProjectCount) {}
    public record Recommendations(ConsultationDtos.Result job,List<Developer> developers,int eligibleCandidateCount,int consideredCandidateCount,boolean coverageLimited) {}
}
