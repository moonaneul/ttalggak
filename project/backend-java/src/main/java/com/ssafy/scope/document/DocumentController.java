package com.ssafy.scope.document;

import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.ApiResponse;
import org.springframework.web.multipart.MultipartHttpServletRequest;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import java.nio.charset.StandardCharsets;
import org.springframework.context.annotation.Profile;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@Profile("db")
@RequestMapping("/api/v1")
public class DocumentController {
    public record ShareInput(@NotNull Boolean shareEnabled, @NotNull Boolean aiAllowed) {}
    private final DocumentService service;

    public DocumentController(DocumentService service) {
        this.service = service;
    }

    @PostMapping(value = "/drafts/{draftId}/documents", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<DocumentService.View> uploadDraft(
            @PathVariable long draftId, @RequestPart("file") MultipartFile file,
            @RequestParam(defaultValue = "false") boolean ownerAiAllowed,
            @RequestHeader(value = "Idempotency-Key", required = false) String key, MultipartHttpServletRequest request) {
        requireSingleFile(request);
        return ApiResponse.of(service.uploadToDraft(draftId, file, ownerAiAllowed, key), request);
    }

    @GetMapping("/drafts/{draftId}/documents")
    public ApiResponse<DocumentService.Page> draftPage(
            @PathVariable long draftId, @RequestParam(required = false) Long cursor,
            @RequestParam(defaultValue = "20") int limit, HttpServletRequest request) {
        return ApiResponse.of(service.draftPage(draftId, cursor, limit), request);
    }

    @PostMapping(value = "/workspaces/{workspaceId}/documents", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<DocumentService.View> uploadWorkspace(
            @PathVariable long workspaceId, @RequestPart("file") MultipartFile file,
            @RequestParam(defaultValue = "false") boolean ownerAiAllowed,
            @RequestHeader(value = "Idempotency-Key", required = false) String key, MultipartHttpServletRequest request) {
        requireSingleFile(request);
        return ApiResponse.of(service.uploadToWorkspace(workspaceId, file, ownerAiAllowed, key), request);
    }

    @GetMapping("/workspaces/{workspaceId}/documents")
    public ApiResponse<DocumentService.Page> workspacePage(
            @PathVariable long workspaceId, @RequestParam(required = false) Long cursor,
            @RequestParam(defaultValue = "20") int limit, HttpServletRequest request) {
        return ApiResponse.of(service.workspacePage(workspaceId, cursor, limit), request);
    }

    static void requireSingleFile(MultipartHttpServletRequest request) {
        var files = request.getMultiFileMap();
        if (files.size() != 1 || !files.containsKey("file") || files.get("file").size() != 1) {
            throw new ApiException(400, "VALIDATION_FAILED", "파일은 한 번에 하나씩 첨부해 주세요.");
        }
    }

    @PutMapping("/documents/{documentId}/grants/{workspaceId}")
    public ApiResponse<DocumentService.View> share(
            @PathVariable long documentId, @PathVariable long workspaceId,
            @Valid @RequestBody ShareInput input, HttpServletRequest request) {
        return ApiResponse.of(service.setGrant(documentId, workspaceId, input.shareEnabled(), input.aiAllowed()), request);
    }

    @GetMapping("/documents/{documentId}/content")
    public ResponseEntity<byte[]> content(@PathVariable long documentId) {
        var file = service.content(documentId);
        var disposition = ContentDisposition.attachment().filename(file.name(), StandardCharsets.UTF_8).build();
        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType(file.mime()))
            .contentLength(file.bytes().length)
            .cacheControl(CacheControl.noStore().cachePrivate())
            .header(HttpHeaders.CONTENT_DISPOSITION, disposition.toString())
            .header("X-Content-Type-Options", "nosniff")
            .header("Content-Security-Policy", "sandbox; default-src 'none'")
            .body(file.bytes());
    }
}
