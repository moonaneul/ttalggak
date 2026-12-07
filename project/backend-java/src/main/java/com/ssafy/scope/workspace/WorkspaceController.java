package com.ssafy.scope.workspace;
import com.ssafy.scope.auth.AccessPolicy;
import com.ssafy.scope.common.*;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;
@RestController @Profile("db")
public class WorkspaceController {
 public record View(String workspaceId,String phase,String mySide,String currentRevisionId,String currentDeliveryId,long stateEpoch){}
 private final AccessPolicy access;
 public WorkspaceController(AccessPolicy access){this.access=access;}
 @GetMapping("/api/v1/workspaces/{workspaceId}") public ApiResponse<View> get(@PathVariable String workspaceId,HttpServletRequest r){
  long id;try{id=Long.parseLong(workspaceId);if(id<1)throw new NumberFormatException();}catch(NumberFormatException e){throw ApiException.hidden();}
  var x=access.requireWorkspace(id,null);return ApiResponse.of(new View(Long.toString(x.id()),x.phase(),x.side(),x.currentRevisionId()==null?null:x.currentRevisionId().toString(),x.currentDeliveryId()==null?null:x.currentDeliveryId().toString(),x.stateEpoch()),r);
 }
}
