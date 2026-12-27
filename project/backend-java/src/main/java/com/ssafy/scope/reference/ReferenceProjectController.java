package com.ssafy.scope.reference;

import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("db")
@RequestMapping("/api/v1/reference-projects")
class ReferenceProjectController {
    private final ReferenceProjectService service;

    ReferenceProjectController(ReferenceProjectService service) {
        this.service = service;
    }

    @GetMapping
    public ApiResponse<ReferenceProjectService.Page> search(@RequestParam(required = false) String q,
            @RequestParam(required = false) Long cursor, @RequestParam(defaultValue = "20") int limit,
            HttpServletRequest request) {
        return ApiResponse.of(service.search(q, cursor, limit), request);
    }

    @GetMapping("/{referenceProjectId}")
    public ApiResponse<ReferenceProjectService.Item> get(@PathVariable String referenceProjectId,
            HttpServletRequest request) {
        return ApiResponse.of(service.get(referenceProjectId), request);
    }
}
