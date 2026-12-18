package com.ssafy.scope.matching;
import com.ssafy.scope.common.ApiResponse;import com.ssafy.scope.consultation.*;
import jakarta.servlet.http.HttpServletRequest;import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;import org.springframework.http.*;import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.matching.MatchingDtos.*;
@RestController @Profile("db") @RequestMapping("/api/v1")
public class MatchingController {
    private final MatchingService matching;private final RecommendationService recommendations;private final RecommendationPolicy policy;
    public MatchingController(MatchingService matching,RecommendationService recommendations,RecommendationPolicy policy){this.matching=matching;this.recommendations=recommendations;this.policy=policy;}
    @GetMapping("/ai-recommendation-policy") public ApiResponse<ConsultationPolicy.View> policy(HttpServletRequest r){return ApiResponse.of(policy.view(),r);}
    @PostMapping("/postings/{postingId}/recommendations") public ResponseEntity<ApiResponse<ConsultationDtos.Job>> recommend(@PathVariable long postingId,@Valid @RequestBody RecommendationStart input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var job=recommendations.start(postingId,input,key);return ResponseEntity.accepted().header(HttpHeaders.LOCATION,"/api/v1/ai-runs/"+job.aiRunId()).body(ApiResponse.of(job,r));}
    @GetMapping("/postings/{postingId}/recommendations") public ApiResponse<Recommendations> recommendations(@PathVariable long postingId,HttpServletRequest r){return ApiResponse.of(recommendations.recommendations(postingId),r);}
    @PostMapping("/postings/{postingId}/support-invitations") public ResponseEntity<ApiResponse<Invitation>> invite(@PathVariable long postingId,@Valid @RequestBody Invite input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var value=matching.invite(postingId,input,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/support-invitations/"+value.invitationId()).body(ApiResponse.of(value,r));}
    @GetMapping("/support-invitations/{id}")
    public ResponseEntity<ApiResponse<Invitation>> invitation(@PathVariable long id, HttpServletRequest r) {
        var detail = matching.getInvitation(id);
        return ResponseEntity.ok().cacheControl(CacheControl.noStore())
                .header("Invitation-Created-At", detail.createdAt().toString())
                .body(ApiResponse.of(detail.invitation(), r));
    }
    @PatchMapping("/support-invitations/{id}") public ApiResponse<Invitation> adjust(@PathVariable long id,@Valid @RequestBody Adjust input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(matching.adjust(id,input,key),r);}
    @PostMapping("/support-invitations/{id}/decline") public ApiResponse<Invitation> decline(@PathVariable long id,@Valid @RequestBody Decision input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(matching.decide(id,input,key,false),r);}
    @PostMapping("/support-invitations/{id}/cancel") public ApiResponse<Invitation> cancel(@PathVariable long id,@Valid @RequestBody Decision input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(matching.decide(id,input,key,true),r);}
    @GetMapping("/members/me/support-invitations")
    public ApiResponse<InvitationPage> invitations(@RequestParam(defaultValue="RECEIVED") String box,
            @RequestParam(required=false) Long postingId, @RequestParam(required=false) Long cursor,
            @RequestParam(defaultValue="20") int limit, HttpServletRequest r) {
        return ApiResponse.of(matching.invitations(box, postingId, cursor, limit), r);
    }
    @PostMapping("/postings/{postingId}/applications") public ResponseEntity<ApiResponse<Application>> submit(@PathVariable long postingId,@Valid @RequestBody ApplicationSubmit input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var value=matching.submit(postingId,input,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/applications/"+value.applicationId()).body(ApiResponse.of(value,r));}
    @GetMapping("/postings/{postingId}/applications") public ApiResponse<ApplicationPage> applications(@PathVariable long postingId,@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(matching.received(postingId,cursor,limit),r);}
    @GetMapping("/applications/{id}") public ApiResponse<Application> application(@PathVariable long id,HttpServletRequest r){return ApiResponse.of(matching.getApplication(id),r);}
    @GetMapping("/members/me/applications") public ApiResponse<ApplicationPage> mine(@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(matching.mine(cursor,limit),r);}
}
