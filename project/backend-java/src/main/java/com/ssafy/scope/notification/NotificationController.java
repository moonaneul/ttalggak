package com.ssafy.scope.notification;

import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("db")
@RequestMapping("/api/v1/notifications")
public class NotificationController {
    private final NotificationService service;

    public NotificationController(NotificationService service) {
        this.service = service;
    }

    @GetMapping(params = "countOnly=true")
    public ApiResponse<NotificationService.Unread> unread(HttpServletRequest request) {
        return ApiResponse.of(service.unread(), request);
    }

    @GetMapping
    public ApiResponse<NotificationService.Page> list(@RequestParam(required=false) Long cursor,
            @RequestParam(defaultValue="20") int limit, HttpServletRequest request) {
        return ApiResponse.of(service.list(cursor, limit), request);
    }

    @PostMapping("/{id}/read")
    public ApiResponse<NotificationService.Read> read(@PathVariable long id, HttpServletRequest request) {
        return ApiResponse.of(service.read(id), request);
    }

    @PostMapping("/read")
    public ApiResponse<NotificationService.Read> readMany(@Valid @RequestBody NotificationService.BatchRead batch,
            HttpServletRequest request) {
        return ApiResponse.of(service.readMany(batch), request);
    }
}
