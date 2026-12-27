package com.ssafy.scope.report;

import com.ssafy.scope.profile.ProfileMapper;
import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;
import org.springframework.context.annotation.Profile;

@Mapper
@Profile("db")
interface ReportMapper {
    record Row(long id, LocalDateTime createdAt, String targetKind, long targetId, String postingTitle,
               String postingRevisionId, String targetLabel, String reviewAuthorId, String reviewText,
               String evidenceUrl, String reasonCode, String description, String status, String resolution,
               String resolutionReason) {}
    record DecisionBasis(String targetKind, long targetId, String reviewAuthorId, String status, String resolution) {}
    record Pending(long id, String status) {}
    record Action(long reportId, LocalDateTime createdAt, String targetKind, long targetId,
                  String actionCode, String reason) {}

    @Select("""
            SELECT id, status FROM reports
             WHERE reporter_id = #{reporter} AND target_kind = #{kind}
               AND target_id = #{target} AND status IN ('RECEIVED', 'REVIEWING')
             ORDER BY id DESC LIMIT 1
            """)
    Pending pendingReport(@Param("reporter") long reporter, @Param("kind") String kind, @Param("target") long target);

    @Select("""
            SELECT m.nickname FROM members m
            WHERE m.id=#{target} AND m.id<>#{reporter} AND m.account_type='USER'
              AND m.status IN ('ACTIVE','RESTRICTED')
              AND (
                EXISTS(SELECT 1 FROM workspace_members mine JOIN workspace_members peer ON peer.workspace_id=mine.workspace_id
                       WHERE mine.member_id=#{reporter} AND peer.member_id=m.id)
                OR (m.status='ACTIVE' AND EXISTS(SELECT 1 FROM developer_profiles p WHERE p.member_id=m.id
                      AND p.is_public=1 AND p.matching_opt_in=1 AND p.is_restricted=0
                      """ + ProfileMapper.COMPLETE + """
                      ))
              )
            """)
    String visibleMember(@Param("reporter") long reporter, @Param("target") long target);

    @Insert("""
            INSERT INTO reports(created_at, reporter_id, target_kind, target_id, reason_code, description, minimal_evidence_json)
            VALUES(UTC_TIMESTAMP(6), #{reporter}, #{kind}, #{target}, #{reason}, #{description}, #{snapshot})
            """)
    void receive(@Param("reporter") long reporter, @Param("kind") String kind, @Param("target") long target,
                 @Param("reason") String reason, @Param("description") String description, @Param("snapshot") String snapshot);

    @Select("SELECT LAST_INSERT_ID()")
    long lastId();

    @Select("""
            SELECT r.id, r.created_at, r.target_kind, r.target_id,
                   JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json, '$.postingTitle')) AS posting_title,
                   JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json, '$.postingRevisionId')) AS posting_revision_id,
                   JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json, '$.targetLabel')) AS target_label,
                   JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json, '$.reviewAuthorId')) AS review_author_id,
                   JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json, '$.reviewText')) AS review_text,
                   JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json, '$.evidenceUrl')) AS evidence_url,
                   r.reason_code, r.description, r.status, r.resolution,
                   (SELECT a.reason FROM admin_actions a WHERE a.report_id = r.id AND a.action_code = 'REPORT_GUIDANCE'
                     ORDER BY a.id DESC LIMIT 1) AS resolution_reason
              FROM reports r
             WHERE r.target_kind IN ('POSTING','MEMBER','REVIEW') AND (#{kind} IS NULL OR r.target_kind=#{kind})
               AND (#{status} IS NULL OR r.status = #{status})
               AND (#{cursor} IS NULL OR r.id < #{cursor}) ORDER BY r.id DESC LIMIT #{limit}
            """)
    List<Row> page(@Param("status") String status, @Param("kind") String kind, @Param("cursor") Long cursor, @Param("limit") int limit);

    @Select("""
            <script>
            SELECT report_id,created_at,target_kind,target_id,action_code,reason FROM admin_actions
            WHERE report_id IN
            <foreach item="id" collection="ids" open="(" separator="," close=")">#{id}</foreach>
            ORDER BY id
            </script>
            """)
    List<Action> actions(@Param("ids") List<Long> ids);

    @Select("""
            SELECT target_kind,target_id,JSON_UNQUOTE(JSON_EXTRACT(minimal_evidence_json,'$.reviewAuthorId')) AS review_author_id,
                   status,resolution FROM reports WHERE id=#{id} AND target_kind IN ('POSTING','MEMBER','REVIEW') FOR UPDATE
            """)
    DecisionBasis lock(long id);

    @Update("UPDATE reports SET status='RESOLVED', resolution=#{resolution} WHERE id=#{id} AND status IN ('RECEIVED','REVIEWING')")
    int resolve(@Param("id") long id, @Param("resolution") String resolution);

    @Insert("""
            INSERT INTO admin_actions(created_at, admin_id, report_id, target_kind, target_id, action_code, reason, before_json, after_json)
            VALUES(UTC_TIMESTAMP(6), #{admin}, #{report}, #{kind}, #{target}, 'REPORT_GUIDANCE', #{reason},
                   JSON_OBJECT('status', #{status}, 'resolution', #{resolution,jdbcType=VARCHAR}),
                   JSON_OBJECT('status', 'RESOLVED', 'resolution', 'GUIDANCE'))
            """)
    void recordGuidance(@Param("admin") long admin, @Param("report") long report, @Param("kind") String kind,
                        @Param("target") long target, @Param("status") String status,
                        @Param("resolution") String resolution, @Param("reason") String reason);
}
