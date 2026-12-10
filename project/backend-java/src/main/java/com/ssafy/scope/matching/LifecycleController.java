package com.ssafy.scope.matching;
import com.ssafy.scope.common.ApiResponse;import com.ssafy.scope.posting.PostingDtos;
import jakarta.servlet.http.HttpServletRequest;import jakarta.validation.Valid;import org.springframework.context.annotation.Profile;import org.springframework.http.*;import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.matching.LifecycleDtos.*;
@RestController @Profile("db") @RequestMapping("/api/v1")
public class LifecycleController {
 private final LifecycleService service;public LifecycleController(LifecycleService service){this.service=service;}
 @PostMapping("/postings/{postingId}/revisions") public ResponseEntity<ApiResponse<PostingDtos.Detail>> revise(@PathVariable long postingId,@Valid @RequestBody RevisePosting in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ResponseEntity.status(201).body(ApiResponse.of(service.revisePosting(postingId,in,key),r));}
 @PostMapping("/postings/{postingId}/cancel") public ApiResponse<PostingDtos.Detail> cancel(@PathVariable long postingId,@Valid @RequestBody PostingProof in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.cancelPosting(postingId,in,key),r);}
 @PostMapping("/postings/{postingId}/reopen") public ApiResponse<PostingDtos.Detail> reopen(@PathVariable long postingId,@Valid @RequestBody ReopenPosting in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.reopenPosting(postingId,in,key),r);}
 @GetMapping("/postings/{postingId}/revisions") public ApiResponse<PostingHistory> postingHistory(@PathVariable long postingId,@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(service.postingHistory(postingId,cursor,limit),r);}
 @PostMapping("/applications/{applicationId}/revisions") public ResponseEntity<ApiResponse<MatchingDtos.Application>> reviseApplication(@PathVariable long applicationId,@Valid @RequestBody ReviseApplication in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ResponseEntity.status(201).body(ApiResponse.of(service.reviseApplication(applicationId,in,key),r));}
 @PostMapping("/applications/{applicationId}/withdraw") public ApiResponse<MatchingDtos.Application> withdraw(@PathVariable long applicationId,@Valid @RequestBody WithdrawApplication in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.withdrawApplication(applicationId,in,key),r);}
 @GetMapping("/applications/{applicationId}/revisions") public ApiResponse<ApplicationHistory> applicationHistory(@PathVariable long applicationId,@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(service.applicationHistory(applicationId,cursor,limit),r);}
}
