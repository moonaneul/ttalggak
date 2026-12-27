package com.ssafy.scope.workspace;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper @Profile("db")
public interface DashboardMapper {
    @Select("SELECT UTC_TIMESTAMP(6)") LocalDateTime now();
    @Select("""
        SELECT archived_at IS NOT NULL FROM workspace_members
        WHERE workspace_id=#{workspace} AND member_id=#{actor} FOR UPDATE
        """)
    Boolean lockArchive(@Param("workspace") long workspace, @Param("actor") long actor);

    @Update("""
        UPDATE workspace_members SET archived_at=IF(#{archived},UTC_TIMESTAMP(6),NULL)
        WHERE workspace_id=#{workspace} AND member_id=#{actor}
        """)
    int setArchive(@Param("workspace") long workspace, @Param("actor") long actor,
                   @Param("archived") boolean archived);

    record Head(long id,String title,String entryRoute,String side,String phase,long epoch,boolean archived,
                long clientId,long developerId,long counterpartId,String counterpartNickname,String counterpartStatus,
                Long revisionId,Integer contractVersion,Long amount,Integer durationDays,String agreementHash,
                Long deliveryId,Long latestDeliveryId,String latestDeliveryStatus,Long inspectionId,String inspectionStatus,
                LocalDateTime reviewDeadline,LocalDateTime deliveryDue,boolean needsAccess,
                boolean reviewFailed,boolean reviewPassed,boolean reviewReady,Long latestRevisionId,String latestRevisionStatus,
                Long contractSourceId) {}
    String HEAD = """
        SELECT w.id,COALESCE(pr.title,JSON_UNQUOTE(JSON_EXTRACT(b.snapshot_json,'$.title')),'프로젝트') AS title,
          IF(w.source_invitation_id IS NULL,'POSTING','DIRECT_INVITATION') AS entry_route,
          m.side,w.phase,w.state_epoch AS epoch,(m.archived_at IS NOT NULL) AS archived,
          COALESCE(p.owner_id,i.sender_id) AS client_id,COALESCE(a.applicant_id,i.recipient_id) AS developer_id,
          other.id AS counterpart_id,other.nickname AS counterpart_nickname,other.status AS counterpart_status,
          w.current_revision_id AS revision_id,r.version_no AS contract_version,CAST(r.total_amount AS SIGNED) AS amount,
          r.duration_days,r.snapshot_hash AS agreement_hash,w.current_delivery_id AS delivery_id,
          ld.id AS latest_delivery_id,ld.status AS latest_delivery_status,ins.id AS inspection_id,
          ins.status AS inspection_status,w.review_deadline_at AS review_deadline,TIMESTAMP(r.delivery_due_date,'23:59:59')-INTERVAL 9 HOUR AS delivery_due,
          (d.id IS NOT NULL AND d.status='SUBMITTED' AND d.access_confirmed_at IS NULL
            AND (w.phase='REVIEWING' OR r.review_start_rule='ACCESS_CONFIRMED')) AS needs_access,
          EXISTS(SELECT 1 FROM inspection_results ob WHERE ob.inspection_id=ins.id AND ob.result IN ('FAIL','RECHECK')
            AND ob.sequence_no=(SELECT MAX(x.sequence_no) FROM inspection_results x WHERE x.inspection_id=ob.inspection_id AND x.criterion_id=ob.criterion_id)) AS review_failed,
          (ins.id IS NOT NULL
            AND NOT EXISTS(SELECT 1 FROM inspection_results ob WHERE ob.inspection_id=ins.id AND ob.result IN ('BLOCKED','EVIDENCE_PENDING')
              AND ob.sequence_no=(SELECT MAX(x.sequence_no) FROM inspection_results x WHERE x.inspection_id=ob.inspection_id AND x.criterion_id=ob.criterion_id))
            AND NOT EXISTS(SELECT 1 FROM acceptance_criteria c WHERE c.revision_id=w.current_revision_id AND c.is_required=1
            AND NOT EXISTS(SELECT 1 FROM inspection_results ob WHERE ob.inspection_id=ins.id AND ob.criterion_id=c.id AND ob.result='PASS'
              AND ob.sequence_no=(SELECT MAX(x.sequence_no) FROM inspection_results x WHERE x.inspection_id=ob.inspection_id AND x.criterion_id=ob.criterion_id)))) AS review_passed,
          (d.id IS NOT NULL AND EXISTS(SELECT 1 FROM delivery_artifacts da WHERE da.delivery_id=d.id)
            AND EXISTS(SELECT 1 FROM acceptance_criteria c WHERE c.revision_id=r.id AND c.is_required=1)
            AND NOT EXISTS(SELECT 1 FROM acceptance_criteria c WHERE c.revision_id=r.id AND c.is_required=1
              AND NOT EXISTS(SELECT 1 FROM developer_checks dc WHERE dc.delivery_id=d.id AND dc.criterion_id=c.id
                AND dc.result='PASS' AND LENGTH(TRIM(dc.evidence))>0))) AS review_ready,
          lr.id AS latest_revision_id,lr.status AS latest_revision_status,
          COALESCE(i.id,a.id) AS contract_source_id
        FROM workspaces w JOIN workspace_members m ON m.workspace_id=w.id AND m.member_id=#{actor}
        LEFT JOIN selection_offers o ON o.id=w.source_offer_id AND o.status='ACCEPTED'
        LEFT JOIN applications a ON a.id=o.application_id LEFT JOIN postings p ON p.id=o.posting_id
        LEFT JOIN posting_revisions pr ON pr.id=o.posting_revision_id
        LEFT JOIN invitations i ON i.id=w.source_invitation_id AND i.kind='DIRECT' AND i.status='ACCEPTED'
        LEFT JOIN direct_invitation_bases b ON b.invitation_id=i.id
        JOIN members other ON other.id=IF(m.side='CLIENT',COALESCE(a.applicant_id,i.recipient_id),COALESCE(p.owner_id,i.sender_id))
        LEFT JOIN agreement_revisions r ON r.id=w.current_revision_id AND r.workspace_id=w.id
        LEFT JOIN agreement_revisions lr ON lr.id=(SELECT x.id FROM agreement_revisions x WHERE x.workspace_id=w.id ORDER BY x.revision_no DESC LIMIT 1)
        LEFT JOIN deliveries d ON d.id=w.current_delivery_id AND d.revision_id=w.current_revision_id
        LEFT JOIN deliveries ld ON ld.id=(SELECT x.id FROM deliveries x WHERE x.workspace_id=w.id AND x.revision_id=w.current_revision_id ORDER BY x.delivery_no DESC LIMIT 1)
        LEFT JOIN inspections ins ON ins.id=(SELECT x.id FROM inspections x WHERE x.delivery_id=d.id ORDER BY x.attempt_no DESC LIMIT 1)
        WHERE ((m.side='CLIENT' AND m.member_id=COALESCE(p.owner_id,i.sender_id)) OR (m.side='DEVELOPER' AND m.member_id=COALESCE(a.applicant_id,i.recipient_id)))
        """;
    @Select(HEAD + """
        AND (#{workspace} IS NULL OR w.id=#{workspace})
        AND (#{cursor} IS NULL OR w.id<#{cursor})
        AND (#{side}='ALL' OR m.side=#{side})
        AND (#{phase}='ALL' OR w.phase=#{phase})
        AND (#{archive}='ALL' OR (#{archive}='ONLY' AND m.archived_at IS NOT NULL)
             OR (#{archive}='EXCLUDE' AND m.archived_at IS NULL))
        ORDER BY w.id DESC LIMIT #{limit}
        """)
    List<Head> projects(@Param("actor") long actor, @Param("side") String side, @Param("phase") String phase,
            @Param("archive") String archive, @Param("workspace") Long workspace, @Param("cursor") Long cursor,
            @Param("limit") int limit);
    @Select(HEAD+"AND w.id=#{id}") Head head(@Param("actor")long actor,@Param("id")long id);

