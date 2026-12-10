package com.ssafy.scope.consultation;
import com.ssafy.scope.common.*;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.consultation.ConsultationDtos.*;
@RestController @Profile("db") @RequestMapping("/api/v1")
public class ConsultationController {
    private final ConsultationTransactions service;private final ConsultationPolicy policy;private final ConsultationChanges changes;private final com.ssafy.scope.matching.AiRunResults results;
    public ConsultationController(ConsultationTransactions service,ConsultationPolicy policy,ConsultationChanges changes,com.ssafy.scope.matching.AiRunResults results){this.service=service;this.policy=policy;this.changes=changes;this.results=results;}
    @GetMapping("/ai-consultation-policy") public ApiResponse<ConsultationPolicy.View> policy(HttpServletRequest r){return ApiResponse.of(policy.view(),r);}
    @PostMapping("/drafts/{draftId}/consultations") public ResponseEntity<ApiResponse<Job>> start(@PathVariable long draftId,@Valid @RequestBody Start input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var job=service.start(draftId,input,key);return ResponseEntity.accepted().header(HttpHeaders.LOCATION,"/api/v1/ai-runs/"+job.aiRunId()).body(ApiResponse.of(job,r));}
    @GetMapping("/drafts/{draftId}/consultations") public ApiResponse<Page> history(@PathVariable long draftId,@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(service.list(draftId,cursor,limit),r);}
    @GetMapping("/ai-runs/{aiRunId}") public ApiResponse<Result> result(@PathVariable long aiRunId,HttpServletRequest r){return ApiResponse.of(results.get(aiRunId),r);}
    @DeleteMapping("/ai-runs/{aiRunId}/consent") public ApiResponse<Revoked> revoke(@PathVariable long aiRunId,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(results.revoke(aiRunId,key),r);}
    @PostMapping("/drafts/{draftId}/consultation-answers") public ApiResponse<com.ssafy.scope.draft.DraftDtos.DraftView> answer(@PathVariable long draftId,@Valid @RequestBody Answers input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(changes.answer(draftId,input,key),r);}
    @PostMapping("/drafts/{draftId}/consultation-results/apply") public ApiResponse<com.ssafy.scope.draft.DraftService.AppliedDraft> apply(@PathVariable long draftId,@Valid @RequestBody Apply input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(changes.apply(draftId,input,key),r);}
}
