package com.ssafy.scope.agreement;

import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

/** Dev-only opt-in, read-only preparation. Existing security and draft ACL apply. */
@RestController @Profile("db") @RequestMapping("/api/v1")
@ConditionalOnProperty(prefix="app.contract-intelligence", name="enabled", havingValue="true")
public class ContractIntelligenceController {
    public record Input(@NotNull @PositiveOrZero Long expectedDraftVersion,@NotNull @PositiveOrZero Long expectedEpoch,
                        @NotNull @Pattern(regexp="[a-f0-9]{64}") String expectedSnapshotHash) {}
    private final ContractIntelligencePreviewService service;
    public ContractIntelligenceController(ContractIntelligencePreviewService service){this.service=service;}
    @PostMapping("/workspaces/{workspaceId}/revisions/{revisionId}/contract-intelligence/preview")
    public ResponseEntity<ApiResponse<JsonNode>> preview(@PathVariable long workspaceId,@PathVariable long revisionId,
            @Valid @RequestBody Input input,HttpServletRequest request){
        var result=service.preview(workspaceId,revisionId,input.expectedDraftVersion(),input.expectedEpoch(),input.expectedSnapshotHash());
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(ApiResponse.of(result,request));
    }

    @PostMapping("/workspaces/{workspaceId}/revisions/{revisionId}/contract-intelligence/payment/{action:start|poll}")
    public ResponseEntity<ApiResponse<JsonNode>> payment(@PathVariable long workspaceId,@PathVariable long revisionId,
            @PathVariable String action,@Valid @RequestBody Input input,HttpServletRequest request){
        var result=service.payment(workspaceId,revisionId,input.expectedDraftVersion(),input.expectedEpoch(),
                input.expectedSnapshotHash(),"start".equals(action));
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(ApiResponse.of(result,request));
    }

    @PostMapping("/workspaces/{workspaceId}/revisions/{revisionId}/contract-intelligence/clauses/{topic:IP_TRANSFER|IP_LICENSE|DEFECT|ACCEPTANCE|WORK_SCOPE|WORK_DATES|AMENDMENT|EXIT_TERMS|PRIVACY|CONFIDENTIALITY|DAMAGES|DISPUTE}/{action:start|poll}")
    public ResponseEntity<ApiResponse<JsonNode>> clause(@PathVariable long workspaceId,@PathVariable long revisionId,
            @PathVariable String topic,@PathVariable String action,@Valid @RequestBody Input input,HttpServletRequest request){
        var result=service.clause(workspaceId,revisionId,input.expectedDraftVersion(),input.expectedEpoch(),
                input.expectedSnapshotHash(),topic,"start".equals(action));
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(ApiResponse.of(result,request));
    }
}
