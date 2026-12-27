package com.ssafy.scope.matching;
import java.time.*;import java.util.List;
import org.apache.ibatis.annotations.*;import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface MatchingMapper {
    record Posting(long id,long ownerId,long revisionId,long rowVersion,String status,boolean isRestricted,LocalDateTime recruitDeadline,LocalDateTime dbNow) {}
    @Select("SELECT id,owner_id,current_revision_id AS revision_id,row_version,status,is_restricted,recruit_deadline,UTC_TIMESTAMP(6) AS db_now FROM postings WHERE id=#{id} AND deleted_at IS NULL FOR UPDATE") Posting lockPosting(long id);
    @Select("SELECT posting_id FROM posting_revisions WHERE id=#{id}") Long postingForRevision(long id);
    @Select("SELECT kind FROM ai_runs WHERE id=#{id}") String runKind(long id);
    record PoolRow(long profileId, long memberId, String skills, String title, String summary) {}
    String ELIGIBLE = com.ssafy.scope.profile.ProfileMapper.VISIBLE + """
          AND p.available_for_new_work=1 AND p.member_id != #{owner}
          AND NOT EXISTS(SELECT 1 FROM applications a WHERE a.posting_id=#{posting} AND a.applicant_id=p.member_id)
          AND (SELECT c.granted=1 AND c.policy_version=#{version} AND c.content_hash=#{publicHash}
               FROM consent_events c WHERE c.member_id=p.member_id AND c.purpose='PROFILE_PUBLIC' ORDER BY c.id DESC LIMIT 1)
          AND (SELECT c.granted=1 AND c.policy_version=#{version} AND c.content_hash=#{aiHash}
               FROM consent_events c WHERE c.member_id=p.member_id AND c.purpose='AI_RECOMMENDATION' ORDER BY c.id DESC LIMIT 1)
          """;
    @Select("SELECT COUNT(*) " + ELIGIBLE)
    int eligibleProfiles(@Param("posting") long posting, @Param("owner") long owner, @Param("version") String version,
                         @Param("publicHash") String publicHash, @Param("aiHash") String aiHash);
    @Select("""
        SELECT q.id AS profile_id, q.member_id,
          (SELECT GROUP_CONCAT(s.code SEPARATOR ' ') FROM profile_skills ps JOIN skills s ON s.id=ps.skill_id
             WHERE ps.profile_id=q.id) AS skills, e.title, e.summary
        FROM (SELECT p.id, p.member_id
        """ + ELIGIBLE + """
              AND p.id < #{before} ORDER BY p.id DESC LIMIT 128) q
        LEFT JOIN developer_experiences e ON e.profile_id=q.id
        ORDER BY q.id DESC, e.id DESC
        """)
    List<PoolRow> profilePage(@Param("posting") long posting, @Param("owner") long owner, @Param("before") long before,
                              @Param("version") String version, @Param("publicHash") String publicHash, @Param("aiHash") String aiHash);
    record InvitationRow(long id,long senderId,long recipientId,long postingId,Long postingRevisionId,Long aiRunId,String message,int responseHours,LocalDateTime expiresAt,String status,long rowVersion,String recipientNickname) {}
    String INV_COLUMNS="SELECT id,sender_id,recipient_id,posting_id,posting_revision_id,ai_run_id,message,response_hours,expires_at,status,row_version, ";
    String INV_FROM=" FROM invitations WHERE kind='SUPPORT' ";
    String INV=INV_COLUMNS+"NULL AS recipient_nickname"+INV_FROM;
    String INV_VIEW=INV_COLUMNS + """
        (SELECT nickname FROM members WHERE members.id=invitations.recipient_id AND status!='WITHDRAWN') AS recipient_nickname
        """ + INV_FROM;
    @Select(INV_VIEW+"AND id=#{id}") InvitationRow invitation(long id);
    @Select(INV+"AND id=#{id} FOR UPDATE") InvitationRow lockInvitation(long id);
    @Select(INV+"AND posting_id=#{posting} AND recipient_id=#{recipient} AND status='PENDING' LIMIT 1 FOR UPDATE") InvitationRow pending(@Param("posting")long posting,@Param("recipient")long recipient);
    @Select(INV_VIEW + """
        AND ((#{box}='RECEIVED' AND recipient_id=#{actor}) OR (#{box}='SENT' AND sender_id=#{actor}))
        AND (#{posting} IS NULL OR posting_id=#{posting})
        AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}
        """)
    List<InvitationRow> invitations(@Param("actor") long actor, @Param("box") String box,
            @Param("posting") Long posting, @Param("cursor") Long cursor, @Param("limit") int limit);
    @Insert("INSERT INTO invitations(created_at,kind,sender_id,recipient_id,posting_id,posting_revision_id,ai_run_id,sender_side,status,expires_at,message,response_hours,row_version) VALUES(UTC_TIMESTAMP(6),'SUPPORT',#{sender},#{recipient},#{posting},#{revision},#{run},'CLIENT','PENDING',#{expires},#{message},#{hours},1)")
    void insertInvitation(@Param("sender")long sender,@Param("recipient")long recipient,@Param("posting")long posting,@Param("revision")long revision,@Param("run")Long run,@Param("expires")LocalDateTime expires,@Param("message")String message,@Param("hours")int hours);
    @Select("SELECT LAST_INSERT_ID()") long lastId();
    @Update("UPDATE invitations SET expires_at=#{expires},response_hours=#{hours},row_version=row_version+1 WHERE id=#{id} AND status='PENDING' AND expires_at>UTC_TIMESTAMP(6) AND row_version=#{version}") int adjust(@Param("id")long id,@Param("version")long version,@Param("expires")LocalDateTime expires,@Param("hours")int hours);
    @Update("UPDATE invitations SET status=#{status},responded_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE id=#{id} AND status='PENDING' AND expires_at>UTC_TIMESTAMP(6) AND row_version=#{version}") int respond(@Param("id")long id,@Param("version")long version,@Param("status")String status);
    @Update("UPDATE invitations i JOIN postings p ON p.id=i.posting_id SET i.status='EXPIRED',i.responded_at=UTC_TIMESTAMP(6),i.row_version=i.row_version+1 WHERE i.id=#{id} AND i.kind='SUPPORT' AND i.status='PENDING' AND (i.expires_at<=UTC_TIMESTAMP(6) OR p.recruit_deadline<=UTC_TIMESTAMP(6) OR p.status!='OPEN' OR p.is_restricted=1 OR NOT(i.posting_revision_id <=> p.current_revision_id))") int expireOne(long id);
    @Select("SELECT DISTINCT i.posting_id FROM invitations i JOIN postings p ON p.id=i.posting_id WHERE i.kind='SUPPORT' AND i.status='PENDING' AND (i.expires_at<=UTC_TIMESTAMP(6) OR p.recruit_deadline<=UTC_TIMESTAMP(6) OR p.status!='OPEN' OR p.is_restricted=1 OR NOT(i.posting_revision_id <=> p.current_revision_id)) ORDER BY i.posting_id LIMIT 100") List<Long> duePostings();
    @Select("""
        SELECT DISTINCT posting_id FROM invitations WHERE kind='SUPPORT' AND status='PENDING'
          AND ((#{box}='SENT' AND sender_id=#{actor}) OR (#{box}='RECEIVED' AND recipient_id=#{actor}))
          AND (#{posting} IS NULL OR posting_id=#{posting}) ORDER BY posting_id
        """)
    List<Long> actorPostingIds(@Param("actor") long actor, @Param("box") String box, @Param("posting") Long posting);
    @Update("UPDATE invitations i JOIN postings p ON p.id=i.posting_id SET i.status='EXPIRED',i.responded_at=UTC_TIMESTAMP(6),i.row_version=i.row_version+1 WHERE i.posting_id=#{posting} AND i.kind='SUPPORT' AND i.status='PENDING' AND (i.expires_at<=UTC_TIMESTAMP(6) OR p.recruit_deadline<=UTC_TIMESTAMP(6) OR p.status!='OPEN' OR p.is_restricted=1 OR NOT(i.posting_revision_id <=> p.current_revision_id))") int expirePosting(long posting);
    record ApplicationRow(long id,long postingId,long applicantId,long revisionId,long postingRevisionId,Long sourceInvitationId,String entryRoute,String status,long rowVersion,long quoteAmount,int durationDays,LocalDate availableStart,String scopeJson,String profileSnapshotJson,String snapshotHash,LocalDateTime submittedAt,String applicantNickname,String closeReason) {}
    record CandidateActivity(long memberId, Long invitationId, String invitationStatus, Long applicationId, String applicationStatus) {}
    @Select("""
        <script>
        SELECT m.id AS member_id, i.id AS invitation_id,
            CASE WHEN i.status='PENDING' AND (i.expires_at &lt;= UTC_TIMESTAMP(6)
                 OR p.recruit_deadline &lt;= UTC_TIMESTAMP(6) OR p.status!='OPEN' OR p.is_restricted=1
                 OR NOT(i.posting_revision_id &lt;=> p.current_revision_id))
                 THEN 'EXPIRED' ELSE i.status END AS invitation_status,
            a.id AS application_id, a.status AS application_status
        FROM members m
        JOIN postings p ON p.id=#{posting} AND p.owner_id=#{owner}
        LEFT JOIN invitations i ON i.id=(
            SELECT request.id FROM invitations request
            WHERE request.kind='SUPPORT' AND request.posting_id=p.id
              AND request.sender_id=p.owner_id AND request.recipient_id=m.id
            ORDER BY request.id DESC LIMIT 1)
        LEFT JOIN applications a ON a.posting_id=p.id AND a.applicant_id=m.id AND a.status!='DRAFT'
        WHERE m.id IN
        <foreach collection="members" item="member" open="(" close=")" separator=",">#{member}</foreach>
        </script>
        """)
    List<CandidateActivity> candidateActivity(@Param("posting") long posting, @Param("owner") long owner,
            @Param("members") List<Long> members);
    String APP = """
            SELECT a.id,a.posting_id,a.applicant_id,a.current_revision_id AS revision_id,
                r.posting_revision_id,a.source_invitation_id,a.entry_route,a.status,a.row_version,
                CAST(r.quote_amount AS SIGNED) AS quote_amount,r.duration_days,r.available_start,
                r.scope_json,r.profile_snapshot_json,r.snapshot_hash,r.submitted_at,
                NULL AS applicant_nickname,a.close_reason
            FROM applications a JOIN application_revisions r ON r.application_id=a.id AND r.id=a.current_revision_id
            """;
    record ApplicationListRow(long id, long postingId, long applicantId, long revisionId, long postingRevisionId,
            String entryRoute, String status, long rowVersion, long quoteAmount, int durationDays, LocalDate availableStart,
            LocalDateTime submittedAt, String applicantNickname, String closeReason, Long offerId, LocalDateTime offerExpiresAt) {}

    String APP_LIST_FIELDS = """
            SELECT a.id,a.posting_id,a.applicant_id,a.current_revision_id AS revision_id,
                r.posting_revision_id,a.entry_route,a.status,a.row_version,
                CAST(r.quote_amount AS SIGNED) AS quote_amount,r.duration_days,r.available_start,r.submitted_at,
            """;
    String APP_LIST_FROM = """
                a.close_reason,o.id AS offer_id,o.expires_at AS offer_expires_at
            FROM applications a
            JOIN application_revisions r ON r.application_id=a.id AND r.id=a.current_revision_id
            JOIN postings p ON p.id=a.posting_id
            JOIN members developer ON developer.id=a.applicant_id
            JOIN members owner ON owner.id=p.owner_id
            LEFT JOIN selection_offers o ON o.active_posting_id=p.id AND o.application_id=a.id
                AND o.status='PENDING' AND o.expires_at>UTC_TIMESTAMP(6)
                AND a.status='SUBMITTED' AND o.application_revision_id=r.id
                AND o.posting_revision_id=r.posting_revision_id AND o.posting_revision_id=p.current_revision_id
                AND p.status IN ('OPEN','EXPIRED') AND p.is_restricted=0
                AND owner.status='ACTIVE' AND developer.status='ACTIVE'
            """;
    String APP_LIST_PAGE = "AND a.status!='DRAFT' AND (#{cursor} IS NULL OR a.id<#{cursor}) ORDER BY a.id DESC LIMIT #{limit}";
    @Select(APP+"WHERE a.id=#{id}") ApplicationRow application(long id);
    @Select("SELECT COUNT(*) FROM applications WHERE posting_id=#{posting} AND applicant_id=#{applicant}") int applicationExists(@Param("posting")long posting,@Param("applicant")long applicant);
    @Insert("INSERT INTO applications(created_at,posting_id,applicant_id,status,source_invitation_id,entry_route,row_version) VALUES(UTC_TIMESTAMP(6),#{posting},#{applicant},'DRAFT',#{invite},#{route},0)") void insertApplication(@Param("posting")long posting,@Param("applicant")long applicant,@Param("invite")Long invite,@Param("route")String route);
    @Insert("INSERT INTO application_revisions(created_at,posting_id,application_id,posting_revision_id,revision_no,quote_amount,duration_days,available_start,scope_json,profile_snapshot_json,snapshot_hash,submitted_at) VALUES(UTC_TIMESTAMP(6),#{posting},#{application},#{postingRevision},1,#{amount},#{days},#{start},#{scope},#{profile},#{hash},UTC_TIMESTAMP(6))")
    void insertApplicationRevision(@Param("posting")long posting,@Param("application")long application,@Param("postingRevision")long postingRevision,@Param("amount")long amount,@Param("days")int days,@Param("start")LocalDate start,@Param("scope")String scope,@Param("profile")String profile,@Param("hash")String hash);
    @Insert("INSERT INTO application_item_answers(posting_id,posting_revision_id,application_revision_id,posting_item_id,answer_state,answer_text) VALUES(#{posting},#{postingRevision},#{revision},#{item},#{state},#{text})") void insertAnswer(@Param("posting")long posting,@Param("postingRevision")long postingRevision,@Param("revision")long revision,@Param("item")long item,@Param("state")String state,@Param("text")String text);
    @Update("UPDATE applications a JOIN postings p ON p.id=a.posting_id JOIN members m ON m.id=p.owner_id SET a.current_revision_id=#{revision},a.status='SUBMITTED',a.row_version=1 WHERE a.id=#{id} AND a.status='DRAFT' AND a.current_revision_id IS NULL AND p.status='OPEN' AND p.is_restricted=0 AND p.recruit_deadline>UTC_TIMESTAMP(6) AND m.status='ACTIVE' AND m.account_type='USER'") int submitApplication(@Param("id")long id,@Param("revision")long revision);
    @Select(APP_LIST_FIELDS + "IF(developer.status='WITHDRAWN',NULL,developer.nickname) AS applicant_nickname, "
            + APP_LIST_FROM + "WHERE a.posting_id=#{posting} " + APP_LIST_PAGE)
    List<ApplicationListRow> receivedApplications(@Param("posting") long posting, @Param("cursor") Long cursor,
            @Param("limit") int limit);

    @Select(APP_LIST_FIELDS + "NULL AS applicant_nickname, " + APP_LIST_FROM + "WHERE a.applicant_id=#{actor} " + APP_LIST_PAGE)
    List<ApplicationListRow> myApplications(@Param("actor") long actor, @Param("cursor") Long cursor,
            @Param("limit") int limit);
}
