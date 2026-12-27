package com.ssafy.scope.agreement;
import com.ssafy.scope.common.ApiResponse;import jakarta.servlet.http.HttpServletRequest;import jakarta.validation.Valid;import org.springframework.context.annotation.Profile;import org.springframework.http.*;import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.agreement.DirectInvitationDtos.*;
@RestController @Profile("db") @RequestMapping("/api/v1")
public class DirectInvitationController {
 private final DirectInvitationService service;public DirectInvitationController(DirectInvitationService service){this.service=service;}
 @PostMapping("/drafts/{draftId}/direct-invitations") public ResponseEntity<ApiResponse<Invitation>> invite(@PathVariable long draftId,@Valid @RequestBody Invite in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var value=service.invite(draftId,in,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/invitations/"+value.invitationId()).body(ApiResponse.of(value,r));}
 @GetMapping("/invitations/{id}") public ApiResponse<Invitation> get(@PathVariable long id,HttpServletRequest r){return ApiResponse.of(service.get(id),r);}
 @GetMapping("/members/me/invitations") public ApiResponse<Page> list(@RequestParam(defaultValue="RECEIVED")String box,@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(service.list(box,cursor,limit),r);}
 @PostMapping("/invitations/{id}/accept") public ApiResponse<Invitation> accept(@PathVariable long id,@Valid @RequestBody Decision in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.decide(id,in,"ACCEPTED",key),r);}
 @PostMapping("/invitations/{id}/decline") public ApiResponse<Invitation> decline(@PathVariable long id,@Valid @RequestBody Decision in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.decide(id,in,"DECLINED",key),r);}
 @PostMapping("/invitations/{id}/cancel") public ApiResponse<Invitation> cancel(@PathVariable long id,@Valid @RequestBody Decision in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.decide(id,in,"CANCELED",key),r);}
 @PutMapping("/workspaces/{workspaceId}/direct-contract-draft") public ApiResponse<ContractDraftDtos.Draft> save(@PathVariable long workspaceId,@Valid @RequestBody Save in,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.save(workspaceId,in,key),r);}
}
