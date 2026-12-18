package com.ssafy.scope.agreement;
import java.time.OffsetDateTime;import java.util.List;import jakarta.validation.Valid;import jakarta.validation.constraints.*;import tools.jackson.databind.JsonNode;
public final class DirectInvitationDtos {
 private DirectInvitationDtos(){}
 public record Invite(@NotBlank @Size(max=100)String developerLoginId,@NotNull @Min(1)Long expectedDraftVersion,@NotBlank @Pattern(regexp="[a-f0-9]{64}")String scopeHash,OffsetDateTime expiresAt){}
 public record Decision(@NotBlank @Pattern(regexp="[a-f0-9]{64}")String snapshotHash){}
 public record Invitation(String invitationId,String kind,String senderId,String recipientId,String draftId,Long draftVersion,String status,OffsetDateTime expiresAt,String snapshotHash,boolean basisCurrent,String workspaceId,Long stateEpoch,JsonNode draftSnapshot,String senderSide,String senderNickname,String entryMode){}
 public record Page(List<Invitation> items,String nextCursor){}
 public record Item(@NotBlank @Size(max=120)String draftItemId,@NotBlank @Size(max=2000)String text,@NotNull ContractDraftDtos.Scope scopeType){}
 public record Save(@NotNull @Min(1)Long expectedEpoch,@Min(0)Long expectedDraftVersion,@NotNull @Min(1) @Max(999999999999999L)Long amountWon,@NotNull @Min(1) @Max(36500)Integer durationDays,@NotNull @Size(min=1,max=50)List<@NotNull @Valid Item> items){}
}
