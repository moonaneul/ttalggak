package com.ssafy.scope.workspace;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface WorkspaceMapper {
 record Row(long id,String phase,Long currentRevisionId,Long currentDeliveryId,long stateEpoch,String side){}
 @Select("SELECT w.id,w.phase,w.current_revision_id,w.current_delivery_id,w.state_epoch,m.side FROM workspaces w JOIN workspace_members m ON m.workspace_id=w.id WHERE w.id=#{workspaceId} AND m.member_id=#{memberId}") Row findForMember(@Param("workspaceId")long workspaceId,@Param("memberId")long memberId);
}
