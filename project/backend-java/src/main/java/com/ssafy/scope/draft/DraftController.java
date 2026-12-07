package com.ssafy.scope.draft;

import com.ssafy.scope.common.*;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.draft.DraftDtos.*;

@RestController @Profile("db") @RequestMapping("/api/v1/drafts")
public class DraftController {
    private final DraftService service;
    public DraftController(DraftService service){this.service=service;}
    @PostMapping public ApiResponse<DraftView> create(@Valid @RequestBody SaveDraft input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.create(input,key),r);}
    @GetMapping public ApiResponse<DraftPage> list(@RequestParam(defaultValue="false")boolean includeArchived,@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(service.list(includeArchived,cursor,limit),r);}
    @GetMapping("/{draftId}") public ApiResponse<DraftView> get(@PathVariable long draftId,HttpServletRequest r){return ApiResponse.of(service.get(draftId),r);}
    @PatchMapping("/{draftId}") public ApiResponse<DraftView> update(@PathVariable long draftId,@Valid @RequestBody SaveDraft input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.update(draftId,input,key),r);}
    @DeleteMapping("/{draftId}") public ApiResponse<Archived> archive(@PathVariable long draftId,@RequestHeader(value="If-Match",required=false)String version,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.archive(draftId,VersionGuard.ifMatch(version),key),r);}
    @PostMapping("/{draftId}/items") public ApiResponse<DraftView> add(@PathVariable long draftId,@Valid @RequestBody ItemCommand input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.addItem(draftId,input,key),r);}
    @PatchMapping("/{draftId}/items/{itemId}") public ApiResponse<DraftView> edit(@PathVariable long draftId,@PathVariable String itemId,@Valid @RequestBody ItemCommand input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.updateItem(draftId,itemId,input,key),r);}
    @DeleteMapping("/{draftId}/items/{itemId}") public ApiResponse<DraftView> remove(@PathVariable long draftId,@PathVariable String itemId,@RequestHeader(value="If-Match",required=false)String version,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){return ApiResponse.of(service.deleteItem(draftId,itemId,VersionGuard.ifMatch(version),key),r);}
}
