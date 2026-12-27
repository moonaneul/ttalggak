package com.ssafy.scope.agreement;

import com.ssafy.scope.common.ApiResponse;
import com.ssafy.scope.common.ApiException;
import tools.jackson.databind.JsonNode;
import com.ssafy.scope.common.RequestIdFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("db")
@RequestMapping("/api/v1/workspaces")
public class NegotiationController {
    private final NegotiationService service;

    public NegotiationController(NegotiationService service) {
        this.service = service;
    }

    public record CloseInput(@NotNull JsonNode reason, @Min(0) Long expectedEpoch) {}

    @PostMapping("/{workspaceId}/negotiation-close")
    public ApiResponse<NegotiationService.Result> close(
            @PathVariable long workspaceId, @Valid @RequestBody CloseInput input,
            @RequestHeader(value="Idempotency-Key", required=false) String key, HttpServletRequest request) {
        if (!input.reason().isString() || input.reason().asString().isBlank() || input.reason().asString().length() > 500)
            throw new ApiException(400, "VALIDATION_FAILED", "종료 사유를 1~500자로 입력해 주세요.");
        var command = new NegotiationService.Command(input.reason().asString(), input.expectedEpoch());
        return ApiResponse.of(service.close(workspaceId, command, key, RequestIdFilter.id(request)), request);
    }
}
