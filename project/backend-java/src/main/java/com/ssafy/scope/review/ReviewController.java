package com.ssafy.scope.review;
import com.ssafy.scope.common.ApiResponse;import com.ssafy.scope.consultation.*;
import jakarta.servlet.http.HttpServletRequest;import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;import org.springframework.http.*;import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.review.ReviewDtos.*;
@RestController @Profile("db") @RequestMapping("/api/v1")
public class ReviewController {
    private final ComparisonService analyses;private final ClarificationService questions;private final ComparisonPolicy policy;
    public ReviewController(ComparisonService analyses,ClarificationService questions,ComparisonPolicy policy){this.analyses=analyses;this.questions=questions;this.policy=policy;}
    @GetMapping("/ai-comparison-policy") public ApiResponse<ConsultationPolicy.View> policy(HttpServletRequest r){return ApiResponse.of(policy.view(),r);}
    @PostMapping("/applications/{applicationId}/analyses") public ResponseEntity<ApiResponse<ConsultationDtos.Job>> start(@PathVariable long applicationId,@Valid @RequestBody Start input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var job=analyses.start(applicationId,input,key);return ResponseEntity.accepted().header(HttpHeaders.LOCATION,"/api/v1/ai-runs/"+job.aiRunId()).body(ApiResponse.of(job,r));}
    @GetMapping("/applications/{applicationId}/analyses") public ApiResponse<ComparisonService.Analysis> analysis(@PathVariable long applicationId,HttpServletRequest r){return ApiResponse.of(analyses.latest(applicationId),r);}
    @PostMapping("/applications/{applicationId}/clarifications") public ResponseEntity<ApiResponse<Detail>> ask(@PathVariable long applicationId,@Valid @RequestBody Ask input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var detail=questions.ask(applicationId,input,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/clarifications/"+detail.thread().threadId()).body(ApiResponse.of(detail,r));}
    @GetMapping("/applications/{applicationId}/clarifications") public ApiResponse<Page> list(@PathVariable long applicationId,@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(questions.list(applicationId,cursor,limit),r);}
    @GetMapping({"/clarifications/{threadId}","/clarifications/{threadId}/replies"}) public ApiResponse<Detail> get(@PathVariable long threadId,@RequestParam(required=false)Integer cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(questions.get(threadId,cursor,limit),r);}
    @PostMapping("/clarifications/{threadId}/replies") public ResponseEntity<ApiResponse<Detail>> reply(@PathVariable long threadId,@Valid @RequestBody ReplyInput input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ResponseEntity.status(201).body(ApiResponse.of(questions.reply(threadId,input,key),r));}
    @PostMapping("/clarifications/{threadId}/cancel") public ApiResponse<Detail> cancel(@PathVariable long threadId,@Valid @RequestBody Cancel input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(questions.cancel(threadId,input,key),r);}
}
