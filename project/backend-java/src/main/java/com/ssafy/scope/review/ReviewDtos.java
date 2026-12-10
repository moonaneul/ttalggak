package com.ssafy.scope.review;
import java.time.OffsetDateTime;import java.util.List;
import jakarta.validation.constraints.*;
public final class ReviewDtos {
    private ReviewDtos() {}
    public record Start(@NotNull @Min(0) Long expectedVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String postingRevisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String applicationRevisionId,@NotNull @AssertTrue Boolean allowAiUse,@NotBlank @Size(max=40) String consentVersion) {}
    public record Ask(@NotNull @Min(0) Long expectedApplicationVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String postingRevisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String applicationRevisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String itemId,@NotBlank @Size(max=4000) String question,@Pattern(regexp="[1-9][0-9]{0,18}") String aiRunId) {}
    public record ReplyInput(@NotNull @Min(0) Long expectedVersion,@NotNull @Min(0) Long expectedApplicationVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String postingRevisionId,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String applicationRevisionId,@NotBlank @Size(max=4000) String answer,@NotBlank @Size(max=4000) String proposedTerm,@NotNull @Min(0) @Max(999999999999999L) Long additionalAmountWon,@NotNull @Min(0) Integer additionalDays) {}
    public record Cancel(@NotNull @Min(0) Long expectedVersion) {}
    public record Reply(String replyId,int replyNo,String answeredBy,String answer,String proposedTerm,long additionalAmountWon,int additionalDays,OffsetDateTime createdAt) {}
    public record Thread(String threadId,String applicationId,String postingRevisionId,String applicationRevisionId,String itemId,String askedBy,String question,String sourceAiRunId,String status,long rowVersion,long currentApplicationVersion,boolean basisCurrent,int replyCount,Reply latestReply) {}
    public record Detail(Thread thread,List<Reply> replies,Integer nextReplyCursor) {}
    public record Page(List<Thread> items,String nextCursor) {}
}
