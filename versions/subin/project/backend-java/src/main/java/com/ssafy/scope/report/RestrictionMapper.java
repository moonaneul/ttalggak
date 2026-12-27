package com.ssafy.scope.report;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;
import org.springframework.context.annotation.Profile;

@Mapper
@Profile("db")
interface RestrictionMapper {
    record Posting(long id, String title, String status, boolean restricted, boolean expired) {}

    String POSTING = """
        SELECT p.id, r.title, p.status, p.is_restricted AS restricted,
               p.recruit_deadline <= UTC_TIMESTAMP(6) AS expired
          FROM postings p JOIN posting_revisions r ON r.id = p.current_revision_id AND r.posting_id = p.id
         WHERE p.id = #{id} AND p.deleted_at IS NULL AND p.status <> 'DRAFT'
        """;

    @Select(POSTING)
    Posting posting(long id);

    @Select(POSTING + " FOR UPDATE")
    Posting lockPosting(long id);

    @Update("""
        UPDATE postings SET is_restricted = #{restricted}, status = #{status}, row_version = row_version + 1
         WHERE id = #{id} AND deleted_at IS NULL
        """)
    int updatePosting(@Param("id") long id, @Param("restricted") boolean restricted, @Param("status") String status);

    @Update("""
        UPDATE members SET status = #{next}
         WHERE id = #{id} AND account_type = 'USER' AND status = #{previous}
        """)
    int updateMember(@Param("id") long id, @Param("previous") String previous, @Param("next") String next);

    @Update("""
        UPDATE postings SET status = CASE WHEN recruit_deadline <= UTC_TIMESTAMP(6) THEN 'EXPIRED' ELSE 'PAUSED' END,
                            row_version = row_version + 1
         WHERE owner_id = #{owner} AND status = 'OPEN' AND deleted_at IS NULL
        """)
    int pauseMemberRecruitment(long owner);

    @Update("""
        UPDATE postings SET status = 'EXPIRED', row_version = row_version + 1
         WHERE owner_id = #{owner} AND status = 'PAUSED' AND deleted_at IS NULL
           AND recruit_deadline <= UTC_TIMESTAMP(6)
        """)
    int expirePausedRecruitment(long owner);

    @Insert("""
        INSERT INTO admin_actions(created_at, admin_id, report_id, target_kind, target_id, action_code, reason, before_json, after_json)
        VALUES(UTC_TIMESTAMP(6), #{admin}, #{report,jdbcType=BIGINT}, #{kind}, #{id}, #{action}, #{reason}, #{before}, #{after})
        """)
    void audit(@Param("admin") long admin, @Param("report") Long report, @Param("kind") String kind, @Param("id") long id,
               @Param("action") String action, @Param("reason") String reason,
               @Param("before") String before, @Param("after") String after);
}
