package com.ssafy.scope.notification;

import com.ssafy.scope.auth.*;
import com.ssafy.scope.common.*;
import jakarta.servlet.http.HttpServletRequest;
import java.util.List;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController @Profile("db") @RequestMapping("/api/v1/notifications")
public class NotificationController {
    public record View(String id,String eventKey,String targetKind,String targetId,java.time.OffsetDateTime createdAt,java.time.OffsetDateTime readAt) {}
    public record Page(List<View> items,String nextCursor) {}
    public record Read(boolean read) {}
    private final NotificationMapper rows;
    public NotificationController(NotificationMapper rows){this.rows=rows;}
    @GetMapping public ApiResponse<Page> list(@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){
        if(limit<1||limit>50||(cursor!=null&&cursor<1))throw new ApiException(400,"VALIDATION_FAILED","올바른 알림 조회 범위를 입력해 주세요.");
        var found=rows.list(SessionActor.current().memberId(),cursor,limit+1);
        var items=found.stream().limit(limit).map(x->new View(Long.toString(x.id()),x.eventKey(),x.targetKind(),x.targetId()==null?null:Long.toString(x.targetId()),x.createdAt().atOffset(java.time.ZoneOffset.UTC),x.readAt()==null?null:x.readAt().atOffset(java.time.ZoneOffset.UTC))).toList();
        return ApiResponse.of(new Page(items,found.size()>limit?items.getLast().id():null),r);
    }
    @PostMapping("/{id}/read") public ApiResponse<Read> read(@PathVariable long id,HttpServletRequest r){
        if(rows.read(SessionActor.current().memberId(),id)!=1)throw ApiException.hidden();
        return ApiResponse.of(new Read(true),r);
    }
}
