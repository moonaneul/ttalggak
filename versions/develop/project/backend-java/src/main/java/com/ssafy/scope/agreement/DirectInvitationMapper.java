package com.ssafy.scope.agreement;
import java.time.LocalDateTime;import java.util.List;
import org.apache.ibatis.annotations.*;import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface DirectInvitationMapper {
 record Row(long id,long senderId,long recipientId,long draftId,String status,LocalDateTime expiresAt,long draftVersion,String snapshotJson,String snapshotHash,Long workspaceId,LocalDateTime dbNow,String senderSide,String entryMode) {}
 String SELECT="SELECT i.id,i.sender_id,i.recipient_id,i.draft_id,i.status,i.expires_at,b.draft_version,b.snapshot_json,b.snapshot_hash,w.id AS workspace_id,UTC_TIMESTAMP(6) AS db_now,i.sender_side,i.entry_mode FROM invitations i JOIN direct_invitation_bases b ON b.invitation_id=i.id LEFT JOIN workspaces w ON w.source_invitation_id=i.id ";
 @Select(SELECT+"WHERE i.id=#{id} AND i.kind='DIRECT'") Row find(long id);
 @Select(SELECT+"WHERE i.id=#{id} AND i.kind='DIRECT' FOR UPDATE") Row lock(long id);
 @Select(SELECT+"WHERE i.kind='DIRECT' AND ((#{box}='SENT' AND i.sender_id=#{actor}) OR (#{box}='RECEIVED' AND i.recipient_id=#{actor})) AND (#{cursor} IS NULL OR i.id<#{cursor}) ORDER BY i.id DESC LIMIT #{limit}") List<Row> list(@Param("actor")long actor,@Param("box")String box,@Param("cursor")Long cursor,@Param("limit")int limit);
 @Select("SELECT UTC_TIMESTAMP(6)") LocalDateTime now();
 @Update("UPDATE invitations SET status='EXPIRED',responded_at=UTC_TIMESTAMP(6) WHERE kind='DIRECT' AND status='PENDING' AND expires_at<=UTC_TIMESTAMP(6)") int expire();
 @Update("UPDATE invitations i JOIN project_drafts d ON d.id=i.draft_id JOIN direct_invitation_bases b ON b.invitation_id=i.id SET i.status='CANCELED',i.responded_at=UTC_TIMESTAMP(6) WHERE i.kind='DIRECT' AND i.status='PENDING' AND i.draft_id=#{draft} AND (d.row_version<>b.draft_version OR d.archived_at IS NOT NULL OR EXISTS(SELECT 1 FROM postings p WHERE p.draft_id=i.draft_id))") int cancelStale(long draft);
 @Select("SELECT COUNT(*) FROM invitations i WHERE i.draft_id=#{draft} AND i.kind='DIRECT' AND i.status IN ('PENDING','ACCEPTED') AND NOT EXISTS (SELECT 1 FROM workspaces w WHERE w.source_invitation_id=i.id AND w.phase='NEGOTIATION_CLOSED')") int active(long draft);
 @Insert("INSERT INTO invitations(created_at,kind,sender_id,recipient_id,draft_id,sender_side,status,expires_at,entry_mode) VALUES(UTC_TIMESTAMP(6),'DIRECT',#{sender},#{recipient},#{draft},'CLIENT','PENDING',#{expires},'NEW_AGREEMENT')") void insert(@Param("sender")long sender,@Param("recipient")long recipient,@Param("draft")long draft,@Param("expires")LocalDateTime expires);
 @Select("SELECT LAST_INSERT_ID()") long lastId();
 @Insert("INSERT INTO direct_invitation_bases(invitation_id,draft_version,snapshot_json,snapshot_hash) VALUES(#{id},#{version},#{snapshot},#{hash})") void basis(@Param("id")long id,@Param("version")long version,@Param("snapshot")String snapshot,@Param("hash")String hash);
 @Update("UPDATE invitations SET status=#{decision},responded_at=UTC_TIMESTAMP(6) WHERE id=#{id} AND kind='DIRECT' AND status='PENDING' AND expires_at>UTC_TIMESTAMP(6)") int decide(@Param("id")long id,@Param("decision")String decision);
 @Insert("INSERT INTO workspaces(created_at,source_invitation_id,entry_mode,phase,state_epoch) VALUES(UTC_TIMESTAMP(6),#{invitation},'NEW_AGREEMENT','NEGOTIATING',1)") void workspace(long invitation);
 @Insert("INSERT INTO audit_events(created_at,actor_id,workspace_id,event_key,event_type,target_kind,target_id,details_json,request_id) VALUES(UTC_TIMESTAMP(6),#{actor},#{space},#{event},'DIRECT_INVITATION_ACCEPTED','INVITATION',#{invitation},#{details},#{event})") void auditAcceptance(@Param("actor")long actor,@Param("space")long space,@Param("event")String event,@Param("invitation")long invitation,@Param("details")String details);
}
