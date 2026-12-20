package com.ssafy.scope.agreement;
import java.time.*;import java.util.List;import org.apache.ibatis.annotations.*;import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface ChangeMapper {
 record Request(long id,long workspaceId,long baseRevisionId,long requesterId,String kind,String status,String description,LocalDate desiredBy,long rowVersion,Long originInspectionId) {}
 String REQUEST="SELECT id,workspace_id,base_revision_id,requester_id,kind,status,description,desired_by,row_version,origin_inspection_id FROM work_requests ";
 @Select(REQUEST+"WHERE id=#{id}") Request request(long id);
 @Select(REQUEST+"WHERE id=#{id} FOR UPDATE") Request lockRequest(long id);
 @Select(REQUEST+"WHERE workspace_id=#{space} AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}") List<Request> requests(@Param("space")long space,@Param("cursor")Long cursor,@Param("limit")int limit);
 @Insert("INSERT INTO work_requests(created_at,workspace_id,base_revision_id,requester_id,kind,status,description,desired_by,row_version) VALUES(UTC_TIMESTAMP(6),#{space},#{base},#{actor},'UNKNOWN','WAITING',#{text},#{date},1)") void create(@Param("space")long space,@Param("base")long base,@Param("actor")long actor,@Param("text")String text,@Param("date")LocalDate date);
 @Update("UPDATE work_requests SET description=#{text},desired_by=#{date},row_version=row_version+1 WHERE id=#{id} AND row_version=#{version} AND status IN ('WAITING','DISCUSSING')") int edit(@Param("id")long id,@Param("version")long version,@Param("text")String text,@Param("date")LocalDate date);
 @Update("""
     UPDATE work_requests SET status='CANCELED',row_version=row_version+1 WHERE id=#{id} AND row_version=#{version}
       AND (status IN ('WAITING','DISCUSSING') OR (kind='CORRECTION' AND origin_inspection_id IS NULL
            AND base_revision_id<>(SELECT current_revision_id FROM workspaces WHERE id=work_requests.workspace_id)
            AND (status='AWAITING_CHECK' OR (status='IN_PROGRESS'
                 AND NOT EXISTS (SELECT 1 FROM proposals p WHERE p.work_request_id=work_requests.id AND p.status='APPROVED')))))
     """) int cancel(@Param("id")long id,@Param("version")long version);
 @Update("""
     UPDATE work_requests SET kind=#{kind},row_version=row_version+1
      WHERE id=#{id} AND row_version=#{version} AND origin_inspection_id IS NULL AND status IN ('WAITING','DISCUSSING')
     """)
 int classify(@Param("id")long id,@Param("version")long version,@Param("kind")String kind);
 @Update("""
     UPDATE work_requests SET status=#{next},row_version=row_version+1,
          completed_at=CASE WHEN #{next}='DONE' THEN UTC_TIMESTAMP(6) ELSE NULL END
      WHERE id=#{id} AND row_version=#{version} AND status=#{previous} AND kind='CORRECTION' AND origin_inspection_id IS NULL
     """)
 int correction(@Param("id")long id,@Param("version")long version,@Param("previous")String previous,@Param("next")String next);
 record Event(long id,long actorId,String eventType,LocalDateTime createdAt,String detailsJson) {}
 @Select("""
     SELECT id,actor_id,event_type,created_at,details_json FROM audit_events
      WHERE workspace_id=#{space} AND target_kind='WORK_REQUEST' AND target_id=#{request}
        AND event_type IN ('CLASSIFIED','START_WORK','SUBMIT_RESULT','CONFIRM','REQUEST_REWORK') AND (#{cursor} IS NULL OR id<#{cursor})
      ORDER BY id DESC LIMIT #{limit}
     """)
 List<Event> events(@Param("space")long space,@Param("request")long request,@Param("cursor")Long cursor,@Param("limit")int limit);
 @Insert("""
     INSERT INTO audit_events(created_at,actor_id,workspace_id,event_key,event_type,target_kind,target_id,details_json,request_id)
     VALUES(UTC_TIMESTAMP(6),#{actor},#{space},#{event},#{type},'WORK_REQUEST',#{request},#{detail},#{event})
     """)
 void event(@Param("actor")long actor,@Param("space")long space,@Param("event")String event,@Param("type")String type,
            @Param("request")long request,@Param("detail")String detail);
 @Update("UPDATE work_requests SET status='DISCUSSING' WHERE id=#{id} AND status IN ('WAITING','DISCUSSING')") int discussing(long id);
 @Update("UPDATE work_requests SET status='IN_PROGRESS',kind=#{kind},row_version=row_version+1 WHERE id=#{id} AND row_version=#{version} AND status='DISCUSSING'") int accepted(@Param("id")long id,@Param("version")long version,@Param("kind")String kind);
 @Select("SELECT requirement_id FROM request_targets WHERE work_request_id=#{id} ORDER BY requirement_id") List<Long> targets(long id);
 @Delete("DELETE FROM request_targets WHERE work_request_id=#{id}") void clearTargets(long id);
 @Insert("INSERT INTO request_targets(created_at,workspace_id,work_request_id,requirement_id) VALUES(UTC_TIMESTAMP(6),#{space},#{request},#{requirement})") void target(@Param("space")long space,@Param("request")long request,@Param("requirement")long requirement);
 @Select("SELECT LAST_INSERT_ID()") long lastId();
 @Select("SELECT kind FROM proposals WHERE id=#{id}") String proposalKind(long id);
 record Proposal(long id,long workspaceId,long candidateRevisionId,long baseRevisionId,long workRequestId,long proposerId,long responderId,String status,String snapshotHash,Long guardEpoch,LocalDateTime expiresAt) {}
 String PROPOSAL="SELECT id,workspace_id,candidate_revision_id,base_revision_id,work_request_id,proposer_id,responder_id,status,snapshot_hash,guard_epoch,expires_at FROM proposals WHERE kind='CHANGE' ";
 @Select(PROPOSAL+"AND id=#{id}") Proposal proposal(long id);
 @Select(PROPOSAL+"AND id=#{id} FOR UPDATE") Proposal lockProposal(long id);
 @Select(PROPOSAL+"AND work_request_id=#{request} ORDER BY id DESC LIMIT 1") Proposal latestProposal(long request);
 @Select("SELECT id FROM proposals WHERE workspace_id=#{space} AND kind IN ('INITIAL','CHANGE') AND (kind='INITIAL' OR snapshot_hash IS NOT NULL OR proposer_id=#{actor}) AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}") List<Long> proposals(@Param("space")long space,@Param("actor")long actor,@Param("cursor")Long cursor,@Param("limit")int limit);
 @Insert("INSERT INTO proposals(created_at,workspace_id,kind,proposer_id,responder_id,candidate_revision_id,base_revision_id,work_request_id,status) VALUES(UTC_TIMESTAMP(6),#{space},'CHANGE',#{proposer},#{responder},#{revision},#{base},#{request},'DRAFT')") void proposalCreate(@Param("space")long space,@Param("revision")long revision,@Param("base")long base,@Param("request")long request,@Param("proposer")long proposer,@Param("responder")long responder);
 @Insert("INSERT INTO agreement_revisions(created_at,workspace_id,revision_no,status,base_revision_id,total_amount,duration_days,tax_type,start_mode,start_date,delivery_due_date,review_days,recheck_days,review_start_rule,explicit_review_date,terms_json,snapshot_hash,row_version) SELECT UTC_TIMESTAMP(6),workspace_id,#{number},'DRAFT',id,#{amount},#{days},tax_type,start_mode,start_date,delivery_due_date,review_days,recheck_days,review_start_rule,explicit_review_date,#{terms},snapshot_hash,1 FROM agreement_revisions WHERE id=#{base} AND workspace_id=#{space} AND status='CONFIRMED'") int candidate(@Param("space")long space,@Param("number")int number,@Param("base")long base,@Param("amount")long amount,@Param("days")int days,@Param("terms")String terms);
 @Update("UPDATE agreement_revisions SET status='CONFIRMED',version_no=#{number},confirmed_at=UTC_TIMESTAMP(6) WHERE id=#{id} AND workspace_id=#{space} AND status='FROZEN' AND snapshot_hash=#{hash}") int confirm(@Param("id")long id,@Param("space")long space,@Param("number")int number,@Param("hash")String hash);
 @Update("UPDATE workspaces SET current_revision_id=#{revision},current_delivery_id=NULL,review_deadline_at=NULL,state_epoch=state_epoch+1 WHERE id=#{space} AND current_revision_id=#{base} AND phase='DEVELOPING' AND state_epoch=#{epoch}") int apply(@Param("space")long space,@Param("base")long base,@Param("revision")long revision,@Param("epoch")long epoch);
 @Update("UPDATE workspaces SET state_epoch=state_epoch+1 WHERE id=#{space} AND phase='DEVELOPING' AND state_epoch=#{epoch}") int advance(@Param("space")long space,@Param("epoch")long epoch);
 @Update("UPDATE proposals SET status='STALE',decided_at=UTC_TIMESTAMP(6) WHERE workspace_id=#{space} AND kind='CHANGE' AND status='PENDING'") int staleSpace(long space);
 @Update("UPDATE proposals SET status='STALE',decided_at=UTC_TIMESTAMP(6) WHERE work_request_id=#{request} AND kind='CHANGE' AND status='PENDING'") int staleRequest(long request);
 @Update("UPDATE ai_runs SET status='STALE',error_code='CHANGE_BASIS_CHANGED',completed_at=UTC_TIMESTAMP(6) WHERE kind='CHANGE' AND workspace_id=#{space} AND status IN ('PENDING','RUNNING','SUCCEEDED')") int staleAiSpace(long space);
 @Update("UPDATE ai_runs SET status='STALE',error_code='CHANGE_BASIS_CHANGED',completed_at=UTC_TIMESTAMP(6) WHERE kind='CHANGE' AND work_request_id=#{request} AND status IN ('PENDING','RUNNING','SUCCEEDED')") int staleAiRequest(long request);
 @Select("SELECT COUNT(*) FROM work_requests WHERE id=#{id} AND origin_inspection_id IS NOT NULL") int inspectionCorrection(long id);
 @Update("UPDATE ai_runs SET status='STALE',error_code='REVIEW_BASIS_CHANGED',completed_at=UTC_TIMESTAMP(6) WHERE workspace_id=#{space} AND kind='REVIEW_GUIDE' AND status IN ('PENDING','RUNNING','SUCCEEDED')") int staleReview(long space);
 @Update("UPDATE inspections SET status='STALE',row_version=row_version+1 WHERE workspace_id=#{space} AND status='OPEN'") int staleInspections(long space);
}
