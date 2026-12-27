package com.ssafy.scope.agreement;

import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("db & !prod")
@RequestMapping("/api/v1")
public class FeedbackController {
    private final FeedbackService feedback;

    private final ProfileFeedbackService profiles;

    public FeedbackController(FeedbackService feedback, ProfileFeedbackService profiles) {
        this.profiles = profiles;
        this.feedback = feedback;
    }

    @GetMapping("/workspaces/{workspaceId}/feedback")
    public ApiResponse<FeedbackService.View> get(@PathVariable long workspaceId, HttpServletRequest request) {
        return ApiResponse.of(feedback.get(workspaceId), request);
    }

    @PostMapping("/workspaces/{workspaceId}/feedback")
    public ApiResponse<FeedbackService.View> submit(@PathVariable long workspaceId,
            @Valid @RequestBody FeedbackService.Submit input,
            @RequestHeader(value="Idempotency-Key", required=false) String key, HttpServletRequest request) {
        return ApiResponse.of(feedback.submit(workspaceId, input, key), request);
    }

    @PostMapping("/workspaces/{workspaceId}/feedback/report")
    public ApiResponse<FeedbackService.View> report(@PathVariable long workspaceId,
            @Valid @RequestBody FeedbackService.Report input,
            @RequestHeader(value="Idempotency-Key", required=false) String key, HttpServletRequest request) {
        return ApiResponse.of(feedback.report(workspaceId, input, key), request);
    }

    @GetMapping("/developer-profiles/{memberId}/feedback")
    public ApiResponse<ProfileFeedbackService.Page> profile(@PathVariable long memberId,
            @RequestParam(required=false) Long cursor, @RequestParam(defaultValue="10") int limit,
            HttpServletRequest request) {
        return ApiResponse.of(profiles.page(memberId, cursor, limit), request);
    }

    @PostMapping("/developer-profiles/{memberId}/feedback/{feedbackId}/visibility")
    public ApiResponse<Boolean> visibility(@PathVariable long memberId, @PathVariable long feedbackId,
            @Valid @RequestBody ProfileFeedbackService.Visibility input,
            @RequestHeader(value="Idempotency-Key", required=false) String key, HttpServletRequest request) {
        return ApiResponse.of(profiles.visibility(memberId, feedbackId, input, key), request);
    }

    @PostMapping("/developer-profiles/{memberId}/feedback/{feedbackId}/report")
    public ApiResponse<Boolean> reportPublic(@PathVariable long memberId, @PathVariable long feedbackId,
            @Valid @RequestBody FeedbackService.Report input,
            @RequestHeader(value="Idempotency-Key", required=false) String key, HttpServletRequest request) {
        return ApiResponse.of(profiles.report(memberId, feedbackId, input, key), request);
    }
}
