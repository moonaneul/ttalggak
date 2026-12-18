package com.ssafy.scope.agreement;
import org.apache.ibatis.annotations.*;import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface ChangeRunMapper {
    record Run(long id,long requestedBy,Long workspaceId,Long baseRevisionId,Long workRequestId,String status,String inputHash,String resultJson,String errorCode,String requestId,String contextJson) {}
    String RUN="SELECT id,requested_by,workspace_id,base_revision_id,work_request_id,status,input_hash,result_json,error_code,request_id,context_json FROM ai_runs WHERE kind='CHANGE' ";
    @Select(RUN+"AND id=#{id}") Run find(long id);
    @Select(RUN+"AND id=#{id} FOR UPDATE") Run lock(long id);
    @Select(RUN+"AND requested_by=#{owner} AND work_request_id=#{request} ORDER BY id DESC LIMIT 1") Run latest(@Param("owner")long owner,@Param("request")long request);
    @Select("SELECT COUNT(*) FROM ai_runs WHERE kind='CHANGE' AND requested_by=#{owner} AND work_request_id=#{request} AND status IN ('PENDING','RUNNING')") int active(@Param("owner")long owner,@Param("request")long request);
    @Select("SELECT id FROM ai_runs WHERE kind='CHANGE' AND workspace_id IS NOT NULL AND base_revision_id IS NOT NULL AND work_request_id IS NOT NULL AND status='PENDING' ORDER BY id LIMIT 1") Long nextPending();
    @Insert("INSERT INTO ai_runs(created_at,requested_by,workspace_id,base_revision_id,work_request_id,kind,status,input_hash,schema_version,request_id,context_json) VALUES(UTC_TIMESTAMP(6),#{owner},#{space},#{base},#{workRequest},'CHANGE','PENDING',#{hash},'java-ai-handoff-v3.0.0',#{request},#{context})") void insertRun(@Param("owner")long owner,@Param("space")long space,@Param("base")long base,@Param("workRequest")long workRequest,@Param("hash")String hash,@Param("request")String request,@Param("context")String context);
    @Select("SELECT LAST_INSERT_ID()") long lastId();
    @Insert("INSERT INTO ai_request_snapshots(ai_run_id,request_id,schema_version,task,request_hash,context_json,evidence_manifest,request_object_key) VALUES(#{id},#{request},'java-ai-handoff-v3.0.0','CHANGE',#{hash},#{context},#{manifest},#{key})") void insertSnapshot(@Param("id")long id,@Param("request")String request,@Param("hash")String hash,@Param("context")String context,@Param("manifest")String manifest,@Param("key")String key);
    @Insert("INSERT INTO request_quotas(created_at,member_id,quota_date,operation,used_count) VALUES(UTC_TIMESTAMP(6),#{owner},UTC_DATE(),'AI_CHANGE',0) ON DUPLICATE KEY UPDATE used_count=used_count") void ensureQuota(long owner);
    @Select("SELECT used_count FROM request_quotas WHERE member_id=#{owner} AND quota_date=UTC_DATE() AND operation='AI_CHANGE' FOR UPDATE") int quota(long owner);
    @Update("UPDATE request_quotas SET used_count=used_count+1 WHERE member_id=#{owner} AND quota_date=UTC_DATE() AND operation='AI_CHANGE'") void useQuota(long owner);
    @Update("UPDATE ai_runs SET status='RUNNING' WHERE id=#{id} AND status='PENDING'") int claim(long id);
    @Update("UPDATE ai_runs SET status='FAILED',error_code='AI_EXECUTION_INTERRUPTED',completed_at=UTC_TIMESTAMP(6) WHERE kind='CHANGE' AND status='RUNNING'") int recover();
    @org.apache.ibatis.annotations.Update("UPDATE ai_runs SET model_name=#{model} WHERE id=#{id} AND status='RUNNING' AND model_name IS NULL")
    int recordInference(@org.apache.ibatis.annotations.Param("id") long id,@org.apache.ibatis.annotations.Param("model") String model);
}
