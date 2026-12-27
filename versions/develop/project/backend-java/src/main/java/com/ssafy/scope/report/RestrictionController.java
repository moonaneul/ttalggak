package com.ssafy.scope.report;

import com.ssafy.scope.common.ApiResponse;
import com.ssafy.scope.common.ConcurrentCommandRetry;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("db")
@RequestMapping("/api/v1/admin/restrictions")
class RestrictionController {
    private final RestrictionService service;
    private final ConcurrentCommandRetry retry;

    RestrictionController(RestrictionService service, ConcurrentCommandRetry retry) {
        this.service = service;
        this.retry = retry;
    }

    @GetMapping
    ApiResponse<RestrictionService.Target> lookup(@RequestParam(required = false) RestrictionService.Kind targetKind,
            @RequestParam(required = false) String targetId, HttpServletRequest request) {
        return ApiResponse.of(service.lookup(targetKind, targetId), request);
    }

    @PostMapping
    ApiResponse<RestrictionService.Result> change(@Valid @RequestBody RestrictionService.Change input,
            @RequestHeader(value = "Idempotency-Key", required = false) String key, HttpServletRequest request) {
        return ApiResponse.of(retry.run(() -> service.change(input, key)), request);
    }
}
