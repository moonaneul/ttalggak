package com.ssafy.scope.matching;
import java.util.List;
import org.apache.ibatis.annotations.*;import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface RecommendationMapper {
    record Run(long id,long requestedBy,long postingRevisionId,String status,String inputHash,String resultJson,String errorCode,String requestId,String contextJson) {}
    String RUN="SELECT id,requested_by,posting_revision_id,status,input_hash,result_json,error_code,request_id,context_json FROM ai_runs WHERE kind='RECOMMEND' ";
    @Select(RUN+"AND id=#{id}") Run find(long id);
    @Select(RUN+"AND id=#{id} FOR UPDATE") Run lock(long id);
    @Select("SELECT id FROM ai_runs WHERE kind='RECOMMEND' AND status='PENDING' ORDER BY id LIMIT 1") Long nextPending();
    @Select(RUN+"AND requested_by=#{owner} AND posting_revision_id=#{revision} ORDER BY id DESC LIMIT 1") Run latest(@Param("owner")long owner,@Param("revision")long revision);
    record Round(long runId, String poolIds, String aiIds, String profileIds) {}
    @Select("""
        SELECT r.id AS run_id,
               COALESCE(JSON_EXTRACT(s.evidence_manifest, '$.candidates[*].memberId'), '[]') AS pool_ids,
               COALESCE(JSON_EXTRACT(r.result_json, '$.result.candidates[*].member_id'), '[]') AS ai_ids,
               CASE WHEN r.status='FAILED' THEN COALESCE(JSON_EXTRACT(s.evidence_manifest, '$.profileOrder'), '[]')
                    ELSE '[]' END AS profile_ids
          FROM ai_runs r JOIN ai_request_snapshots s ON s.ai_run_id=r.id
         WHERE r.requested_by=#{owner} AND r.posting_revision_id=#{revision}
           AND r.kind='RECOMMEND' AND s.task='RECOMMEND'
           AND (r.status='SUCCEEDED' OR (r.status='FAILED' AND r.error_code IN
               ('MODEL_TIMEOUT','MODEL_NOT_CONFIGURED','MODEL_UNAVAILABLE','AI_SERVICE_NOT_CONFIGURED','AI_EXECUTION_INTERRUPTED')))
        """)
    List<Round> rounds(@Param("owner") long owner, @Param("revision") long revision);
    @Select("SELECT COUNT(*) FROM ai_runs WHERE kind='RECOMMEND' AND requested_by=#{owner} AND posting_revision_id=#{revision} AND status IN ('PENDING','RUNNING')") int active(@Param("owner")long owner,@Param("revision")long revision);
    @Insert("INSERT INTO ai_runs(created_at,requested_by,posting_revision_id,kind,status,input_hash,schema_version,request_id,context_json) VALUES(UTC_TIMESTAMP(6),#{owner},#{revision},'RECOMMEND','PENDING',#{hash},'java-ai-handoff-v3.0.0',#{request},#{context})") void insertRun(@Param("owner")long owner,@Param("revision")long revision,@Param("hash")String hash,@Param("request")String request,@Param("context")String context);
    @Select("SELECT LAST_INSERT_ID()") long lastId();
    @Insert("INSERT INTO ai_request_snapshots(ai_run_id,request_id,schema_version,task,request_hash,context_json,evidence_manifest,request_object_key) VALUES(#{id},#{request},'java-ai-handoff-v3.0.0','RECOMMEND',#{hash},#{context},#{manifest},#{key})") void insertSnapshot(@Param("id")long id,@Param("request")String request,@Param("hash")String hash,@Param("context")String context,@Param("manifest")String manifest,@Param("key")String key);
    @Insert("INSERT INTO request_quotas(created_at,member_id,quota_date,operation,used_count) VALUES(UTC_TIMESTAMP(6),#{owner},UTC_DATE(),'AI_RECOMMEND',0) ON DUPLICATE KEY UPDATE used_count=used_count") void ensureQuota(long owner);
    @Select("SELECT used_count FROM request_quotas WHERE member_id=#{owner} AND quota_date=UTC_DATE() AND operation='AI_RECOMMEND' FOR UPDATE") int quota(long owner);
    @Update("UPDATE request_quotas SET used_count=used_count+1 WHERE member_id=#{owner} AND quota_date=UTC_DATE() AND operation='AI_RECOMMEND'") void useQuota(long owner);
    @Update("UPDATE ai_runs SET status='RUNNING' WHERE id=#{id} AND status='PENDING'") int claim(long id);
    @Update("UPDATE ai_runs SET status='FAILED',error_code='AI_EXECUTION_INTERRUPTED',completed_at=UTC_TIMESTAMP(6) WHERE kind='RECOMMEND' AND status='RUNNING'") int recover();
    @Insert("INSERT INTO recommendation_candidates(created_at,ai_run_id,member_id,rank_no,reason_json) VALUES(UTC_TIMESTAMP(6),#{run},#{member},#{rank},#{reason})") void insertCandidate(@Param("run")long run,@Param("member")long member,@Param("rank")int rank,@Param("reason")String reason);
    @Select("SELECT COUNT(*) FROM developer_profiles p JOIN members m ON m.id=p.member_id WHERE p.member_id!=#{owner} AND p.is_public=1 AND p.matching_opt_in=1 AND p.available_for_new_work=1 AND p.is_restricted=0 AND m.status='ACTIVE' AND m.account_type='USER' AND NOT EXISTS(SELECT 1 FROM applications a WHERE a.posting_id=#{posting} AND a.applicant_id=p.member_id)") int eligibleCount(@Param("posting")long posting,@Param("owner")long owner);
}
