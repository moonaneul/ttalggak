package com.ssafy.scope.agreement;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper
@Profile("db & !prod")
public interface FeedbackMapper {
    record Row(String body, String tags, LocalDateTime submittedAt, boolean reported) {}

    @Select("""
        SELECT EXISTS(SELECT 1 FROM information_schema.tables
          WHERE table_schema=DATABASE() AND table_name='project_feedback')
        """)
    boolean installed();

    // This optional fixture is installed only in the isolated local demo DB.
    @Select("SELECT EXISTS(SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='demo_feedback_200')")
    boolean demoFeedbackInstalled();

    record Sample(int rating, String body) {}

    @Select("SELECT rating,body FROM demo_feedback_200 WHERE member_id=#{member} ORDER BY seq LIMIT 10")
    List<Sample> demoFeedback(long member);

    @Select("""
        SELECT body, tags, submitted_at, reported_at IS NOT NULL AS reported
        FROM project_feedback
        WHERE workspace_id=#{space} AND author_id=#{author} AND recipient_id=#{recipient}
        """)
    Row find(@Param("space") long space, @Param("author") long author, @Param("recipient") long recipient);

    @Insert("""
        <script>
        INSERT INTO project_feedback(workspace_id,author_id,recipient_id,body,tags<if test="rating != null">,rating</if>)
        VALUES(#{space},#{author},#{recipient},#{body},#{tags}<if test="rating != null">,#{rating}</if>)
        </script>
        """)
    void submit(@Param("space") long space, @Param("author") long author, @Param("recipient") long recipient,
                @Param("body") String body, @Param("tags") String tags, @Param("rating") Integer rating);

    @Update("""
        UPDATE project_feedback SET reported_at=UTC_TIMESTAMP(6),report_reason=#{reason},reported_by=#{recipient}
        WHERE workspace_id=#{space} AND author_id=#{author} AND recipient_id=#{recipient}
          AND reported_at IS NULL
        """)
    int report(@Param("space") long space, @Param("author") long author, @Param("recipient") long recipient,
               @Param("reason") String reason);

    @Select("""
        SELECT COUNT(*)=2 FROM information_schema.columns
        WHERE table_schema=DATABASE() AND table_name='project_feedback'
          AND column_name IN ('rating','profile_hidden')
        """)
    boolean supportsRating();

    @Select("SELECT rating FROM project_feedback WHERE workspace_id=#{space} AND author_id=#{author}")
    Integer rating(@Param("space") long space, @Param("author") long author);

    record Published(long id, String body, String tags, Integer rating, boolean hidden) {}
    record Summary(Double averageRating, long ratingCount) {}

    // The reciprocal row proves submission only. Reports hide the flagged entry independently.
    String PUBLIC_ROWS = """
        FROM project_feedback f
        JOIN project_feedback peer ON peer.workspace_id=f.workspace_id
            AND peer.author_id=f.recipient_id AND peer.recipient_id=f.author_id
        JOIN members author ON author.id=f.author_id AND author.status='ACTIVE'
        WHERE f.recipient_id=#{member} AND f.reported_at IS NULL
        """;

    @Select("SELECT f.id, f.body, f.tags, NULL AS rating, FALSE AS hidden " + PUBLIC_ROWS + """
        AND (#{cursor} IS NULL OR f.id < #{cursor})
        ORDER BY f.id DESC LIMIT #{limit}
        """)
    List<Published> published(@Param("member") long member, @Param("cursor") Long cursor,
                              @Param("limit") int limit);

    @Select("SELECT f.id, f.body, f.tags, f.rating, f.profile_hidden AS hidden " + PUBLIC_ROWS + """
        AND (#{owner} OR f.profile_hidden=FALSE)
        AND (#{cursor} IS NULL OR f.id < #{cursor})
        ORDER BY f.id DESC LIMIT #{limit}
        """)
    List<Published> visible(@Param("member") long member, @Param("cursor") Long cursor,
                            @Param("limit") int limit, @Param("owner") boolean owner);

    // Profile visibility changes the comment list only. Unrated legacy entries never count as zero.
    @Select("SELECT ROUND(AVG(f.rating),1) AS averageRating, COUNT(f.rating) AS ratingCount " + PUBLIC_ROWS)
    Summary summary(@Param("member") long member);

    @Update("""
        UPDATE project_feedback f
        JOIN project_feedback peer ON peer.workspace_id=f.workspace_id
            AND peer.author_id=f.recipient_id AND peer.recipient_id=f.author_id
        SET f.profile_hidden=#{hidden}
        WHERE f.recipient_id=#{member} AND f.id=#{feedback} AND f.reported_at IS NULL
        """)
    int visibility(@Param("member") long member, @Param("feedback") long feedback, @Param("hidden") boolean hidden);

    @Update("""
        <script>
        UPDATE project_feedback f
        JOIN project_feedback peer ON peer.workspace_id=f.workspace_id
            AND peer.author_id=f.recipient_id AND peer.recipient_id=f.author_id
        JOIN members author ON author.id=f.author_id AND author.status='ACTIVE'
        SET f.reported_at=UTC_TIMESTAMP(6),f.report_reason=#{reason},f.reported_by=#{reporter}
        WHERE f.recipient_id=#{member} AND f.id=#{feedback} AND f.reported_at IS NULL AND f.author_id != #{reporter}
          <if test="supportsRating">AND f.profile_hidden=FALSE</if>
        </script>
        """)
    int reportPublished(@Param("member") long member, @Param("feedback") long feedback,
                        @Param("reporter") long reporter, @Param("reason") String reason,
                        @Param("supportsRating") boolean supportsRating);

    record ReportTarget(long id, long authorId, String body) {}

    @Select("""
        SELECT id,author_id,body FROM project_feedback
        WHERE workspace_id=#{space} AND author_id=#{author} AND recipient_id=#{recipient} AND reported_by=#{recipient}
        """)
    ReportTarget reportedInWorkspace(@Param("space") long space,@Param("author") long author,@Param("recipient") long recipient);

    @Select("""
        SELECT id,author_id,body FROM project_feedback WHERE id=#{feedback} AND reported_by=#{reporter}
        """)
    ReportTarget reportedPublic(@Param("feedback") long feedback,@Param("reporter") long reporter);
}
