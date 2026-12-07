package com.ssafy.scope.consultation;
import jakarta.validation.constraints.*;
import jakarta.validation.Valid;
import com.ssafy.scope.draft.DraftDtos;
import java.util.List;
import tools.jackson.databind.JsonNode;
public final class ConsultationDtos {
    private ConsultationDtos() {}
    public record Start(@NotNull @Min(0) Long expectedVersion,@NotNull @AssertTrue Boolean allowAiUse,@NotBlank @Size(max=40) String consentVersion) {}
    public record Answer(@NotBlank @Size(max=120) String questionId,@NotBlank @Size(max=2000) String answerText) {}
    public record Answers(@NotNull @Min(0) Long expectedDraftVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String aiRunId,@NotNull @Size(min=1,max=50) List<@NotNull @Valid Answer> answers) {}
    public record Selection(@NotBlank @Size(max=120) String itemId,@NotNull DraftDtos.Audience audience) {}
    public record Apply(@NotNull @Min(0) Long expectedDraftVersion,@NotBlank @Pattern(regexp="[1-9][0-9]{0,18}") String aiRunId,@NotNull @Size(min=1,max=50) List<@NotNull @Valid Selection> selectedItems) {}
    public record Job(String aiRunId,String task,String status,String schemaVersion) {}
    public record Failure(String code,String message,boolean retryable) {}
    public record Result(String aiRunId,String task,String status,String schemaVersion,JsonNode result,Failure error) {}
    public record Page(List<Job> items,String nextCursor) {}
    public record Revoked(String aiRunId,boolean consentRevoked,String status) {}
}
