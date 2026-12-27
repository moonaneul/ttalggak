package com.ssafy.scope.notification.persistence;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper @Profile("db")
public interface NotificationMapper {
    record Row(long id, String eventKey, String targetKind, Long targetId, LocalDateTime createdAt, LocalDateTime readAt) {}
    @Insert("""
        INSERT INTO notifications(created_at,recipient_id,event_key,target_kind,target_id)
        VALUES(UTC_TIMESTAMP(6),#{recipient},#{event},#{kind},#{target})
        ON DUPLICATE KEY UPDATE id=notifications.id
        """)
    void enqueue(@Param("recipient") long recipient, @Param("event") String event,
                 @Param("kind") String kind, @Param("target") long target);
    @Insert("""
        INSERT INTO notifications(created_at,recipient_id,event_key,target_kind,target_id)
        SELECT UTC_TIMESTAMP(6),a.applicant_id,#{event},'POSTING',#{posting}
        FROM applications a WHERE a.posting_id=#{posting}
        GROUP BY a.applicant_id
        ON DUPLICATE KEY UPDATE id=notifications.id
        """)
    void applicants(@Param("posting") long posting,@Param("event") String event);
    @Insert("""
        INSERT INTO notifications(created_at,recipient_id,event_key,target_kind,target_id)
        SELECT UTC_TIMESTAMP(6),a.applicant_id,#{event},'APPLICATION',a.id
        FROM applications a WHERE a.posting_id=#{posting} AND a.status='RECONFIRM'
        ON DUPLICATE KEY UPDATE id=notifications.id
        """)
    void applicantsAwaitingReconfirmation(@Param("posting") long posting, @Param("event") String event);
    @Insert("""
        INSERT INTO notifications(created_at,recipient_id,event_key,target_kind,target_id)
        SELECT UTC_TIMESTAMP(6),a.applicant_id,#{event},'APPLICATION',a.id
        FROM applications a WHERE a.posting_id=#{posting} AND a.status='CLOSED' AND a.close_reason='NOT_SELECTED'
        ON DUPLICATE KEY UPDATE id=notifications.id
        """)
    void applicantsNotSelected(@Param("posting") long posting, @Param("event") String event);
    @Select("SELECT COUNT(*) FROM notifications WHERE recipient_id=#{member} AND read_at IS NULL")
    long unreadCount(@Param("member") long member);

    @Select("SELECT id,event_key,target_kind,target_id,created_at,read_at FROM notifications WHERE recipient_id=#{member} AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}")
    List<Row> list(@Param("member")long member,@Param("cursor")Long cursor,@Param("limit")int limit);
    String OWNED_IDS = """
        WHERE recipient_id=#{member} AND id IN
        <foreach collection="ids" item="id" open="(" close=")" separator=",">#{id}</foreach>
        """;

    @Select("<script>SELECT id FROM notifications " + OWNED_IDS + " ORDER BY id FOR UPDATE</script>")
    List<Long> lockOwned(@Param("member") long member, @Param("ids") List<Long> ids);

    @Update("<script>UPDATE notifications SET read_at=UTC_TIMESTAMP(6) " + OWNED_IDS
            + " AND read_at IS NULL</script>")
    void readOwned(@Param("member") long member, @Param("ids") List<Long> ids);
}
