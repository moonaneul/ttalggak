package com.ssafy.scope.agreement;

import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper
@Profile("db")
public interface NegotiationMapper {
    @Update("""
        UPDATE workspaces SET phase='NEGOTIATION_CLOSED', closed_at=UTC_TIMESTAMP(6), state_epoch=state_epoch+1
        WHERE id=#{id} AND phase='NEGOTIATING' AND current_revision_id IS NULL
          AND closed_at IS NULL AND state_epoch=#{epoch}
        """)
    int close(@Param("id") long id, @Param("epoch") long epoch);

    @Update("""
        UPDATE selection_offers SET released_at=UTC_TIMESTAMP(6)
        WHERE id=#{offer} AND posting_id=#{posting} AND application_id=#{app}
          AND status='ACCEPTED' AND released_at IS NULL
        """)
    int release(@Param("offer") long offer, @Param("posting") long posting, @Param("app") long app);

    @Update("""
        UPDATE applications SET status='CLOSED', close_reason='NEGOTIATION_CLOSED', row_version=row_version+1
        WHERE id=#{app} AND status='ACCEPTED'
        """)
    int closeApplication(long app);

    @Update("""
        UPDATE postings SET row_version=row_version+1, status=CASE
          WHEN recruit_deadline<=UTC_TIMESTAMP(6) THEN 'EXPIRED'
          WHEN is_restricted=1 OR NOT EXISTS(SELECT 1 FROM members m WHERE m.id=postings.owner_id AND m.status='ACTIVE') THEN 'PAUSED'
          ELSE 'OPEN' END
        WHERE id=#{posting} AND status='MATCHED'
        """)
    int restore(long posting);

    @Select("SELECT status FROM postings WHERE id=#{posting}")
    String postingStatus(long posting);

    @Insert("""
        INSERT INTO audit_events(created_at,actor_id,workspace_id,event_key,event_type,target_kind,target_id,details_json,request_id)
        VALUES(UTC_TIMESTAMP(6),#{actor},#{id},CONCAT('NEGOTIATION_CLOSED:',#{id}),'NEGOTIATION_CLOSED',
               'WORKSPACE',#{id},JSON_OBJECT('reason',#{reason}),#{requestId})
        """)
    void audit(@Param("actor") long actor, @Param("id") long id,
               @Param("reason") String reason, @Param("requestId") String requestId);

    @Insert("""
        INSERT INTO notifications(created_at,recipient_id,event_key,target_kind,target_id)
        VALUES(UTC_TIMESTAMP(6),#{recipient},CONCAT('NEGOTIATION_CLOSED:',#{id}),'WORKSPACE',#{id})
        """)
    void notifyOther(@Param("recipient") long recipient, @Param("id") long id);
}
