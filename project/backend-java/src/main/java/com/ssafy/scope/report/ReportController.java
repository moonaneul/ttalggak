package com.ssafy.scope.report;

import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("db")
@RequestMapping("/api/v1")
class ReportController {
    private final ReportService service;

    ReportController(ReportService service) {
        this.service = service;
    }

    @PostMapping("/reports")
    @ResponseStatus(HttpStatus.CREATED)
    ApiResponse<ReportService.Receipt> receive(@Valid @RequestBody ReportService.Submit input,
            @RequestHeader(value = "Idempotency-Key", required = false) String key, HttpServletRequest request) {
        return ApiResponse.of(service.receive(input, key), request);
    }

    @GetMapping("/admin/reports")
    ApiResponse<ReportService.Page> page(@RequestParam(required = false) ReportService.Status status,
            @RequestParam(required = false) ReportService.Kind targetKind,
            @RequestParam(required = false) Long cursor, @RequestParam(defaultValue = "20") int limit,
            HttpServletRequest request) {
        return ApiResponse.of(service.page(status, targetKind, cursor, limit), request);
    }

    @PostMapping("/admin/reports/{reportId}/resolve")
    ApiResponse<ReportService.Receipt> resolve(@PathVariable long reportId, @Valid @RequestBody ReportService.Decision input,
            @RequestHeader(value = "Idempotency-Key", required = false) String key, HttpServletRequest request) {
        return ApiResponse.of(service.resolve(reportId, input, key), request);
    }
}
