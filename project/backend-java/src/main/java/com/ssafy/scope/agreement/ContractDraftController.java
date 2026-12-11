package com.ssafy.scope.agreement;
import com.ssafy.scope.common.ApiResponse;import jakarta.servlet.http.HttpServletRequest;import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;import org.springframework.http.*;import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.agreement.ContractDraftDtos.*;
@RestController @Profile("db") @RequestMapping("/api/v1")
public class ContractDraftController {
 private final ContractDraftService service;public ContractDraftController(ContractDraftService service){this.service=service;}
 @PostMapping("/postings/{postingId}/selection-offers") public ResponseEntity<ApiResponse<Offer>> offer(@PathVariable long postingId,@Valid @RequestBody OfferInput input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var x=service.offer(postingId,input,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/selection-offers/"+x.offerId()).body(ApiResponse.of(x,r));}
 @GetMapping("/applications/{applicationId}/latest-selection-offer")
 public ApiResponse<Offer> latestOffer(@PathVariable long applicationId,HttpServletRequest request) {
     return ApiResponse.of(service.latestOffer(applicationId),request);
 }
 @GetMapping("/selection-offers/{offerId}") public ApiResponse<Offer> getOffer(@PathVariable long offerId,HttpServletRequest r){return ApiResponse.of(service.getOffer(offerId),r);}
 @PostMapping("/selection-offers/{offerId}/accept") public ApiResponse<Offer> accept(@PathVariable long offerId,@Valid @RequestBody Accept input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.accept(offerId,input,key),r);}
 @PostMapping("/selection-offers/{offerId}/decline") public ApiResponse<Offer> decline(@PathVariable long offerId,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.decide(offerId,"DECLINED",key),r);}
 @PostMapping("/selection-offers/{offerId}/cancel") public ApiResponse<Offer> cancel(@PathVariable long offerId,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.decide(offerId,"CANCELED",key),r);}
 @PostMapping("/workspaces/{workspaceId}/revisions") public ResponseEntity<ApiResponse<Draft>> create(@PathVariable long workspaceId,@Valid @RequestBody Create input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var x=service.create(workspaceId,input,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/workspaces/"+workspaceId+"/revisions/"+x.revisionId()).body(ApiResponse.of(x,r));}
 @GetMapping("/workspaces/{workspaceId}/revisions/latest-initial")
 public ApiResponse<Draft> latestInitial(@PathVariable long workspaceId,HttpServletRequest r){
  return ApiResponse.of(service.latestInitial(workspaceId),r);
 }
 @GetMapping("/workspaces/{workspaceId}/revisions/{revisionId}") public ApiResponse<Draft> get(@PathVariable long workspaceId,@PathVariable long revisionId,HttpServletRequest r){return ApiResponse.of(service.get(workspaceId,revisionId),r);}
 @PostMapping("/workspaces/{workspaceId}/clarification-applications") public ApiResponse<Draft> apply(@PathVariable long workspaceId,@Valid @RequestBody Apply input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.apply(workspaceId,input,key),r);}
}
