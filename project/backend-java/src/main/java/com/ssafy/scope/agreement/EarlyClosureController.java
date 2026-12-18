package com.ssafy.scope.agreement;

import com.ssafy.scope.common.ApiResponse;
import com.ssafy.scope.common.ConcurrentCommandRetry;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("db")
@RequestMapping("/api/v1/workspaces/{workspaceId}/early-closure")
class EarlyClosureController {
    private final EarlyClosureService service;
    private final ConcurrentCommandRetry retry;

    EarlyClosureController(EarlyClosureService service, ConcurrentCommandRetry retry) {
        this.service = service;
        this.retry = retry;
    }

    @GetMapping
    ApiResponse<EarlyClosureService.State> state(@PathVariable long workspaceId,
            @RequestParam(required = false) Long proposalId, HttpServletRequest request) {
        return ApiResponse.of(retry.run(() -> service.state(workspaceId, proposalId)), request);
    }

    @PostMapping
    ApiResponse<EarlyClosureService.Offer> propose(@PathVariable long workspaceId,
            @Valid @RequestBody EarlyClosureService.Propose body,
            @RequestHeader(value = "Idempotency-Key", required = false) String key, HttpServletRequest request) {
        return ApiResponse.of(retry.run(() -> service.propose(workspaceId, body, key)), request);
    }

    @PostMapping("/{proposalId}/decision")
    ApiResponse<EarlyClosureService.Offer> respond(@PathVariable long workspaceId, @PathVariable long proposalId,
            @Valid @RequestBody EarlyClosureService.Respond body,
            @RequestHeader(value = "Idempotency-Key", required = false) String key, HttpServletRequest request) {
        return ApiResponse.of(retry.run(() -> service.respond(workspaceId, proposalId, body, key)), request);
    }
}
