package com.ssafy.scope.agreement;
import java.time.LocalDateTime;import java.util.List;import org.apache.ibatis.annotations.*;import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface DeliveryMapper {
 record Row(long id,long workspaceId,long revisionId,long submittedBy,int deliveryNo,String status,String releaseRef,String notes,Long previousDeliveryId,long evidenceEpoch,String basisHash,LocalDateTime submittedAt,LocalDateTime accessConfirmedAt) {}
 String SELECT="SELECT id,workspace_id,revision_id,submitted_by,delivery_no,status,release_ref,notes,previous_delivery_id,evidence_epoch,basis_hash,submitted_at,access_confirmed_at FROM deliveries ";
 @Select(SELECT+"WHERE id=#{id}") Row find(long id);
 @Select(SELECT+"WHERE id=#{id} FOR UPDATE") Row lock(long id);
 @Select(SELECT+"WHERE workspace_id=#{space} ORDER BY delivery_no DESC LIMIT 1") Row latest(long space);
 @Select(SELECT+"WHERE workspace_id=#{space} AND (#{includeDrafts}=TRUE OR status<>'DRAFT') AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}") List<Row> list(@Param("space")long space,@Param("cursor")Long cursor,@Param("limit")int limit,@Param("includeDrafts")boolean includeDrafts);
 @Select("SELECT current_delivery_id FROM workspaces WHERE id=#{space}") Long current(long space);
 @Insert("INSERT INTO deliveries(created_at,workspace_id,revision_id,submitted_by,delivery_no,kind,status,release_ref,notes,previous_delivery_id,evidence_epoch) VALUES(UTC_TIMESTAMP(6),#{space},#{revision},#{actor},#{number},'FINAL','DRAFT',#{release},#{notes},#{previous},0)") void create(@Param("space")long space,@Param("revision")long revision,@Param("actor")long actor,@Param("number")int number,@Param("release")String release,@Param("notes")String notes,@Param("previous")Long previous);
 @Select("SELECT LAST_INSERT_ID()") long lastId();
 @Update("UPDATE deliveries SET basis_hash=#{hash} WHERE id=#{id} AND status='DRAFT'") int hash(@Param("id")long id,@Param("hash")String hash);
 @Update("UPDATE deliveries SET status='SUBMITTED',submitted_at=UTC_TIMESTAMP(6) WHERE id=#{id} AND status='DRAFT' AND basis_hash=#{hash}") int submit(@Param("id")long id,@Param("hash")String hash);
 @Update("UPDATE deliveries SET access_confirmed_at=UTC_TIMESTAMP(6) WHERE id=#{id} AND status='SUBMITTED' AND access_confirmed_at IS NULL") int confirmAccess(long id);
 @Update("UPDATE deliveries SET review_requested_at=UTC_TIMESTAMP(6) WHERE id=#{id} AND status='SUBMITTED'") int requestedReview(long id);
 @Update("UPDATE deliveries SET evidence_epoch=evidence_epoch+1 WHERE id=#{id} AND status='SUBMITTED'") int evidence(long id);
 @Insert("INSERT INTO delivery_artifacts(created_at,workspace_id,delivery_id,kind,label,url) VALUES(UTC_TIMESTAMP(6),#{space},#{delivery},'LINK',#{label},#{url})") void artifact(@Param("space")long space,@Param("delivery")long delivery,@Param("label")String label,@Param("url")String url);
 record Artifact(long id,String label,String url) {}
 @Select("SELECT id,label,url FROM delivery_artifacts WHERE delivery_id=#{delivery} ORDER BY id") List<Artifact> artifacts(long delivery);
 @Insert("INSERT INTO developer_checks(created_at,workspace_id,revision_id,delivery_id,criterion_id,result,evidence) VALUES(UTC_TIMESTAMP(6),#{space},#{revision},#{delivery},#{criterion},#{result},#{evidence})") void check(@Param("space")long space,@Param("revision")long revision,@Param("delivery")long delivery,@Param("criterion")long criterion,@Param("result")String result,@Param("evidence")String evidence);
 record Check(long id,long criterionId,String result,String evidence) {}
 @Select("SELECT id,criterion_id,result,evidence FROM developer_checks WHERE delivery_id=#{delivery} ORDER BY criterion_id") List<Check> checks(long delivery);
 @Select("""
   SELECT JSON_EXTRACT(details_json,'$.checkDetails') FROM audit_events
   WHERE workspace_id=#{space} AND actor_id=#{actor} AND target_kind='DELIVERY'
     AND target_id=#{delivery} AND event_type='DELIVERY_DRAFT_CREATED'
   """)
 String checkDetails(@Param("space")long space,@Param("actor")long actor,@Param("delivery")long delivery);
 record Correction(long id,long criterionId,long workRequestId,long previousDeliveryId,long originInspectionId,int observedSequence,String observedProblem,String correctionText,String verificationText,Long artifactId) {}
 @Select("SELECT c.id,c.criterion_id,c.work_request_id,c.previous_delivery_id,c.origin_inspection_id,w.origin_observed_sequence AS observed_sequence,r.actual_result AS observed_problem,c.correction_text,c.verification_text,c.artifact_id FROM delivery_corrections c JOIN work_requests w ON w.id=c.work_request_id JOIN inspection_results r ON r.inspection_id=c.origin_inspection_id AND r.criterion_id=c.criterion_id AND r.sequence_no=w.origin_observed_sequence WHERE c.delivery_id=#{delivery} ORDER BY c.criterion_id") List<Correction> corrections(long delivery);
 @Insert("INSERT INTO delivery_corrections(workspace_id,revision_id,delivery_id,previous_delivery_id,origin_inspection_id,criterion_id,work_request_id,correction_text,verification_text,artifact_id) VALUES(#{space},#{revision},#{delivery},#{previous},#{inspection},#{criterion},#{request},#{text},#{verification},#{artifact})") void correction(@Param("space")long space,@Param("revision")long revision,@Param("delivery")long delivery,@Param("previous")long previous,@Param("inspection")long inspection,@Param("criterion")long criterion,@Param("request")long request,@Param("text")String text,@Param("verification")String verification,@Param("artifact")Long artifact);
 record Fix(long id,long baseRevisionId,long originInspectionId,long originCriterionId,int originObservedSequence,String status) {}
 @Select("SELECT id,base_revision_id,origin_inspection_id,origin_criterion_id,origin_observed_sequence,status FROM work_requests WHERE origin_inspection_id=#{inspection} ORDER BY origin_criterion_id") List<Fix> fixes(long inspection);
 @Select("SELECT w.id,w.base_revision_id,w.origin_inspection_id,w.origin_criterion_id,w.origin_observed_sequence,w.status FROM work_requests w JOIN delivery_corrections c ON c.work_request_id=w.id WHERE c.delivery_id=#{delivery} ORDER BY w.origin_criterion_id") List<Fix> carriedFixes(long delivery);
 @Insert("INSERT INTO work_requests(created_at,workspace_id,base_revision_id,requester_id,kind,status,description,origin_inspection_id,origin_delivery_id,origin_criterion_id,origin_observed_sequence,row_version) VALUES(UTC_TIMESTAMP(6),#{space},#{revision},#{owner},'CORRECTION','WAITING',#{text},#{inspection},#{delivery},#{criterion},#{sequence},1)") void fix(@Param("space")long space,@Param("revision")long revision,@Param("owner")long owner,@Param("text")String text,@Param("inspection")long inspection,@Param("delivery")long delivery,@Param("criterion")long criterion,@Param("sequence")int sequence);
 @Update("UPDATE work_requests SET status='AWAITING_CHECK',row_version=row_version+1 WHERE origin_inspection_id=#{inspection} AND kind='CORRECTION' AND status='WAITING'") int awaiting(long inspection);
 @Update("UPDATE work_requests SET status='DONE',completed_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE origin_inspection_id=#{inspection} AND kind='CORRECTION' AND status='AWAITING_CHECK'") int doneFixes(long inspection);
 @Update("UPDATE workspaces SET state_epoch=state_epoch+1 WHERE id=#{space} AND state_epoch=#{epoch} AND phase='DEVELOPING'") int advance(@Param("space")long space,@Param("epoch")long epoch);
 @Update("UPDATE workspaces SET current_delivery_id=#{delivery},review_deadline_at=NULL,state_epoch=state_epoch+1 WHERE id=#{space} AND state_epoch=#{epoch} AND phase='DEVELOPING' AND current_revision_id=#{revision}") int activate(@Param("space")long space,@Param("revision")long revision,@Param("delivery")long delivery,@Param("epoch")long epoch);
 @Update("UPDATE workspaces SET phase=#{phase},review_deadline_at=#{deadline},state_epoch=state_epoch+1 WHERE id=#{space} AND state_epoch=#{epoch} AND current_revision_id=#{revision} AND current_delivery_id=#{delivery}") int phase(@Param("space")long space,@Param("revision")long revision,@Param("delivery")long delivery,@Param("epoch")long epoch,@Param("phase")String phase,@Param("deadline")LocalDateTime deadline);
 @Select("SELECT review_deadline_at FROM workspaces WHERE id=#{space}") LocalDateTime deadline(long space);
 @Update("UPDATE ai_runs SET status='STALE',error_code='REVIEW_BASIS_CHANGED',completed_at=UTC_TIMESTAMP(6) WHERE kind='REVIEW_GUIDE' AND workspace_id=#{space} AND status IN ('PENDING','RUNNING','SUCCEEDED')") int invalidate(long space);
 record Inspection(long id,long workspaceId,long revisionId,long deliveryId,long clientId,String status,int attemptNo,long rowVersion) {}
 String INSPECTION="SELECT id,workspace_id,revision_id,delivery_id,client_id,status,attempt_no,row_version FROM inspections ";
 @Select(INSPECTION+"WHERE id=#{id}") Inspection inspection(long id);
 @Select(INSPECTION+"WHERE id=#{id} FOR UPDATE") Inspection lockInspection(long id);
 @Select(INSPECTION+"WHERE delivery_id=#{id} ORDER BY attempt_no DESC LIMIT 1") Inspection forDelivery(long id);
 @Select(INSPECTION+"WHERE workspace_id=#{space} AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}") List<Inspection> inspections(@Param("space")long space,@Param("cursor")Long cursor,@Param("limit")int limit);
 @Select("SELECT COALESCE(MAX(attempt_no),0)+1 FROM inspections WHERE workspace_id=#{space}") int nextAttempt(long space);
 @Insert("INSERT INTO inspections(created_at,workspace_id,revision_id,delivery_id,client_id,status,attempt_no,row_version) VALUES(UTC_TIMESTAMP(6),#{space},#{revision},#{delivery},#{owner},'OPEN',#{attempt},1)") void inspectionCreate(@Param("space")long space,@Param("revision")long revision,@Param("delivery")long delivery,@Param("owner")long owner,@Param("attempt")int attempt);
 @Update("UPDATE inspections SET row_version=row_version+1 WHERE id=#{id} AND status='OPEN' AND row_version=#{version}") int touchInspection(@Param("id")long id,@Param("version")long version);
 @Update("UPDATE inspections SET status=#{status},decided_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE id=#{id} AND status='OPEN' AND row_version=#{version}") int decide(@Param("id")long id,@Param("version")long version,@Param("status")String status);
 record Observation(long id,long criterionId,long observedBy,String result,String actualResult,String evidenceJson,int sequenceNo) {}
 @Select("SELECT r.id,r.criterion_id,r.observed_by,r.result,r.actual_result,r.evidence_json,r.sequence_no FROM inspection_results r WHERE r.inspection_id=#{inspection} AND r.sequence_no=(SELECT MAX(x.sequence_no) FROM inspection_results x WHERE x.inspection_id=r.inspection_id AND x.criterion_id=r.criterion_id) ORDER BY r.criterion_id") List<Observation> observations(long inspection);
 @Insert("INSERT INTO inspection_results(created_at,workspace_id,revision_id,inspection_id,criterion_id,observed_by,result,actual_result,evidence_json,sequence_no,command_id) VALUES(UTC_TIMESTAMP(6),#{space},#{revision},#{inspection},#{criterion},#{owner},#{result},#{actual},#{evidence},#{sequence},#{command})") void observation(@Param("space")long space,@Param("revision")long revision,@Param("inspection")long inspection,@Param("criterion")long criterion,@Param("owner")long owner,@Param("result")String result,@Param("actual")String actual,@Param("evidence")String evidence,@Param("sequence")int sequence,@Param("command")String command);
 record Help(long id,long workspaceId,long revisionId,long deliveryId,long inspectionId,String status,long rowVersion) {}
 String HELP="SELECT id,workspace_id,revision_id,delivery_id,inspection_id,status,row_version FROM inspection_help_requests ";
 @Select(HELP+"WHERE id=#{id}") Help help(long id);
 @Select(HELP+"WHERE id=#{id} FOR UPDATE") Help lockHelp(long id);
 @Select(HELP+"WHERE inspection_id=#{inspection} ORDER BY id") List<Help> helps(long inspection);
 @Insert("INSERT INTO inspection_help_requests(workspace_id,revision_id,delivery_id,inspection_id,requested_by,status,row_version) VALUES(#{space},#{revision},#{delivery},#{inspection},#{owner},'OPEN',1)") void helpCreate(@Param("space")long space,@Param("revision")long revision,@Param("delivery")long delivery,@Param("inspection")long inspection,@Param("owner")long owner);
 record HelpItem(long criterionId,int observedSequence) {}
 @Select("SELECT criterion_id,observed_sequence FROM inspection_help_items WHERE help_request_id=#{id} ORDER BY criterion_id") List<HelpItem> helpItems(long id);
 @Insert("INSERT INTO inspection_help_items(workspace_id,revision_id,help_request_id,criterion_id,observed_sequence) VALUES(#{space},#{revision},#{help},#{criterion},#{sequence})") void helpItem(@Param("space")long space,@Param("revision")long revision,@Param("help")long help,@Param("criterion")long criterion,@Param("sequence")int sequence);
 record HelpResponse(long id,long respondedBy,String instructions,String evidenceText,LocalDateTime createdAt) {}
 @Select("SELECT id,responded_by,instructions,evidence_text,created_at FROM inspection_help_responses WHERE help_request_id=#{help} AND (#{cursor} IS NULL OR id>#{cursor}) ORDER BY id LIMIT #{limit}") List<HelpResponse> responses(@Param("help")long help,@Param("cursor")Long cursor,@Param("limit")int limit);
 @Select("SELECT id,responded_by,instructions,evidence_text,created_at FROM inspection_help_responses WHERE help_request_id=#{help} ORDER BY id DESC LIMIT 1") HelpResponse latestResponse(long help);
 @Insert("INSERT INTO inspection_help_responses(workspace_id,help_request_id,responded_by,instructions,evidence_text) VALUES(#{space},#{help},#{actor},#{instructions},#{evidence})") void response(@Param("space")long space,@Param("help")long help,@Param("actor")long actor,@Param("instructions")String instructions,@Param("evidence")String evidence);
 @Update("UPDATE inspection_help_requests SET status='ANSWERED',row_version=row_version+1 WHERE id=#{id} AND row_version=#{version} AND status IN ('OPEN','ANSWERED')") int answered(@Param("id")long id,@Param("version")long version);
 @Update("UPDATE inspection_help_requests SET status='CLOSED',row_version=row_version+1 WHERE inspection_id=#{inspection} AND status IN ('OPEN','ANSWERED')") int closeHelps(long inspection);
 @Insert("INSERT INTO audit_events(created_at,actor_id,workspace_id,event_key,event_type,target_kind,target_id,details_json,request_id) VALUES(UTC_TIMESTAMP(6),#{actor},#{space},#{event},#{type},'DELIVERY',#{delivery},#{details},#{event})") void audit(@Param("actor")long actor,@Param("space")long space,@Param("event")String event,@Param("type")String type,@Param("delivery")long delivery,@Param("details")String details);
}
