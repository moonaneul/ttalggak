package com.ssafy.scope.agreement;
import com.ssafy.scope.common.ConcurrentCommandRetry;
import com.ssafy.scope.common.ApiResponse;import jakarta.servlet.http.HttpServletRequest;import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;import org.springframework.http.*;import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.agreement.AgreementDtos.*;
@RestController @Profile("db") @RequestMapping("/api/v1")
public class AgreementController {
 private final AgreementService service;
 private final ProposalFlowRouter flows;
 private final ConcurrentCommandRetry retry;
 public AgreementController(AgreementService service, ProposalFlowRouter flows, ConcurrentCommandRetry retry) {
     this.service=service;
     this.flows=flows;
     this.retry=retry;
 }
 @PatchMapping("/workspaces/{workspaceId}/revisions/{revisionId}") public ApiResponse<ContractDraftDtos.Draft> supplement(@PathVariable long workspaceId,@PathVariable long revisionId,@Valid @RequestBody Supplement input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.supplement(workspaceId,revisionId,input,key),r);}
 @PostMapping("/workspaces/{workspaceId}/revisions/{revisionId}/copy") public ResponseEntity<ApiResponse<ContractDraftDtos.Draft>> copy(@PathVariable long workspaceId,@PathVariable long revisionId,@Valid @RequestBody ContractDraftDtos.Create input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var x=service.copy(workspaceId,revisionId,input,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/workspaces/"+workspaceId+"/revisions/"+x.revisionId()).body(ApiResponse.of(x,r));}
 @PostMapping("/workspaces/{workspaceId}/proposals") public ResponseEntity<ApiResponse<View>> create(@PathVariable long workspaceId,@Valid @RequestBody CreateProposal input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var x=service.create(workspaceId,input,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/proposals/"+x.proposalId()).body(ApiResponse.of(x,r));}
 @GetMapping("/workspaces/{workspaceId}/proposals") public ApiResponse<Page> list(@PathVariable long workspaceId,@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(flows.list(workspaceId,cursor,limit),r);}
 @GetMapping("/proposals/{proposalId}") public ApiResponse<View> get(@PathVariable long proposalId,HttpServletRequest r){return ApiResponse.of(flows.get(proposalId),r);}
 @PostMapping("/proposals/{proposalId}/submit") public ApiResponse<View> submit(@PathVariable long proposalId,@Valid @RequestBody Submit input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(flows.submit(proposalId,input,key),r);}
 @PostMapping("/proposals/{proposalId}/accept")
 public ApiResponse<View> accept(@PathVariable long proposalId,@Valid @RequestBody Decision input,
         @RequestHeader(value="Idempotency-Key",required=false) String key,HttpServletRequest r) {
     return ApiResponse.of(retry.run(() -> flows.decide(proposalId,input,"ACCEPT",key)),r);
 }
 @PostMapping("/proposals/{proposalId}/reject") public ApiResponse<View> reject(@PathVariable long proposalId,@Valid @RequestBody NonAcceptance input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(flows.decide(proposalId,input.asDecision(),"REJECT",key),r);}
 @PostMapping("/proposals/{proposalId}/withdraw") public ApiResponse<View> withdraw(@PathVariable long proposalId,@Valid @RequestBody NonAcceptance input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(flows.decide(proposalId,input.asDecision(),"WITHDRAW",key),r);}
 @GetMapping("/workspaces/{workspaceId}/versions")
 public ApiResponse<Versions> versions(@PathVariable long workspaceId,
         @RequestParam(required=false) Long cursor, @RequestParam(defaultValue="20") int limit,
         HttpServletRequest request) {
     return ApiResponse.of(service.versions(workspaceId,cursor,limit),request);
 }

 @GetMapping("/workspaces/{workspaceId}/agreement")
 public ApiResponse<Confirmed> confirmed(@PathVariable long workspaceId,
         @RequestParam(required=false) Integer versionNo, HttpServletRequest request) {
     return ApiResponse.of(versionNo==null ? service.confirmed(workspaceId)
             : service.version(workspaceId,versionNo),request);
 }
}
