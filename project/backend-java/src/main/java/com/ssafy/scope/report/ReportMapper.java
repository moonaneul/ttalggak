package com.ssafy.scope.report;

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
               String postingRevisionId, String reasonCode, String description, String status, String resolution,
               String resolutionReason) {}
    record DecisionBasis(long targetId, String status, String resolution) {}

    @Select("""
            SELECT id FROM reports
             WHERE reporter_id = #{reporter} AND target_kind = 'POSTING'
               AND target_id = #{posting} AND status IN ('RECEIVED', 'REVIEWING')
             ORDER BY id DESC LIMIT 1
            """)
    Long pendingReport(@Param("reporter") long reporter, @Param("posting") long posting);

    @Insert("""
            INSERT INTO reports(created_at, reporter_id, target_kind, target_id, reason_code, description, minimal_evidence_json)
            VALUES(UTC_TIMESTAMP(6), #{reporter}, 'POSTING', #{posting}, #{reason}, #{description},
                   JSON_OBJECT('postingTitle', #{title}, 'postingRevisionId', CAST(#{revision} AS CHAR)))
            """)
    void receive(@Param("reporter") long reporter, @Param("posting") long posting, @Param("revision") long revision,
                 @Param("title") String title, @Param("reason") String reason, @Param("description") String description);

    @Select("SELECT LAST_INSERT_ID()")
    long lastId();

    @Select("""
            SELECT r.id, r.created_at, r.target_kind, r.target_id,
                   JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json, '$.postingTitle')) AS posting_title,
                   JSON_UNQUOTE(JSON_EXTRACT(r.minimal_evidence_json, '$.postingRevisionId')) AS posting_revision_id,
                   r.reason_code, r.description, r.status, r.resolution,
                   (SELECT a.reason FROM admin_actions a WHERE a.report_id = r.id AND a.action_code = 'REPORT_GUIDANCE'
                     ORDER BY a.id DESC LIMIT 1) AS resolution_reason
              FROM reports r
             WHERE r.target_kind = 'POSTING' AND (#{status} IS NULL OR r.status = #{status})
               AND (#{cursor} IS NULL OR r.id < #{cursor}) ORDER BY r.id DESC LIMIT #{limit}
            """)
    List<Row> page(@Param("status") String status, @Param("cursor") Long cursor, @Param("limit") int limit);

    @Select("SELECT target_id, status, resolution FROM reports WHERE id = #{id} AND target_kind = 'POSTING' FOR UPDATE")
    DecisionBasis lock(long id);

    @Update("UPDATE reports SET status = 'RESOLVED', resolution = 'GUIDANCE' WHERE id = #{id} AND status IN ('RECEIVED', 'REVIEWING')")
    int resolve(long id);

    @Insert("""
            INSERT INTO admin_actions(created_at, admin_id, report_id, target_kind, target_id, action_code, reason, before_json, after_json)
            VALUES(UTC_TIMESTAMP(6), #{admin}, #{report}, 'POSTING', #{posting}, 'REPORT_GUIDANCE', #{reason},
                   JSON_OBJECT('status', #{status}, 'resolution', #{resolution,jdbcType=VARCHAR}),
                   JSON_OBJECT('status', 'RESOLVED', 'resolution', 'GUIDANCE'))
            """)
    void recordGuidance(@Param("admin") long admin, @Param("report") long report, @Param("posting") long posting,
                        @Param("status") String status, @Param("resolution") String resolution, @Param("reason") String reason);
}
