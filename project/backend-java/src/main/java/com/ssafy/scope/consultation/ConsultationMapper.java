package com.ssafy.scope.consultation;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;
import java.util.List;
@Mapper @Profile("db")
public interface ConsultationMapper {
    record Run(long id,long requestedBy,long draftId,String kind,String status,String inputHash,String resultJson,String errorCode,String schemaVersion,String requestId,String contextJson) {}
    record Snapshot(long aiRunId,String requestId,String schemaVersion,String task,String requestHash,String contextJson,String evidenceManifest,String requestObjectKey) {}
    record Consent(boolean granted,String policyVersion,String contentHash) {}
    String RUN="SELECT id,requested_by,draft_id,kind,status,input_hash,result_json,error_code,schema_version,request_id,context_json FROM ai_runs ";
    @Select(RUN+"WHERE id=#{id} AND kind='CONSULT'") Run find(long id);
    @Select(RUN+"WHERE id=#{id} AND kind='CONSULT' FOR UPDATE") Run lock(long id);
    @Select("SELECT id FROM ai_runs WHERE kind='CONSULT' AND status='PENDING' ORDER BY id LIMIT 1") Long nextPending();
    @Select("SELECT COUNT(*) FROM ai_runs WHERE requested_by=#{actor} AND draft_id=#{draft} AND kind='CONSULT' AND status IN ('PENDING','RUNNING')")
    int active(@Param("actor")long actor,@Param("draft")long draft);
    @Select(RUN+"WHERE requested_by=#{actor} AND draft_id=#{draft} AND kind='CONSULT' AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}")
    List<Run> list(@Param("actor")long actor,@Param("draft")long draft,@Param("cursor")Long cursor,@Param("limit")int limit);
    @Insert("INSERT INTO ai_runs(created_at,requested_by,draft_id,kind,status,input_hash,schema_version,request_id,context_json) VALUES(UTC_TIMESTAMP(6),#{actor},#{draft},'CONSULT','PENDING',#{hash},#{version},#{requestId},#{context})")
    void insert(@Param("actor")long actor,@Param("draft")long draft,@Param("hash")String hash,@Param("version")String version,@Param("requestId")String requestId,@Param("context")String context);
    @Select("SELECT LAST_INSERT_ID()") long lastInsertId();
    @Insert("INSERT INTO ai_request_snapshots(ai_run_id,request_id,schema_version,task,request_hash,context_json,evidence_manifest,request_object_key) VALUES(#{run},#{requestId},#{version},'CONSULT',#{hash},#{context},#{manifest},#{key})")
    void insertSnapshot(@Param("run")long run,@Param("requestId")String requestId,@Param("version")String version,@Param("hash")String hash,@Param("context")String context,@Param("manifest")String manifest,@Param("key")String key);
    @Select("SELECT ai_run_id,request_id,schema_version,task,request_hash,context_json,evidence_manifest,request_object_key FROM ai_request_snapshots WHERE ai_run_id=#{run}") Snapshot snapshot(long run);
    @Insert("INSERT INTO consent_events(created_at,member_id,purpose,policy_version,granted,content_hash) VALUES(UTC_TIMESTAMP(6),#{actor},#{purpose},#{version},#{granted},#{hash})")
    void appendConsent(@Param("actor")long actor,@Param("purpose")String purpose,@Param("version")String version,@Param("granted")boolean granted,@Param("hash")String hash);
    @Select("SELECT granted,policy_version,content_hash FROM consent_events WHERE member_id=#{actor} AND purpose=#{purpose} ORDER BY id DESC LIMIT 1")
    Consent latestConsent(@Param("actor")long actor,@Param("purpose")String purpose);
    @Insert("INSERT INTO consultation_turns(draft_id,ai_run_id,actor_id,turn_kind,content_json,draft_version) VALUES(#{draft},#{run},#{actor},#{kind},#{content},#{version})")
    void turn(@Param("draft")long draft,@Param("run")long run,@Param("actor")long actor,@Param("kind")String kind,@Param("content")String content,@Param("version")long version);
    @Insert("INSERT INTO request_quotas(created_at,member_id,quota_date,operation,used_count) VALUES(UTC_TIMESTAMP(6),#{actor},UTC_DATE(),'AI_CONSULT',0) ON DUPLICATE KEY UPDATE used_count=used_count") void ensureQuota(long actor);
    @Select("SELECT used_count FROM request_quotas WHERE member_id=#{actor} AND quota_date=UTC_DATE() AND operation='AI_CONSULT' FOR UPDATE") int quota(long actor);
    @Update("UPDATE request_quotas SET used_count=used_count+1 WHERE member_id=#{actor} AND quota_date=UTC_DATE() AND operation='AI_CONSULT'") void useQuota(long actor);
    @Update("UPDATE ai_runs SET status='RUNNING' WHERE id=#{id} AND status='PENDING'") int claim(long id);
    @Update("UPDATE ai_runs SET status=#{status},error_code=#{error},completed_at=UTC_TIMESTAMP(6) WHERE id=#{id} AND status IN ('PENDING','RUNNING','SUCCEEDED')")
    int terminal(@Param("id")long id,@Param("status")String status,@Param("error")String error);
    @Update("UPDATE ai_runs SET status='SUCCEEDED',result_json=#{response},error_code=NULL,completed_at=UTC_TIMESTAMP(6) WHERE id=#{id} AND status='RUNNING'") int succeed(@Param("id")long id,@Param("response")String response);
    @Update("UPDATE ai_runs SET status='FAILED',error_code='AI_EXECUTION_INTERRUPTED',completed_at=UTC_TIMESTAMP(6) WHERE kind='CONSULT' AND status='RUNNING'") int recoverInterrupted();
    @org.apache.ibatis.annotations.Update("UPDATE ai_runs SET model_name=#{model} WHERE id=#{id} AND status='RUNNING' AND model_name IS NULL")
    int recordInference(@org.apache.ibatis.annotations.Param("id") long id,@org.apache.ibatis.annotations.Param("model") String model);
}
