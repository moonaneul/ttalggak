package com.ssafy.scope.matching;
import java.time.*;import java.util.List;
import org.apache.ibatis.annotations.*;import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface LifecycleMapper {
 @Select("SELECT COUNT(*) FROM applications WHERE posting_id=#{posting}") int applicationCount(long posting);
 @Update("UPDATE postings SET deleted_at=UTC_TIMESTAMP(6),status='CANCELED',row_version=row_version+1 WHERE id=#{posting} AND row_version=#{version} AND deleted_at IS NULL") int softDelete(@Param("posting")long posting,@Param("version")long version);
 record PostingRevision(long id,int revisionNo,String snapshotHash,String publicScopeJson) {}
 @Select("SELECT id,revision_no,snapshot_hash,public_scope_json FROM posting_revisions WHERE posting_id=#{posting} AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}") List<PostingRevision> postingHistory(@Param("posting")long posting,@Param("cursor")Long cursor,@Param("limit")int limit);
 @Select("SELECT id,revision_no,snapshot_hash,public_scope_json FROM posting_revisions WHERE id=#{id} AND posting_id=#{posting}") PostingRevision postingRevision(@Param("posting")long posting,@Param("id")long id);
 @Select("SELECT COALESCE(MAX(revision_no),0)+1 FROM posting_revisions WHERE posting_id=#{posting}") int nextPostingRevision(long posting);
 @Select("SELECT COUNT(*) FROM selection_offers WHERE posting_id=#{posting} AND released_at IS NULL AND (status='ACCEPTED' OR (status='PENDING' AND expires_at>UTC_TIMESTAMP(6)))") int activeSelection(long posting);
 @Select("SELECT COUNT(*) FROM workspaces w JOIN selection_offers o ON o.id=w.source_offer_id WHERE o.posting_id=#{posting} AND w.phase<>'NEGOTIATION_CLOSED'") int postingWorkspaces(long posting);
 @Select("SELECT COUNT(*) FROM selection_offers WHERE application_id=#{app} AND released_at IS NULL AND (status='ACCEPTED' OR (status='PENDING' AND expires_at>UTC_TIMESTAMP(6)))") int selectedApplication(long app);
 @Insert("INSERT INTO posting_revisions(created_at,posting_id,revision_no,title,service_type,development_type,budget_type,budget_min,budget_max,public_scope_json,snapshot_hash,deadline_mode,desired_completion_date) VALUES(UTC_TIMESTAMP(6),#{posting},#{number},#{title},'WEB','NEW',#{budget},#{amount},#{amount},#{snapshot},#{hash},#{mode},#{date})") void postingRevisionCreate(@Param("posting")long posting,@Param("number")int number,@Param("title")String title,@Param("budget")String budget,@Param("amount")Long amount,@Param("snapshot")String snapshot,@Param("hash")String hash,@Param("mode")String mode,@Param("date")LocalDate date);
 @Update("UPDATE postings SET current_revision_id=#{revision},status=#{status},recruit_deadline=#{deadline},row_version=row_version+1 WHERE id=#{posting} AND current_revision_id=#{previous} AND row_version=#{version}") int postingAdvance(@Param("posting")long posting,@Param("previous")long previous,@Param("version")long version,@Param("revision")long revision,@Param("status")String status,@Param("deadline")LocalDateTime deadline);
 @Update("UPDATE applications SET status='RECONFIRM',close_reason=NULL,row_version=row_version+1 WHERE posting_id=#{posting} AND (status IN ('SUBMITTED','RECONFIRM','OFFERED') OR (#{reopen}=1 AND status='CLOSED' AND close_reason='POSTING_CANCELED'))") int reconfirm(@Param("posting")long posting,@Param("reopen")boolean reopen);
 @Update("UPDATE applications SET status='CLOSED',close_reason='POSTING_CANCELED',row_version=row_version+1 WHERE posting_id=#{posting} AND status IN ('SUBMITTED','RECONFIRM','OFFERED')") int closeApplications(long posting);
 @Update("UPDATE invitations SET status=CASE WHEN expires_at<=UTC_TIMESTAMP(6) THEN 'EXPIRED' ELSE 'CANCELED' END,responded_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE posting_id=#{posting} AND status='PENDING'") int invalidateInvitations(long posting);
 @Update("UPDATE selection_offers SET status=CASE WHEN expires_at<=UTC_TIMESTAMP(6) THEN 'EXPIRED' ELSE 'CANCELED' END,responded_at=UTC_TIMESTAMP(6) WHERE posting_id=#{posting} AND status='PENDING'") int invalidateOffers(long posting);
 @Update("UPDATE ai_runs r LEFT JOIN posting_revisions p ON p.id=r.posting_revision_id LEFT JOIN application_revisions a ON a.id=r.application_revision_id SET r.status='STALE',r.error_code='POSTING_CHANGED',r.completed_at=UTC_TIMESTAMP(6) WHERE (p.posting_id=#{posting} OR a.posting_id=#{posting}) AND r.kind IN ('RECOMMEND','COMPARE') AND r.status IN ('PENDING','RUNNING','SUCCEEDED')") int invalidatePostingAi(long posting);
 @Update("UPDATE ai_runs r JOIN posting_revisions p ON p.id=r.posting_revision_id SET r.status='STALE',r.error_code='CANDIDATE_CHANGED',r.completed_at=UTC_TIMESTAMP(6) WHERE p.posting_id=#{posting} AND r.kind='RECOMMEND' AND r.status IN ('PENDING','RUNNING','SUCCEEDED')") int invalidateRecommendations(long posting);
 @Select("SELECT close_reason FROM applications WHERE id=#{id}") String closeReason(long id);
 @Select("SELECT COALESCE(MAX(revision_no),0)+1 FROM application_revisions WHERE application_id=#{app}") int nextApplicationRevision(long app);
 @Insert("INSERT INTO application_revisions(created_at,posting_id,application_id,posting_revision_id,revision_no,quote_amount,duration_days,available_start,scope_json,profile_snapshot_json,snapshot_hash,submitted_at) VALUES(UTC_TIMESTAMP(6),#{posting},#{app},#{postingRevision},#{number},#{amount},#{days},#{start},#{scope},#{profile},#{hash},UTC_TIMESTAMP(6))") void applicationRevisionCreate(@Param("posting")long posting,@Param("app")long app,@Param("postingRevision")long postingRevision,@Param("number")int number,@Param("amount")long amount,@Param("days")int days,@Param("start")LocalDate start,@Param("scope")String scope,@Param("profile")String profile,@Param("hash")String hash);
 @Update("UPDATE applications SET current_revision_id=#{revision},status='SUBMITTED',close_reason=NULL,row_version=row_version+1 WHERE id=#{id} AND current_revision_id=#{old} AND row_version=#{version} AND status IN ('SUBMITTED','RECONFIRM')") int applicationAdvance(@Param("id")long id,@Param("old")long old,@Param("version")long version,@Param("revision")long revision);
 @Update("UPDATE applications SET status='WITHDRAWN',close_reason='APPLICANT_WITHDREW',row_version=row_version+1 WHERE id=#{id} AND current_revision_id=#{revision} AND row_version=#{version} AND status IN ('SUBMITTED','RECONFIRM')") int withdraw(@Param("id")long id,@Param("revision")long revision,@Param("version")long version);
 record RevisionRef(long id,int revisionNo) {}
 @Select("""
     SELECT id,revision_no FROM application_revisions WHERE application_id=#{app}
       AND (#{revision} IS NULL OR id=#{revision})
       AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}
     """)
 List<RevisionRef> applicationHistory(@Param("app") long app, @Param("revision") Long revision,
         @Param("cursor") Long cursor, @Param("limit") int limit);
 String HISTORY_APP="SELECT a.id,a.posting_id,a.applicant_id,r.id AS revision_id,r.posting_revision_id,a.source_invitation_id,a.entry_route,a.status,a.row_version,CAST(r.quote_amount AS SIGNED) AS quote_amount,r.duration_days,r.available_start,r.scope_json,r.profile_snapshot_json,r.snapshot_hash,r.submitted_at,NULL AS applicant_nickname,a.close_reason FROM applications a JOIN application_revisions r ON r.application_id=a.id AND r.posting_id=a.posting_id ";
 @Select(HISTORY_APP+"WHERE a.id=#{app} AND r.id=#{revision}") MatchingMapper.ApplicationRow applicationRevision(@Param("app")long app,@Param("revision")long revision);
 @Insert("INSERT INTO audit_events(created_at,actor_id,event_key,event_type,target_kind,target_id,details_json,request_id) VALUES(UTC_TIMESTAMP(6),#{actor},#{event},#{type},#{kind},#{id},#{details},#{event})") void audit(@Param("actor")long actor,@Param("event")String event,@Param("type")String type,@Param("kind")String kind,@Param("id")long id,@Param("details")String details);
 @Select("SELECT LAST_INSERT_ID()") long lastId();
}