    record Feed(String kind,long id,LocalDateTime createdAt) {}
    String UNDECIDED_APPLICATION = """
        FROM applications a JOIN postings p ON p.id = a.posting_id
        JOIN posting_revisions pr ON pr.id = p.current_revision_id
        JOIN application_revisions ar ON ar.id = a.current_revision_id AND ar.posting_revision_id = pr.id
        JOIN members owner ON owner.id = p.owner_id AND owner.status = 'ACTIVE'
        JOIN members dev ON dev.id = a.applicant_id AND dev.status = 'ACTIVE'
        WHERE a.status = 'SUBMITTED' AND p.status IN ('OPEN', 'EXPIRED') AND p.deleted_at IS NULL AND p.is_restricted = 0
          AND NOT EXISTS (SELECT 1 FROM selection_offers o WHERE o.posting_id = p.id AND o.status = 'PENDING' AND o.expires_at > #{now})
        """;
    // One feed row per project or pending pre-contract response. All sources are scoped before paging.
    String FEED = """
        SELECT f.* FROM (
          SELECT 'WORKSPACE' AS kind,w.id,w.created_at FROM workspaces w JOIN workspace_members m ON m.workspace_id=w.id
          WHERE m.member_id=#{actor} AND w.phase IN ('NEGOTIATING','DEVELOPING','REVIEWING','REVIEW_ACCEPTED')
            AND (#{side}='ALL' OR m.side=#{side}) AND (#{workspace} IS NULL OR w.id=#{workspace})
          UNION ALL
          SELECT 'INVITATION',i.id,i.created_at FROM invitations i
          JOIN members sender ON sender.id=i.sender_id AND sender.status='ACTIVE'
          JOIN members recipient ON recipient.id=i.recipient_id AND recipient.status='ACTIVE'
          LEFT JOIN project_drafts d ON d.id=i.draft_id LEFT JOIN direct_invitation_bases b ON b.invitation_id=i.id
          LEFT JOIN postings p ON p.id=i.posting_id
          WHERE #{workspace} IS NULL AND i.status='PENDING' AND i.expires_at>#{now}
            AND ((i.sender_id=#{actor} AND #{side} IN ('ALL','CLIENT')) OR (i.recipient_id=#{actor} AND #{side} IN ('ALL','DEVELOPER')))
            AND ((i.kind='DIRECT' AND i.sender_side='CLIENT' AND d.archived_at IS NULL AND d.row_version=b.draft_version AND NOT EXISTS(SELECT 1 FROM postings x WHERE x.draft_id=d.id))
              OR (i.kind='SUPPORT' AND p.status='OPEN' AND p.is_restricted=0 AND p.recruit_deadline>#{now} AND p.current_revision_id=i.posting_revision_id))
          UNION ALL
          SELECT 'SELECTION_OFFER',o.id,o.created_at FROM selection_offers o JOIN postings p ON p.id=o.posting_id
          JOIN applications a ON a.id=o.application_id JOIN members owner ON owner.id=p.owner_id AND owner.status='ACTIVE'
          JOIN members dev ON dev.id=a.applicant_id AND dev.status='ACTIVE'
          WHERE #{workspace} IS NULL AND o.status='PENDING' AND o.expires_at>#{now} AND p.is_restricted=0
            AND p.status IN ('OPEN','EXPIRED') AND a.status='SUBMITTED' AND o.application_revision_id=a.current_revision_id AND o.posting_revision_id=p.current_revision_id
            AND ((p.owner_id=#{actor} AND #{side} IN ('ALL','CLIENT')) OR (a.applicant_id=#{actor} AND #{side} IN ('ALL','DEVELOPER')))
          UNION ALL
          SELECT 'APPLICATION',a.id,ar.submitted_at
        """ + UNDECIDED_APPLICATION + """
            AND #{workspace} IS NULL
            AND ((p.owner_id=#{actor} AND #{side} IN ('ALL','CLIENT')) OR (a.applicant_id=#{actor} AND #{side} IN ('ALL','DEVELOPER')))
        ) f WHERE (#{created} IS NULL OR f.created_at<#{created} OR (f.created_at=#{created} AND (f.kind<#{kind} OR (f.kind=#{kind} AND f.id<#{id}))))
        ORDER BY f.created_at DESC,f.kind DESC,f.id DESC LIMIT #{limit}
        """;
    @Select(FEED) List<Feed> feed(@Param("actor")long actor,@Param("side")String side,@Param("workspace")Long workspace,@Param("now")LocalDateTime now,@Param("created")LocalDateTime created,@Param("kind")String kind,@Param("id")Long id,@Param("limit")int limit);
    record ApplicationResponse(long id, long postingId, String title, long clientId, boolean needsReply) {}
    @Select("""
        SELECT a.id, p.id AS posting_id, pr.title, p.owner_id AS client_id,
            EXISTS (SELECT 1 FROM clarification_threads t
                    WHERE t.application_id=a.id AND t.application_revision_id=a.current_revision_id
                      AND t.posting_id=p.id AND t.posting_revision_id=p.current_revision_id
                      AND t.asked_by=p.owner_id AND t.status='OPEN') AS needs_reply
        """ + UNDECIDED_APPLICATION
        + " AND a.id = #{id} AND (p.owner_id = #{actor} OR a.applicant_id = #{actor})")
    ApplicationResponse pendingApplication(@Param("id") long id, @Param("actor") long actor,
        @Param("now") LocalDateTime now);

