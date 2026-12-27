package com.ssafy.scope.agreement;
import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.agreement.SettlementDtos.*;

@RestController @Profile("db") @RequestMapping("/api/v1")
public class SettlementController {
    private final SettlementService service;
    public SettlementController(SettlementService service){this.service=service;}
    @PostMapping("/workspaces/{workspaceId}/settlement")
    public ResponseEntity<ApiResponse<View>> create(@PathVariable long workspaceId,@Valid @RequestBody Create in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var v=service.create(workspaceId,in,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/settlements/"+v.settlementId()).body(ApiResponse.of(v,r));}
    @GetMapping("/workspaces/{workspaceId}/settlement")
    public ApiResponse<View> forSpace(@PathVariable long workspaceId,HttpServletRequest r){return ApiResponse.of(service.forSpace(workspaceId),r);}
    @GetMapping("/settlements/{settlementId}")
    public ApiResponse<View> get(@PathVariable long settlementId,HttpServletRequest r){return ApiResponse.of(service.get(settlementId),r);}
    @PostMapping("/settlements/{settlementId}/payments")
    public ResponseEntity<ApiResponse<View>> payment(@PathVariable long settlementId,@Valid @RequestBody Payment in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ResponseEntity.status(201).body(ApiResponse.of(service.recordPayment(settlementId,in,key),r));}
    @PostMapping("/payment-records/{paymentId}/receipt")
    public ApiResponse<View> receipt(@PathVariable long paymentId,@Valid @RequestBody Receipt in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.receipt(paymentId,in,key),r);}
    @PostMapping("/settlements/{settlementId}/complete")
    public ApiResponse<View> settle(@PathVariable long settlementId,@Valid @RequestBody Finish in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.completeSettlement(settlementId,in,key),r);}
    @PostMapping("/workspaces/{workspaceId}/completion")
    public ApiResponse<Completion> complete(@PathVariable long workspaceId,@Valid @RequestBody Finish in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.completeProject(workspaceId,in,key),r);}
    @GetMapping("/workspaces/{workspaceId}/completion")
    public ApiResponse<Completion> summary(@PathVariable long workspaceId,HttpServletRequest r){return ApiResponse.of(service.completion(workspaceId),r);}
}
