package com.ssafy.scope.workspace;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.springframework.context.annotation.Profile;

@Mapper
@Profile("db")
public interface WorkspaceHistoryMapper {
    record Row(LocalDateTime occurredAt, int step, long sourceId, String kind, Integer sequenceNo, String note) {}

    // Each source has a stable step for timestamp ties. Only shared milestones are projected.
    @Select("""
        SELECT occurred_at, step, source_id, kind, sequence_no, note FROM (
          SELECT created_at occurred_at, 10 step, id source_id, 'WORKSPACE_OPENED' kind, NULL sequence_no, NULL note
            FROM workspaces WHERE id=#{workspace}
          UNION ALL
          SELECT created_at, 20, id, 'REQUEST_CREATED', NULL, NULL
            FROM work_requests WHERE workspace_id=#{workspace} AND origin_inspection_id IS NULL
          UNION ALL
          SELECT submitted_at, 30, id, IF(kind='INITIAL','CONTRACT_PROPOSED','CHANGE_PROPOSED'), NULL, NULL
            FROM proposals WHERE workspace_id=#{workspace} AND kind IN ('INITIAL','CHANGE') AND status<>'DRAFT'
          UNION ALL
          SELECT decided_at, 40, id, CONCAT(IF(kind='INITIAL','CONTRACT_','CHANGE_'),status), NULL, NULL
            FROM proposals WHERE workspace_id=#{workspace} AND kind IN ('INITIAL','CHANGE')
              AND status IN ('REJECTED','WITHDRAWN','STALE')
          UNION ALL
          SELECT confirmed_at, 50, id, IF(version_no=1,'CONTRACT_CONFIRMED','CHANGE_CONFIRMED'), version_no, NULL
            FROM agreement_revisions WHERE workspace_id=#{workspace} AND status='CONFIRMED'
          UNION ALL
          SELECT submitted_at, 60, id, IF(previous_delivery_id IS NULL,'DELIVERED','REDELIVERED'), delivery_no, NULL
            FROM deliveries WHERE workspace_id=#{workspace} AND status='SUBMITTED'
          UNION ALL
          SELECT access_confirmed_at, 70, id, 'ACCESS_CONFIRMED', delivery_no, NULL
            FROM deliveries WHERE workspace_id=#{workspace} AND status='SUBMITTED'
          UNION ALL
          SELECT created_at, 80, id, 'INSPECTION_STARTED', attempt_no, NULL
            FROM inspections WHERE workspace_id=#{workspace}
          UNION ALL
          SELECT created_at, 90, id, 'HELP_REQUESTED', NULL, NULL
            FROM inspection_help_requests WHERE workspace_id=#{workspace}
          UNION ALL
          SELECT created_at, 100, id, 'HELP_ANSWERED', NULL, NULL
            FROM inspection_help_responses WHERE workspace_id=#{workspace}
          UNION ALL
          SELECT decided_at, 110, id, IF(status='ACCEPTED','INSPECTION_ACCEPTED','CORRECTION_REQUESTED'), attempt_no, NULL
            FROM inspections WHERE workspace_id=#{workspace} AND status IN ('ACCEPTED','CHANGES_REQUESTED')
          UNION ALL
          SELECT created_at, 120, id, 'SETTLEMENT_STARTED', NULL, NULL
            FROM settlements WHERE workspace_id=#{workspace}
          UNION ALL
          SELECT created_at, 130, id, IF(supersedes_record_id IS NULL,'PAYMENT_RECORDED','PAYMENT_CORRECTED'), NULL, NULL
            FROM payment_records WHERE workspace_id=#{workspace}
          UNION ALL
          SELECT created_at, 140, id, IF(decision='CONFIRM','RECEIPT_CONFIRMED','RECEIPT_DISPUTED'), NULL, NULL
            FROM payment_receipt_events WHERE workspace_id=#{workspace} AND decision IN ('CONFIRM','DISPUTE')
          UNION ALL
          SELECT completed_at, 150, id, 'SETTLEMENT_COMPLETED', NULL, NULL
            FROM settlements WHERE workspace_id=#{workspace} AND status='COMPLETE'
          UNION ALL
          SELECT closed_at, 160, id, IF(phase='NEGOTIATION_CLOSED',phase,
                 IF(phase='CLOSED_EARLY','PROJECT_CLOSED_EARLY','PROJECT_COMPLETED')), NULL, NULL
            FROM workspaces WHERE id=#{workspace} AND phase IN ('NEGOTIATION_CLOSED','CLOSED_NORMAL','CLOSED_EARLY')
          UNION ALL
          SELECT a.created_at, 170, a.id, 'PROGRESS_SHARED', r.version_no,
                 JSON_UNQUOTE(JSON_EXTRACT(a.details_json,'$.note'))
            FROM audit_events a JOIN agreement_revisions r
              ON r.workspace_id=a.workspace_id AND r.id=a.target_id AND r.status='CONFIRMED'
            WHERE a.workspace_id=#{workspace} AND a.target_kind='AGREEMENT_REVISION'
              AND a.event_type='PROJECT_PROGRESS_SHARED'
        ) milestones
        WHERE occurred_at IS NOT NULL
          AND (#{before} IS NULL OR (occurred_at,step,source_id) < (#{before},#{step},#{sourceId}))
        ORDER BY occurred_at DESC, step DESC, source_id DESC LIMIT #{limit}
        """)
    List<Row> find(@Param("workspace") long workspace, @Param("before") LocalDateTime before,
                   @Param("step") int step, @Param("sourceId") long sourceId, @Param("limit") int limit);

    record ProgressBasis(String phase, Long revisionId, String side, boolean archived) {}

    @Select("""
        SELECT w.phase, w.current_revision_id revision_id, m.side, m.archived_at IS NOT NULL archived
        FROM workspaces w JOIN workspace_members m ON m.workspace_id=w.id
        WHERE w.id=#{workspace} AND m.member_id=#{actor} FOR UPDATE
        """)
    ProgressBasis lockProgress(@Param("workspace") long workspace, @Param("actor") long actor);

    @Insert("""
        INSERT INTO audit_events(created_at,actor_id,workspace_id,event_key,event_type,target_kind,target_id,details_json,request_id)
        VALUES(UTC_TIMESTAMP(6),#{actor},#{workspace},#{event},'PROJECT_PROGRESS_SHARED','AGREEMENT_REVISION',
               #{revision},JSON_OBJECT('note',#{note}),#{event})
        """)
    void share(@Param("workspace") long workspace, @Param("actor") long actor,
               @Param("revision") long revision, @Param("note") String note, @Param("event") String event);

    @Select("SELECT LAST_INSERT_ID()")
    long lastId();
}
