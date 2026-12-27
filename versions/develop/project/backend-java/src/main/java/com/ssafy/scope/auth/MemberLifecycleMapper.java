package com.ssafy.scope.auth;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper @Profile("db")
public interface MemberLifecycleMapper {
    record Blocker(long workspaceId,String phase) {}
    record Request(LocalDateTime requestedAt,LocalDateTime completedAt) {}
    @Select("SELECT w.id AS workspace_id,w.phase FROM workspaces w JOIN workspace_members m ON m.workspace_id=w.id WHERE m.member_id=#{member} AND w.phase NOT IN ('NEGOTIATION_CLOSED','CLOSED_NORMAL','CLOSED_EARLY') ORDER BY w.id")
    List<Blocker> blockers(long member);
    @Select("SELECT id FROM project_drafts WHERE owner_id=#{member} ORDER BY id FOR UPDATE") List<Long> lockDrafts(long member);
    @Select("SELECT id FROM postings WHERE (owner_id=#{member} OR id IN (SELECT posting_id FROM applications WHERE applicant_id=#{member})) ORDER BY id FOR UPDATE") List<Long> lockPostings(long member);
    @Select("SELECT id FROM invitations WHERE sender_id=#{member} OR recipient_id=#{member} ORDER BY id FOR UPDATE") List<Long> lockInvitations(long member);
    @Select("SELECT requested_at,completed_at FROM member_withdrawal_requests WHERE member_id=#{member}") Request request(long member);
    @Insert("INSERT INTO member_withdrawal_requests(member_id,requested_at) VALUES(#{member},UTC_TIMESTAMP(6)) ON DUPLICATE KEY UPDATE member_id=member_withdrawal_requests.member_id") void requestWithdrawal(long member);
    @Update("UPDATE member_withdrawal_requests SET completed_at=UTC_TIMESTAMP(6) WHERE member_id=#{member}") void completed(long member);
    @Update("UPDATE members SET nickname=#{nickname} WHERE id=#{member} AND nickname=#{expected}") int nickname(@Param("member")long member,@Param("nickname")String nickname,@Param("expected")String expected);
    @Update("UPDATE invitations SET status='CANCELED',responded_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE (sender_id=#{member} OR recipient_id=#{member}) AND status='PENDING'") void cancelInvitations(long member);
    @Update("UPDATE selection_offers o JOIN applications a ON a.id=o.application_id JOIN postings p ON p.id=o.posting_id SET o.status='CANCELED',o.responded_at=UTC_TIMESTAMP(6) WHERE (a.applicant_id=#{member} OR p.owner_id=#{member}) AND o.status='PENDING'") void cancelSelections(long member);
    @Update("UPDATE applications SET status='WITHDRAWN',close_reason='APPLICANT_WITHDREW',row_version=row_version+1 WHERE applicant_id=#{member} AND status IN ('DRAFT','SUBMITTED','RECONFIRM','OFFERED')") void withdrawApplications(long member);
    @Update("UPDATE applications a JOIN postings p ON p.id=a.posting_id SET a.status='CLOSED',a.close_reason='POSTING_CANCELED',a.row_version=a.row_version+1 WHERE p.owner_id=#{member} AND a.status IN ('DRAFT','SUBMITTED','RECONFIRM','OFFERED')") void closeApplications(long member);
    @Update("UPDATE postings SET status='CANCELED',row_version=row_version+1 WHERE owner_id=#{member} AND status IN ('DRAFT','OPEN','PAUSED','EXPIRED')") void closePostings(long member);
    @Select("SELECT id FROM postings WHERE owner_id=#{member} AND status IN ('DRAFT','OPEN','PAUSED','EXPIRED') ORDER BY id") List<Long> cancelingPostings(long member);
    @Delete("DELETE e FROM developer_experiences e JOIN developer_profiles p ON p.id=e.profile_id WHERE p.member_id=#{member}") void eraseExperiences(long member);
    @Delete("DELETE s FROM profile_skills s JOIN developer_profiles p ON p.id=s.profile_id WHERE p.member_id=#{member}") void eraseSkills(long member);
    @Update("UPDATE developer_profiles SET headline='',bio='',field='',experience_json='[]',is_public=0,matching_opt_in=0,available_for_new_work=0,row_version=row_version+1 WHERE member_id=#{member}") void eraseProfile(long member);
    @Delete("DELETE FROM member_social_accounts WHERE member_id=#{member}") void eraseSocial(long member);
    @Update("UPDATE project_drafts SET title='',content_json=JSON_OBJECT(),archived_at=COALESCE(archived_at,UTC_TIMESTAMP(6)),row_version=row_version+1 WHERE owner_id=#{member}") void eraseDrafts(long member);
    @Delete("DELETE FROM notifications WHERE recipient_id=#{member}") void eraseNotifications(long member);
    @Update("UPDATE auth_token_sessions SET revoked_at=COALESCE(revoked_at,UTC_TIMESTAMP(6)) WHERE member_id=#{member}") void revokeTokens(long member);
    @Delete("DELETE c FROM auth_refresh_credentials c JOIN auth_token_sessions s ON s.id=c.session_id WHERE s.member_id=#{member}") void eraseRefresh(long member);
    @Update("UPDATE members SET login_id=#{replacement},nickname=#{replacement},password_hash=NULL,status='WITHDRAWN',auth_version=auth_version+1,withdrawn_at=UTC_TIMESTAMP(6) WHERE id=#{member} AND status IN ('ACTIVE','RESTRICTED')") int pseudonymize(@Param("member")long member,@Param("replacement")String replacement);
    @Update("UPDATE ai_runs SET status='STALE',result_json=NULL,error_code='MEMBER_WITHDRAWN',completed_at=UTC_TIMESTAMP(6) WHERE requested_by=#{member} AND status IN ('PENDING','RUNNING','SUCCEEDED')") void invalidateAi(long member);
    @Delete("DELETE FROM idempotency_keys WHERE actor_id=#{member}") void eraseCommandResponses(long member);
    @Insert("INSERT INTO privacy_retention_reviews(member_id,created_at,reason) VALUES(#{member},UTC_TIMESTAMP(6),'IMMUTABLE_TRADE_AND_AI_SOURCE_POLICY_REVIEW') ON DUPLICATE KEY UPDATE member_id=privacy_retention_reviews.member_id") void retentionReview(long member);
}
