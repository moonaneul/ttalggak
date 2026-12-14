package com.ssafy.scope.workspace;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.springframework.context.annotation.Profile;

@Mapper
@Profile("db")
public interface WorkspaceHistoryMapper {
    record Row(LocalDateTime occurredAt, int step, long sourceId, String kind, Integer sequenceNo) {}

    // Each source has a stable step for timestamp ties. Only shared milestones are projected.
    @Select("""
        SELECT occurred_at, step, source_id, kind, sequence_no FROM (
          SELECT created_at occurred_at, 10 step, id source_id, 'WORKSPACE_OPENED' kind, NULL sequence_no
            FROM workspaces WHERE id=#{workspace}
          UNION ALL
          SELECT created_at, 20, id, 'REQUEST_CREATED', NULL
            FROM work_requests WHERE workspace_id=#{workspace} AND origin_inspection_id IS NULL
          UNION ALL
          SELECT submitted_at, 30, id, IF(kind='INITIAL','CONTRACT_PROPOSED','CHANGE_PROPOSED'), NULL
            FROM proposals WHERE workspace_id=#{workspace} AND kind IN ('INITIAL','CHANGE') AND status<>'DRAFT'
          UNION ALL
          SELECT decided_at, 40, id, CONCAT(IF(kind='INITIAL','CONTRACT_','CHANGE_'),status), NULL
            FROM proposals WHERE workspace_id=#{workspace} AND kind IN ('INITIAL','CHANGE')
              AND status IN ('REJECTED','WITHDRAWN','STALE')
          UNION ALL
          SELECT confirmed_at, 50, id, IF(version_no=1,'CONTRACT_CONFIRMED','CHANGE_CONFIRMED'), version_no
            FROM agreement_revisions WHERE workspace_id=#{workspace} AND status='CONFIRMED'
          UNION ALL
          SELECT submitted_at, 60, id, IF(previous_delivery_id IS NULL,'DELIVERED','REDELIVERED'), delivery_no
            FROM deliveries WHERE workspace_id=#{workspace} AND status='SUBMITTED'
          UNION ALL
          SELECT access_confirmed_at, 70, id, 'ACCESS_CONFIRMED', delivery_no
            FROM deliveries WHERE workspace_id=#{workspace} AND status='SUBMITTED'
          UNION ALL
          SELECT created_at, 80, id, 'INSPECTION_STARTED', attempt_no
            FROM inspections WHERE workspace_id=#{workspace}
          UNION ALL
          SELECT created_at, 90, id, 'HELP_REQUESTED', NULL
            FROM inspection_help_requests WHERE workspace_id=#{workspace}
          UNION ALL
          SELECT created_at, 100, id, 'HELP_ANSWERED', NULL
            FROM inspection_help_responses WHERE workspace_id=#{workspace}
          UNION ALL
          SELECT decided_at, 110, id, IF(status='ACCEPTED','INSPECTION_ACCEPTED','CORRECTION_REQUESTED'), attempt_no
            FROM inspections WHERE workspace_id=#{workspace} AND status IN ('ACCEPTED','CHANGES_REQUESTED')
          UNION ALL
          SELECT created_at, 120, id, 'SETTLEMENT_STARTED', NULL
            FROM settlements WHERE workspace_id=#{workspace}
          UNION ALL
          SELECT created_at, 130, id, IF(supersedes_record_id IS NULL,'PAYMENT_RECORDED','PAYMENT_CORRECTED'), NULL
            FROM payment_records WHERE workspace_id=#{workspace}
          UNION ALL
          SELECT created_at, 140, id, IF(decision='CONFIRM','RECEIPT_CONFIRMED','RECEIPT_DISPUTED'), NULL
            FROM payment_receipt_events WHERE workspace_id=#{workspace} AND decision IN ('CONFIRM','DISPUTE')
          UNION ALL
          SELECT completed_at, 150, id, 'SETTLEMENT_COMPLETED', NULL
            FROM settlements WHERE workspace_id=#{workspace} AND status='COMPLETE'
          UNION ALL
          SELECT closed_at, 160, id, IF(phase='NEGOTIATION_CLOSED',phase,
                 IF(phase='CLOSED_EARLY','PROJECT_CLOSED_EARLY','PROJECT_COMPLETED')), NULL
            FROM workspaces WHERE id=#{workspace} AND phase IN ('NEGOTIATION_CLOSED','CLOSED_NORMAL','CLOSED_EARLY')
        ) milestones
        WHERE occurred_at IS NOT NULL
          AND (#{before} IS NULL OR (occurred_at,step,source_id) < (#{before},#{step},#{sourceId}))
        ORDER BY occurred_at DESC, step DESC, source_id DESC LIMIT #{limit}
        """)
    List<Row> find(@Param("workspace") long workspace, @Param("before") LocalDateTime before,
                   @Param("step") int step, @Param("sourceId") long sourceId, @Param("limit") int limit);
}
