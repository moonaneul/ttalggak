package com.ssafy.scope.agreement;

import java.time.*;
import java.util.List;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper @Profile("db")
public interface SettlementMapper {
    record Row(long id,long workspaceId,long revisionId,long deliveryId,long inspectionId,long agreedTotal,String basisHash,String status,long rowVersion,LocalDateTime completedAt) {}
    String SELECT="SELECT id,workspace_id,revision_id,delivery_id,inspection_id,CAST(agreed_total AS SIGNED) AS agreed_total,basis_hash,status,row_version,completed_at FROM settlements ";
    @Select(SELECT+"WHERE id=#{id}") Row find(long id);
    @Select(SELECT+"WHERE workspace_id=#{space} FOR UPDATE") Row forSpace(long space);
    @Insert("INSERT INTO settlements(workspace_id,revision_id,delivery_id,inspection_id,agreed_total,basis_hash) VALUES(#{space},#{revision},#{delivery},#{inspection},#{total},#{hash})")
    void create(@Param("space")long space,@Param("revision")long revision,@Param("delivery")long delivery,@Param("inspection")long inspection,@Param("total")long total,@Param("hash")String hash);
    @Select("SELECT LAST_INSERT_ID()") long lastId();
    @Update("UPDATE settlements SET row_version=row_version+1 WHERE id=#{id} AND row_version=#{version} AND status='OPEN'") int advance(@Param("id")long id,@Param("version")long version);
    @Update("UPDATE settlements SET status='COMPLETE',completed_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE id=#{id} AND row_version=#{version} AND status='OPEN'") int complete(@Param("id")long id,@Param("version")long version);
    @Update("UPDATE workspaces SET state_epoch=state_epoch+1 WHERE id=#{space} AND state_epoch=#{epoch} AND phase='REVIEW_ACCEPTED'") int advanceSpace(@Param("space")long space,@Param("epoch")long epoch);
    @Update("UPDATE workspaces SET phase='CLOSED_NORMAL',closed_at=UTC_TIMESTAMP(6),state_epoch=state_epoch+1 WHERE id=#{space} AND state_epoch=#{epoch} AND phase='REVIEW_ACCEPTED'") int close(@Param("space")long space,@Param("epoch")long epoch);
    record PaymentRow(long id,long workspaceId,long settlementId,long recordedBy,long amount,LocalDate paidOn,String methodMemo,String status,long rowVersion,Long supersedesRecordId,String agreementHash,LocalDateTime createdAt,Long receiptActorId,String receiptDecision,String receiptReason,LocalDateTime receiptAt,String evidenceUrl) {}
    String PAYMENTS="SELECT p.id,p.workspace_id,p.settlement_id,p.recorded_by,CAST(p.amount AS SIGNED) AS amount,p.paid_on,p.method_memo,p.status,p.row_version,p.supersedes_record_id,p.agreement_hash,p.created_at,e.actor_id AS receipt_actor_id,e.decision AS receipt_decision,e.reason AS receipt_reason,e.created_at AS receipt_at, "+
        "(SELECT JSON_UNQUOTE(JSON_EXTRACT(a.details_json,'$.evidenceUrl')) FROM audit_events a "+
        "WHERE a.workspace_id=p.workspace_id AND a.actor_id=p.recorded_by AND a.target_kind='SETTLEMENT' "+
        "AND a.target_id=p.settlement_id AND a.event_type='PAYMENT_RECORDED' "+
        "AND JSON_UNQUOTE(JSON_EXTRACT(a.details_json,'$.paymentRecordId'))=CAST(p.id AS CHAR) LIMIT 1) AS evidence_url "+
        "FROM payment_records p LEFT JOIN payment_receipt_events e ON e.payment_record_id=p.id ";
    @Select(PAYMENTS+"WHERE p.id=#{id}") PaymentRow payment(long id);
    @Select(PAYMENTS+"WHERE p.settlement_id=#{id} ORDER BY p.id") List<PaymentRow> payments(long id);
    @Insert("INSERT INTO payment_records(workspace_id,settlement_id,recorded_by,amount,paid_on,method_memo,supersedes_record_id,agreement_hash) VALUES(#{space},#{settlement},#{actor},#{amount},#{date},#{memo},#{supersedes},#{hash})")
    void paymentCreate(@Param("space")long space,@Param("settlement")long settlement,@Param("actor")long actor,@Param("amount")long amount,@Param("date")LocalDate date,@Param("memo")String memo,@Param("supersedes")Long supersedes,@Param("hash")String hash);
    @Insert("INSERT INTO payment_receipt_events(workspace_id,payment_record_id,actor_id,decision,reason) VALUES(#{space},#{payment},#{actor},#{decision},#{reason})")
    void receipt(@Param("space")long space,@Param("payment")long payment,@Param("actor")long actor,@Param("decision")String decision,@Param("reason")String reason);
    @Update("UPDATE payment_records SET status=#{status},row_version=row_version+1 WHERE id=#{id} AND row_version=#{version} AND status='PENDING'") int decide(@Param("id")long id,@Param("version")long version,@Param("status")String status);
    record Snapshot(long workspaceId,long revisionId,long deliveryId,long inspectionId,long settlementId,String snapshotHash,String summaryJson,LocalDateTime createdAt) {}
    @Select("SELECT workspace_id,revision_id,delivery_id,inspection_id,settlement_id,snapshot_hash,summary_json,created_at FROM completion_snapshots WHERE workspace_id=#{space}") Snapshot snapshot(long space);
    @Insert("INSERT INTO completion_snapshots(workspace_id,revision_id,delivery_id,inspection_id,settlement_id,snapshot_hash,summary_json,created_by) VALUES(#{space},#{revision},#{delivery},#{inspection},#{settlement},#{hash},#{summary},#{actor})")
    void snapshotCreate(@Param("space")long space,@Param("revision")long revision,@Param("delivery")long delivery,@Param("inspection")long inspection,@Param("settlement")long settlement,@Param("hash")String hash,@Param("summary")String summary,@Param("actor")long actor);
    @Select(ContractDraftMapper.REVISION+"WHERE workspace_id=#{space} AND status='CONFIRMED' ORDER BY revision_no") List<ContractDraftMapper.Revision> contracts(long space);
    @Select(DeliveryMapper.SELECT+"WHERE workspace_id=#{space} AND status='SUBMITTED' ORDER BY delivery_no") List<DeliveryMapper.Row> deliveries(long space);
    @Select(DeliveryMapper.INSPECTION+"WHERE workspace_id=#{space} ORDER BY attempt_no") List<DeliveryMapper.Inspection> inspections(long space);
    record Observation(long id,long inspectionId,long criterionId,long observedBy,String result,String actualResult,String evidenceJson,int sequenceNo,LocalDateTime createdAt) {}
    @Select("SELECT id,inspection_id,criterion_id,observed_by,result,actual_result,evidence_json,sequence_no,created_at FROM inspection_results WHERE workspace_id=#{space} ORDER BY inspection_id,criterion_id,sequence_no") List<Observation> observations(long space);
    record Request(long id,long baseRevisionId,String kind,String status,String description,Long originInspectionId,Long originDeliveryId,Long originCriterionId,Integer originObservedSequence) {}
    @Select("SELECT id,base_revision_id,kind,status,description,origin_inspection_id,origin_delivery_id,origin_criterion_id,origin_observed_sequence FROM work_requests WHERE workspace_id=#{space} ORDER BY id") List<Request> requests(long space);
    @Insert("INSERT INTO audit_events(created_at,actor_id,workspace_id,event_key,event_type,target_kind,target_id,details_json,request_id) VALUES(UTC_TIMESTAMP(6),#{actor},#{space},#{event},#{type},'SETTLEMENT',#{id},#{details},#{event})")
    void audit(@Param("actor")long actor,@Param("space")long space,@Param("event")String event,@Param("type")String type,@Param("id")long id,@Param("details")String details);
    @Update("UPDATE work_requests r SET r.status='DONE',r.completed_at=UTC_TIMESTAMP(6),r.row_version=r.row_version+1 WHERE r.workspace_id=#{space} AND r.kind='CHANGE' AND r.status='IN_PROGRESS' AND EXISTS(SELECT 1 FROM proposals p JOIN agreement_revisions a ON a.workspace_id=p.workspace_id AND a.id=p.candidate_revision_id WHERE p.workspace_id=r.workspace_id AND p.work_request_id=r.id AND p.kind='CHANGE' AND p.status='APPROVED' AND a.status='CONFIRMED')")
    int completeApprovedChanges(long space);
    @Select("SELECT COUNT(*) FROM work_requests WHERE workspace_id=#{space} AND is_post_closure=0 AND status NOT IN ('DONE','CANCELED')")
    int unfinishedRequests(long space);
}
