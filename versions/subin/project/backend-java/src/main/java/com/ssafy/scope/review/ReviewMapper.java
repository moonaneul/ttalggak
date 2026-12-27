package com.ssafy.scope.review;
import java.time.LocalDateTime;import java.util.List;
import org.apache.ibatis.annotations.*;import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface ReviewMapper {
    record Head(long id,long postingId,long applicantId,long revisionId,String status,long rowVersion) {}
    String HEAD="SELECT id,posting_id,applicant_id,current_revision_id AS revision_id,status,row_version FROM applications ";
    @Select(HEAD+"WHERE id=#{id}") Head head(long id);
    @Select(HEAD+"WHERE id=#{id} FOR UPDATE") Head lockHead(long id);
    @Select("SELECT application_id FROM application_revisions WHERE id=#{revision}") Long applicationForRevision(long revision);
    @Update("UPDATE applications SET row_version=row_version+1 WHERE id=#{id} AND row_version=#{version}") int touchApplication(@Param("id")long id,@Param("version")long version);
    @Update("UPDATE ai_runs r JOIN application_revisions a ON a.id=r.application_revision_id SET r.status='STALE',r.error_code='APPLICATION_CHANGED',r.completed_at=UTC_TIMESTAMP(6) WHERE a.application_id=#{application} AND r.kind='COMPARE' AND r.status IN ('PENDING','RUNNING','SUCCEEDED')") int invalidate(long application);
    record ThreadRow(long id,long postingId,long postingRevisionId,long applicationId,Long applicationRevisionId,long postingItemId,long askedBy,String questionText,Long sourceAiRunId,String status,long rowVersion) {}
    String THREAD="SELECT id,posting_id,posting_revision_id,application_id,application_revision_id,posting_item_id,asked_by,question_text,source_ai_run_id,status,row_version FROM clarification_threads ";
    @Select(THREAD+"WHERE id=#{id}") ThreadRow thread(long id);
    @Select(THREAD+"WHERE id=#{id} FOR UPDATE") ThreadRow lockThread(long id);
    @Select(THREAD+"WHERE application_id=#{app} AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}") List<ThreadRow> threads(@Param("app")long app,@Param("cursor")Long cursor,@Param("limit")int limit);
    @Insert("INSERT INTO clarification_threads(posting_id,posting_revision_id,application_id,application_revision_id,posting_item_id,asked_by,question_text,source_ai_run_id,status,row_version) VALUES(#{posting},#{postingRevision},#{application},#{applicationRevision},#{item},#{owner},#{question},#{run},'OPEN',1)") void insertThread(@Param("posting")long posting,@Param("postingRevision")long postingRevision,@Param("application")long application,@Param("applicationRevision")long applicationRevision,@Param("item")long item,@Param("owner")long owner,@Param("question")String question,@Param("run")Long run);
    @Select("SELECT LAST_INSERT_ID()") long lastId();
    record ReplyRow(long id,long applicationId,long threadId,int replyNo,long answeredBy,String answerText,String proposedTerm,long additionalAmount,int additionalDays,LocalDateTime createdAt) {}
    String REPLY="SELECT id,application_id,thread_id,reply_no,answered_by,answer_text,proposed_term,CAST(additional_amount AS SIGNED) AS additional_amount,additional_days,created_at FROM clarification_replies ";
    @Select(REPLY+"WHERE thread_id=#{thread} ORDER BY reply_no DESC LIMIT 1") ReplyRow latest(long thread);
    @Select(REPLY+"WHERE thread_id=#{thread} AND (#{cursor} IS NULL OR reply_no>#{cursor}) ORDER BY reply_no LIMIT #{limit}") List<ReplyRow> replies(@Param("thread")long thread,@Param("cursor")Integer cursor,@Param("limit")int limit);
    @Select("SELECT COUNT(*) FROM clarification_replies WHERE thread_id=#{thread}") int replyCount(long thread);
    @Insert("INSERT INTO clarification_replies(application_id,thread_id,reply_no,answered_by,answer_text,proposed_term,additional_amount,additional_days) VALUES(#{app},#{thread},#{number},#{developer},#{answer},#{term},#{amount},#{days})") void insertReply(@Param("app")long app,@Param("thread")long thread,@Param("number")int number,@Param("developer")long developer,@Param("answer")String answer,@Param("term")String term,@Param("amount")long amount,@Param("days")int days);
    @Update("UPDATE clarification_threads SET status='ANSWERED',row_version=row_version+1 WHERE id=#{id} AND row_version=#{version} AND status IN ('OPEN','ANSWERED')") int answered(@Param("id")long id,@Param("version")long version);
    @Update("UPDATE clarification_threads SET status='CANCELED',row_version=row_version+1 WHERE id=#{id} AND row_version=#{version} AND status!='CANCELED'") int cancel(@Param("id")long id,@Param("version")long version);
    @Select("SELECT r.id,r.application_id,r.thread_id,r.reply_no,r.answered_by,r.answer_text,r.proposed_term,CAST(r.additional_amount AS SIGNED) AS additional_amount,r.additional_days,r.created_at FROM clarification_replies r JOIN clarification_threads t ON t.id=r.thread_id WHERE t.application_id=#{application} AND t.application_revision_id=#{revision} AND t.posting_revision_id=#{postingRevision} AND t.status='ANSWERED' AND r.reply_no=(SELECT MAX(x.reply_no) FROM clarification_replies x WHERE x.thread_id=t.id) ORDER BY t.id") List<ReplyRow> currentReplies(@Param("application")long application,@Param("revision")long revision,@Param("postingRevision")long postingRevision);
    @Select("SELECT COUNT(*) FROM selection_offers o JOIN workspaces w ON w.source_offer_id=o.id JOIN applications a ON a.id=o.application_id JOIN postings p ON p.id=o.posting_id WHERE o.application_revision_id=a.current_revision_id AND o.posting_revision_id=p.current_revision_id AND o.application_id=#{app} AND o.status='ACCEPTED' AND o.released_at IS NULL AND w.phase='NEGOTIATING'") int negotiating(long app);
    @Update("UPDATE proposals p JOIN workspaces w ON w.id=p.workspace_id JOIN selection_offers o ON o.id=w.source_offer_id SET p.status='STALE',p.decided_at=UTC_TIMESTAMP(6) WHERE o.application_id=#{app} AND p.kind='INITIAL' AND p.status='PENDING'") int invalidateProposals(long app);
}
