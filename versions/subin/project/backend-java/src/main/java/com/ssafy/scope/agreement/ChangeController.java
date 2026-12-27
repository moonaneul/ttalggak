package com.ssafy.scope.agreement;
import com.ssafy.scope.common.ApiResponse;import com.ssafy.scope.consultation.*;import jakarta.servlet.http.HttpServletRequest;import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;import org.springframework.http.*;import org.springframework.web.bind.annotation.*;import static com.ssafy.scope.agreement.ChangeDtos.*;
@RestController @Profile("db") @RequestMapping("/api/v1")
public class ChangeController {
 private final ChangeService requests;private final ChangeAnalysisService analyses;private final ChangePolicy policy;
 public ChangeController(ChangeService requests,ChangeAnalysisService analyses,ChangePolicy policy){this.requests=requests;this.analyses=analyses;this.policy=policy;}
 @PostMapping("/workspaces/{workspaceId}/work-requests") public ResponseEntity<ApiResponse<WorkRequest>> create(@PathVariable long workspaceId,@Valid @RequestBody RequestInput input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var x=requests.create(workspaceId,input,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/work-requests/"+x.workRequestId()).body(ApiResponse.of(x,r));}
 @GetMapping("/workspaces/{workspaceId}/work-requests") public ApiResponse<RequestPage> list(@PathVariable long workspaceId,@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(requests.list(workspaceId,cursor,limit),r);}
 @GetMapping("/work-requests/{requestId}") public ApiResponse<WorkRequest> get(@PathVariable long requestId,HttpServletRequest r){return ApiResponse.of(requests.get(requestId),r);}
 @PatchMapping("/work-requests/{requestId}") public ApiResponse<WorkRequest> edit(@PathVariable long requestId,@Valid @RequestBody EditRequest input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(requests.edit(requestId,input,key),r);}
 @PostMapping("/work-requests/{requestId}/cancel") public ApiResponse<WorkRequest> cancel(@PathVariable long requestId,@Valid @RequestBody Cancel input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(requests.cancel(requestId,input,key),r);}
 @PatchMapping("/work-requests/{requestId}/classification")
 public ApiResponse<WorkRequest> classify(@PathVariable long requestId, @Valid @RequestBody Classification input,
         @RequestHeader(value="Idempotency-Key",required=false) String key, HttpServletRequest request) {
     return ApiResponse.of(requests.classify(requestId,input,key),request);
 }
 @GetMapping("/work-requests/{requestId}/events")
 public ApiResponse<RequestEvents> events(@PathVariable long requestId, @RequestParam(required=false) Long cursor,
         @RequestParam(defaultValue="20") int limit, HttpServletRequest request) {
     return ApiResponse.of(requests.events(requestId,cursor,limit),request);
 }
 @PostMapping("/work-requests/{requestId}/events")
 public ApiResponse<WorkRequest> correction(@PathVariable long requestId, @Valid @RequestBody CorrectionCommand input,
         @RequestHeader(value="Idempotency-Key",required=false) String key, HttpServletRequest request) {
     return ApiResponse.of(requests.correction(requestId,input,key),request);
 }
 @GetMapping("/ai-change-policy") public ApiResponse<ConsultationPolicy.View> policy(HttpServletRequest r){return ApiResponse.of(policy.view(),r);}
 @PostMapping("/work-requests/{requestId}/analyses") public ResponseEntity<ApiResponse<ConsultationDtos.Job>> analyze(@PathVariable long requestId,@Valid @RequestBody AnalysisStart input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var x=analyses.start(requestId,input,key);return ResponseEntity.accepted().header(HttpHeaders.LOCATION,"/api/v1/ai-runs/"+x.aiRunId()).body(ApiResponse.of(x,r));}
 @GetMapping("/work-requests/{requestId}/analyses") public ApiResponse<Analysis> analysis(@PathVariable long requestId,HttpServletRequest r){return ApiResponse.of(analyses.latest(requestId),r);}
 @PostMapping("/work-requests/{requestId}/change-drafts") public ResponseEntity<ApiResponse<AgreementDtos.View>> draft(@PathVariable long requestId,@Valid @RequestBody DraftInput input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var x=requests.draft(requestId,input,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/proposals/"+x.proposalId()).body(ApiResponse.of(x,r));}
}
