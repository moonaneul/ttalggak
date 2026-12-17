package com.ssafy.scope.workspace;

import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.workspace.DashboardDtos.*;

@RestController @Profile("db") @RequestMapping("/api/v1/members/me")
public class DashboardController {
    private final DashboardService service;
    public DashboardController(DashboardService service){this.service=service;}
    @GetMapping("/workspaces") public ApiResponse<Projects> projects(
        @RequestParam(defaultValue="ALL")String side,@RequestParam(defaultValue="ALL")String phase,
        @RequestParam(defaultValue="EXCLUDE")String archive,@RequestParam(required=false)Long workspaceId,
        @RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r) {
        return ApiResponse.of(service.projects(side, phase, archive, workspaceId, cursor, limit), r);
    }
    @GetMapping("/tasks") public ApiResponse<Tasks> tasks(
        @RequestParam(defaultValue="ALL")String side,@RequestParam(required=false)Long workspaceId,
        @RequestParam(required=false)String cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(service.tasks(side,workspaceId,cursor,limit),r);}
}
