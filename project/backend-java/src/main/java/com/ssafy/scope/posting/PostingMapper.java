package com.ssafy.scope.posting;
import java.time.*;
import java.util.List;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface PostingMapper {
    record Row(long id,long ownerId,long revisionId,int revisionNo,long rowVersion,String effectiveStatus,String nickname,String title,String serviceType,String developmentType,String budgetType,Long budgetMin,String deadlineMode,LocalDate desiredCompletionDate,LocalDateTime recruitDeadline,String snapshotHash,String publicScopeJson) {}
    record ApplicantTotal(long postingId,long applicantCount) {}
    @Select("""
        <script>
        SELECT posting_id, COUNT(DISTINCT applicant_id) AS applicant_count
        FROM applications
        WHERE status NOT IN ('DRAFT','WITHDRAWN') AND posting_id IN
        <foreach collection="ids" item="id" open="(" close=")" separator=",">#{id}</foreach>
        GROUP BY posting_id
        </script>
        """)
    List<ApplicantTotal> applicantTotals(@Param("ids") List<Long> ids);

    record ItemRow(long id,String itemKey,String itemType,String audience,String title,String requirementText,String knowledgeState,String scopeState) {}
    String SELECT="SELECT p.id,p.owner_id,r.id AS revision_id,r.revision_no,p.row_version,CASE WHEN p.status='OPEN' AND UTC_TIMESTAMP(6)>=p.recruit_deadline THEN 'EXPIRED' ELSE p.status END AS effective_status,m.nickname,r.title,r.service_type,r.development_type,r.budget_type,CAST(r.budget_min AS SIGNED) AS budget_min,r.deadline_mode,r.desired_completion_date,p.recruit_deadline,r.snapshot_hash,r.public_scope_json FROM postings p JOIN posting_revisions r ON r.posting_id=p.id AND r.id=p.current_revision_id JOIN members m ON m.id=p.owner_id ";
    String PUBLIC=" p.deleted_at IS NULL AND p.is_restricted=0 AND m.status='ACTIVE' AND m.account_type='USER' AND p.status!='DRAFT' ";
    @Select(SELECT+"WHERE p.id=#{id} AND "+PUBLIC) Row publicDetail(long id);
    @Select(SELECT+"WHERE p.id=#{id} AND p.owner_id=#{owner}") Row owned(@Param("id")long id,@Param("owner")long owner);
    @Select("""
        <script>
        """ + SELECT + "WHERE " + PUBLIC + """
        <choose>
          <when test="status == 'ENDED'">
            AND (p.status = 'EXPIRED' OR (p.status = 'OPEN' AND p.recruit_deadline &lt;= UTC_TIMESTAMP(6))
              OR (p.status = 'MATCHED' AND NOT EXISTS (
                SELECT 1 FROM selection_offers o JOIN workspaces w ON w.source_offer_id = o.id
                WHERE o.posting_id = p.id AND w.current_revision_id IS NOT NULL
              )))
          </when>
          <otherwise>AND p.status = 'OPEN' AND p.recruit_deadline &gt; UTC_TIMESTAMP(6)</otherwise>
        </choose>
        <if test="cursor != null">
          <choose>
            <when test="sort == 'DEADLINE'">
              AND (p.recruit_deadline &gt; #{cursorDeadline} OR (p.recruit_deadline = #{cursorDeadline} AND p.id &lt; #{cursor}))
            </when>
            <otherwise>AND p.id &lt; #{cursor}</otherwise>
          </choose>
        </if>
        <if test="q != null">
          AND (r.title LIKE #{q} ESCAPE '!' OR JSON_UNQUOTE(JSON_EXTRACT(r.public_scope_json,'$.brief')) LIKE #{q} ESCAPE '!'
            OR EXISTS(SELECT 1 FROM posting_items i WHERE i.posting_revision_id=r.id AND i.scope_state &lt;&gt; 'EXCLUDED'
              AND (i.title LIKE #{q} ESCAPE '!' OR i.requirement_text LIKE #{q} ESCAPE '!')))
        </if>
        <choose>
          <when test="sort == 'DEADLINE'">ORDER BY p.recruit_deadline ASC, p.id DESC</when>
          <otherwise>ORDER BY p.id DESC</otherwise>
        </choose>
        LIMIT #{limit}
        </script>
        """)
    List<Row> search(@Param("q") String q, @Param("cursor") Long cursor,
        @Param("limit") int limit, @Param("status") String status,@Param("sort") String sort,
        @Param("cursorDeadline") LocalDateTime cursorDeadline);
    @Select(SELECT+"WHERE p.owner_id=#{owner} AND p.deleted_at IS NULL AND (#{cursor} IS NULL OR p.id<#{cursor}) ORDER BY p.id DESC LIMIT #{limit}")
    List<Row> mine(@Param("owner")long owner,@Param("cursor")Long cursor,@Param("limit")int limit);
    @Select("SELECT id,item_key,item_type,audience,title,requirement_text,knowledge_state,scope_state FROM posting_items WHERE posting_revision_id=#{revision} ORDER BY id") List<ItemRow> items(long revision);
    @Insert("INSERT INTO postings(created_at,owner_id,draft_id,status,recruit_deadline,row_version) VALUES(UTC_TIMESTAMP(6),#{owner},#{draft},'DRAFT',#{deadline},0)")
    void insertPosting(@Param("owner")long owner,@Param("draft")long draft,@Param("deadline")LocalDateTime deadline);
    @Select("SELECT LAST_INSERT_ID()") long lastId();
    @Insert("INSERT INTO posting_revisions(created_at,posting_id,revision_no,title,service_type,development_type,budget_type,budget_min,budget_max,public_scope_json,snapshot_hash,deadline_mode,desired_completion_date) VALUES(UTC_TIMESTAMP(6),#{posting},1,#{title},'WEB','NEW',#{budget},#{amount},#{amount},#{snapshot},#{hash},#{mode},#{date})")
    void insertRevision(@Param("posting")long posting,@Param("title")String title,@Param("budget")String budget,@Param("amount")Long amount,@Param("snapshot")String snapshot,@Param("hash")String hash,@Param("mode")String mode,@Param("date")LocalDate date);
    @Insert("INSERT INTO posting_items(posting_id,posting_revision_id,item_key,item_type,audience,title,requirement_text,knowledge_state,scope_state) VALUES(#{posting},#{revision},#{key},#{kind},#{audience},#{title},#{text},#{knowledge},#{scope})")
    void insertItem(@Param("posting")long posting,@Param("revision")long revision,@Param("key")String key,@Param("kind")String kind,@Param("audience")String audience,@Param("title")String title,@Param("text")String text,@Param("knowledge")String knowledge,@Param("scope")String scope);
    @Update("UPDATE postings SET current_revision_id=#{revision},status='OPEN',row_version=1 WHERE id=#{id} AND current_revision_id IS NULL AND status='DRAFT'") int open(@Param("id")long id,@Param("revision")long revision);
}