    record Response(long id,String kind,String title,long clientId,long developerId,LocalDateTime expiresAt,String detailApi) {}
    @Select("SELECT i.id,i.kind,COALESCE(pr.title,JSON_UNQUOTE(JSON_EXTRACT(b.snapshot_json,'$.title'))) AS title,i.sender_id AS client_id,i.recipient_id AS developer_id,i.expires_at,IF(i.kind='DIRECT',CONCAT('/api/v1/invitations/',i.id),CONCAT('/api/v1/support-invitations/',i.id)) AS detail_api FROM invitations i LEFT JOIN direct_invitation_bases b ON b.invitation_id=i.id LEFT JOIN posting_revisions pr ON pr.id=i.posting_revision_id WHERE i.id=#{id} AND (i.sender_id=#{actor} OR i.recipient_id=#{actor})") Response invitation(@Param("id")long id,@Param("actor")long actor);
    @Select("SELECT o.id,'SELECTION_OFFER' AS kind,pr.title,p.owner_id AS client_id,a.applicant_id AS developer_id,o.expires_at,CONCAT('/api/v1/selection-offers/',o.id) AS detail_api FROM selection_offers o JOIN postings p ON p.id=o.posting_id JOIN posting_revisions pr ON pr.id=o.posting_revision_id JOIN applications a ON a.id=o.application_id WHERE o.id=#{id} AND (p.owner_id=#{actor} OR a.applicant_id=#{actor})") Response offer(@Param("id")long id,@Param("actor")long actor);

    record Proposal(long id,String kind,long proposerId,long responderId,String status,LocalDateTime expiresAt,
                    Long guardEpoch,long candidateId,String revisionStatus,boolean latest,boolean basisCurrent) {}
    @Select("""
      SELECT p.id,p.kind,p.proposer_id,p.responder_id,p.status,p.expires_at,p.guard_epoch,p.candidate_revision_id AS candidate_id,
        r.status AS revision_status,(r.id=(SELECT x.id FROM agreement_revisions x WHERE x.workspace_id=p.workspace_id ORDER BY x.revision_no DESC LIMIT 1)) AS latest,
        CASE WHEN p.kind='CHANGE' THEN (p.base_revision_id=w.current_revision_id AND wr.status IN ('WAITING','DISCUSSING') AND wr.base_revision_id=p.base_revision_id
          AND wr.row_version=JSON_EXTRACT(r.terms_json,'$.change.requestVersion'))
        WHEN w.source_invitation_id IS NOT NULL THEN TRUE
        ELSE (a.row_version=JSON_EXTRACT(r.terms_json,'$.applicationVersion') AND a.current_revision_id=JSON_UNQUOTE(JSON_EXTRACT(r.terms_json,'$.applicationRevisionId'))
          AND post.current_revision_id=JSON_UNQUOTE(JSON_EXTRACT(r.terms_json,'$.postingRevisionId'))
          AND NOT EXISTS(SELECT 1 FROM revision_item_origins origin JOIN clarification_threads t ON t.id=origin.thread_id
            JOIN revision_requirements ri ON ri.revision_id=origin.revision_id AND ri.requirement_id=origin.requirement_id
            WHERE origin.revision_id=r.id AND (t.row_version<>JSON_EXTRACT(ri.details_json,'$.selectedThreadVersion') OR origin.reply_id<>(SELECT x.id FROM clarification_replies x WHERE x.thread_id=t.id ORDER BY x.reply_no DESC LIMIT 1)))) END AS basis_current
      FROM proposals p JOIN workspaces w ON w.id=p.workspace_id JOIN agreement_revisions r ON r.id=p.candidate_revision_id
      LEFT JOIN work_requests wr ON wr.id=p.work_request_id LEFT JOIN selection_offers o ON o.id=w.source_offer_id
      LEFT JOIN applications a ON a.id=o.application_id LEFT JOIN postings post ON post.id=o.posting_id
      WHERE p.workspace_id=#{space} AND p.kind IN ('INITIAL','CHANGE') AND p.status IN ('DRAFT','PENDING') ORDER BY p.id DESC
      """) List<Proposal> proposals(long space);
    record Request(long id,String kind,String status,Long originInspectionId) {}
    @Select("""
      SELECT id,kind,status,origin_inspection_id FROM work_requests
       WHERE workspace_id=#{space} AND base_revision_id=#{revision}
         AND (status IN ('WAITING','DISCUSSING','AWAITING_CHECK')
              OR (kind='CORRECTION' AND origin_inspection_id IS NULL AND status='IN_PROGRESS'))
       ORDER BY id DESC
      """) List<Request> requests(@Param("space")long space,@Param("revision")Long revision);
    record Help(long id,String status) {}
    @Select("""
      SELECT h.id,h.status FROM inspection_help_requests h WHERE h.workspace_id=#{space} AND h.inspection_id=#{inspection} AND h.status IN ('OPEN','ANSWERED')
      AND NOT EXISTS(SELECT 1 FROM inspection_help_items hi WHERE hi.help_request_id=h.id AND NOT EXISTS(SELECT 1 FROM inspection_results ob
        WHERE ob.inspection_id=h.inspection_id AND ob.criterion_id=hi.criterion_id AND ob.sequence_no=hi.observed_sequence AND ob.result IN ('BLOCKED','EVIDENCE_PENDING')
        AND ob.sequence_no=(SELECT MAX(x.sequence_no) FROM inspection_results x WHERE x.inspection_id=ob.inspection_id AND x.criterion_id=ob.criterion_id))) ORDER BY h.id DESC
      """) List<Help> helps(@Param("space")long space,@Param("inspection")Long inspection);
    record Finance(long id,String status,long amount,long received,long pending,long disputes,Long pendingPaymentId) {}
    @Select("""
      SELECT s.id,s.status,CAST(s.agreed_total AS SIGNED) AS amount,
       CAST(COALESCE(SUM(IF(p.status='CONFIRMED' AND e.decision='CONFIRM' AND e.actor_id=#{developer},p.amount,0)),0) AS SIGNED) AS received,
       CAST(COALESCE(SUM(IF(p.status='PENDING',p.amount,0)),0) AS SIGNED) AS pending,
       COUNT(IF(p.status='DISPUTED' AND NOT EXISTS(SELECT 1 FROM payment_records x WHERE x.supersedes_record_id=p.id),1,NULL)) AS disputes,
       MAX(IF(p.status='PENDING',p.id,NULL)) AS pending_payment_id
      FROM settlements s LEFT JOIN payment_records p ON p.settlement_id=s.id LEFT JOIN payment_receipt_events e ON e.payment_record_id=p.id
      WHERE s.workspace_id=#{space} AND s.revision_id=#{revision} AND s.delivery_id=#{delivery} AND s.inspection_id=#{inspection}
      GROUP BY s.id,s.status,s.agreed_total
      """) Finance finance(@Param("space")long space,@Param("revision")Long revision,@Param("delivery")Long delivery,@Param("inspection")Long inspection,@Param("developer")long developer);
}
