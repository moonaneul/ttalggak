package com.ssafy.scope.agreement;
import java.time.*;import java.util.List;
import org.apache.ibatis.annotations.*;import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface AgreementMapper {
 record LinkedDocument(boolean shared, String originalHash, String linkedHash) {}

 @Select("""
     SELECT g.share_enabled AS shared,d.sha256 AS original_hash,r.document_hash AS linked_hash
     FROM revision_documents r
     JOIN document_grants g ON g.workspace_id=r.workspace_id AND g.document_id=r.document_id
     JOIN documents d ON d.id=r.document_id
     WHERE r.workspace_id=#{space} AND r.revision_id=#{revision}
     ORDER BY r.document_id FOR UPDATE
     """)
 List<LinkedDocument> lockLinkedDocuments(@Param("space") long space, @Param("revision") long revision);

 @Select("""
     SELECT g.id FROM revision_documents r
     JOIN document_grants g ON g.document_id=r.document_id
     WHERE r.workspace_id=#{space} AND r.revision_id=#{revision}
       AND g.workspace_id!=#{space} AND g.share_enabled=1
     LIMIT 1 FOR UPDATE
     """)
 Long otherActiveGrant(@Param("space") long space, @Param("revision") long revision);

 @Update("""
     UPDATE document_grants g
     JOIN revision_documents r ON r.workspace_id=g.workspace_id AND r.document_id=g.document_id
     SET g.retained_basis=1
     WHERE r.workspace_id=#{space} AND r.revision_id=#{revision} AND g.share_enabled=1
     """)
 void retainLinkedDocuments(@Param("space") long space, @Param("revision") long revision);

 record Terms(long id,String taxType,String startMode,LocalDate startDate,LocalDate deliveryDueDate,Integer reviewDays,Integer recheckDays,String reviewStartRule,LocalDate explicitReviewDate,Integer versionNo,LocalDateTime confirmedAt) {}
 @Select("SELECT id,tax_type,start_mode,start_date,delivery_due_date,review_days,recheck_days,review_start_rule,explicit_review_date,version_no,confirmed_at FROM agreement_revisions WHERE id=#{id}") Terms terms(long id);
 record Criterion(long id,long requirementId,String criterionKey,String inspectorType,String method,String expectedResult,String environmentJson,boolean isRequired) {}
 @Select("SELECT id,requirement_id,criterion_key,inspector_type,method,expected_result,environment_json,is_required FROM acceptance_criteria WHERE revision_id=#{id} ORDER BY id") List<Criterion> criteria(long id);
 record Payment(int sequenceNo,long amount,String conditionText,LocalDate dueDate) {}
 @Select("SELECT sequence_no,CAST(amount AS SIGNED) AS amount,condition_text,due_date FROM payment_terms WHERE revision_id=#{id} ORDER BY sequence_no") List<Payment> payments(long id);
 @Delete("DELETE FROM acceptance_criteria WHERE revision_id=#{id}") int deleteCriteria(long id);
 @Delete("DELETE FROM payment_terms WHERE revision_id=#{id}") int deletePayments(long id);
 @Insert("INSERT INTO acceptance_criteria(created_at,workspace_id,revision_id,requirement_id,criterion_key,inspector_type,method,expected_result,environment_json,is_required) VALUES(UTC_TIMESTAMP(6),#{space},#{revision},#{requirement},#{key},#{inspector},#{method},#{expected},#{environment},1)") void criterion(@Param("space")long space,@Param("revision")long revision,@Param("requirement")long requirement,@Param("key")String key,@Param("inspector")String inspector,@Param("method")String method,@Param("expected")String expected,@Param("environment")String environment);
 @Insert("INSERT INTO payment_terms(created_at,workspace_id,revision_id,sequence_no,amount,condition_text,due_date) VALUES(UTC_TIMESTAMP(6),#{space},#{revision},1,#{amount},#{clause},#{date})") void payment(@Param("space")long space,@Param("revision")long revision,@Param("amount")long amount,@Param("clause")String clause,@Param("date")LocalDate date);
 @Update("UPDATE agreement_revisions SET tax_type=#{tax},start_mode=#{mode},start_date=#{start},delivery_due_date=#{due},review_days=#{review},recheck_days=#{recheck},review_start_rule=#{rule},explicit_review_date=#{explicit} WHERE id=#{id} AND status='DRAFT'") int supplement(@Param("id")long id,@Param("tax")String tax,@Param("mode")String mode,@Param("start")LocalDate start,@Param("due")LocalDate due,@Param("review")int review,@Param("recheck")int recheck,@Param("rule")String rule,@Param("explicit")LocalDate explicit);
 @Update("UPDATE agreement_revisions SET tax_type='UNDECIDED',start_mode='AGREED_START',start_date=NULL,delivery_due_date=NULL,review_days=NULL,recheck_days=NULL,review_start_rule='SUBMISSION',explicit_review_date=NULL WHERE id=#{id} AND status='DRAFT'") int clearSupplement(long id);
 @Update("UPDATE agreement_revisions SET snapshot_hash=#{hash} WHERE id=#{id} AND status='DRAFT'") int setHash(@Param("id")long id,@Param("hash")String hash);
 record Proposal(long id,long workspaceId,long candidateRevisionId,long proposerId,long responderId,String status,String snapshotHash,Long guardEpoch,LocalDateTime expiresAt) {}
 String PROPOSAL="SELECT id,workspace_id,candidate_revision_id,proposer_id,responder_id,status,snapshot_hash,guard_epoch,expires_at FROM proposals WHERE kind='INITIAL' ";
 @Select(PROPOSAL+"AND id=#{id}") Proposal proposal(long id);
 @Select(PROPOSAL+"AND id=#{id} FOR UPDATE") Proposal lockProposal(long id);
 @Select("SELECT id,workspace_id,candidate_revision_id,proposer_id,responder_id,status,snapshot_hash,guard_epoch,expires_at FROM proposals WHERE kind IN ('INITIAL','CHANGE') AND candidate_revision_id=#{id}") Proposal forRevision(long id);
 @Select(PROPOSAL+"AND workspace_id=#{space} AND (#{cursor} IS NULL OR id<#{cursor}) ORDER BY id DESC LIMIT #{limit}") List<Proposal> proposals(@Param("space")long space,@Param("cursor")Long cursor,@Param("limit")int limit);
 @Insert("INSERT INTO proposals(created_at,workspace_id,kind,proposer_id,responder_id,candidate_revision_id,status) VALUES(UTC_TIMESTAMP(6),#{space},'INITIAL',#{owner},#{developer},#{revision},'DRAFT')") void create(@Param("space")long space,@Param("revision")long revision,@Param("owner")long owner,@Param("developer")long developer);
 @Select("SELECT LAST_INSERT_ID()") long lastId();
 @Update("UPDATE proposals SET status='PENDING',snapshot_hash=#{hash},guard_epoch=#{epoch},submitted_at=UTC_TIMESTAMP(6),expires_at=#{expires} WHERE id=#{id} AND status='DRAFT'") int submit(@Param("id")long id,@Param("hash")String hash,@Param("epoch")long epoch,@Param("expires")LocalDateTime expires);
 @Update("UPDATE agreement_revisions SET status='FROZEN' WHERE id=#{id} AND status='DRAFT' AND row_version=#{version}") int freeze(@Param("id")long id,@Param("version")long version);
 @Update("UPDATE proposals SET status=#{status},decided_at=UTC_TIMESTAMP(6) WHERE id=#{id} AND status='PENDING'") int terminal(@Param("id")long id,@Param("status")String status);
 @Update("UPDATE proposals SET status='STALE',decided_at=UTC_TIMESTAMP(6) WHERE workspace_id=#{space} AND kind='INITIAL' AND status='PENDING'") int stalePending(long space);
 record Decision(long actorId,String action,String snapshotHash,LocalDateTime createdAt) {}
 @Select("SELECT actor_id,action,snapshot_hash,created_at FROM proposal_decisions WHERE proposal_id=#{id} ORDER BY id") List<Decision> decisions(long id);
 @Insert("INSERT INTO proposal_decisions(created_at,workspace_id,proposal_id,actor_id,action,snapshot_hash) VALUES(UTC_TIMESTAMP(6),#{space},#{proposal},#{actor},#{action},#{hash})") void decide(@Param("space")long space,@Param("proposal")long proposal,@Param("actor")long actor,@Param("action")String action,@Param("hash")String hash);
 @Update("UPDATE agreement_revisions SET status='CONFIRMED',version_no=1,confirmed_at=UTC_TIMESTAMP(6) WHERE id=#{id} AND workspace_id=#{space} AND status='FROZEN' AND snapshot_hash=#{hash}") int confirm(@Param("id")long id,@Param("space")long space,@Param("hash")String hash);
 @Update("UPDATE workspaces SET phase='DEVELOPING',current_revision_id=#{revision},state_epoch=state_epoch+1 WHERE id=#{id} AND phase='NEGOTIATING' AND current_revision_id IS NULL AND state_epoch=#{epoch}") int developing(@Param("id")long id,@Param("revision")long revision,@Param("epoch")long epoch);
 @Update("""
     UPDATE applications SET status='CLOSED', close_reason='NOT_SELECTED', row_version=row_version+1
     WHERE posting_id=#{posting} AND id<>#{selected} AND status IN ('SUBMITTED','RECONFIRM','OFFERED')
     """)
 int closeUnselected(@Param("posting") long posting, @Param("selected") long selected);
 @Select("SELECT current_revision_id FROM workspaces WHERE id=#{space}") Long confirmedRevision(long space);
 @Insert("INSERT INTO agreement_revisions(created_at,workspace_id,revision_no,status,total_amount,duration_days,start_mode,tax_type,terms_json,snapshot_hash,row_version) VALUES(UTC_TIMESTAMP(6),#{space},#{number},'DRAFT',#{amount},#{days},'AGREED_START','UNDECIDED',#{terms},#{hash},1)") void cloneDraft(@Param("space")long space,@Param("number")int number,@Param("amount")long amount,@Param("days")int days,@Param("terms")String terms,@Param("hash")String hash);

 record VersionRow(long id,int versionNo,String snapshotHash,LocalDateTime confirmedAt,long amountWon,int durationDays) {}

 @Select("""
     SELECT id,version_no,snapshot_hash,confirmed_at,CAST(total_amount AS SIGNED) AS amount_won,duration_days
     FROM agreement_revisions
     WHERE workspace_id=#{space} AND status='CONFIRMED' AND version_no IS NOT NULL
       AND (#{cursor} IS NULL OR version_no < #{cursor})
     ORDER BY version_no DESC LIMIT #{limit}
     """)
 List<VersionRow> versions(@Param("space") long space,@Param("cursor") Long cursor,@Param("limit") int limit);

 @Select("""
     SELECT id FROM agreement_revisions
     WHERE workspace_id=#{space} AND status='CONFIRMED' AND version_no=#{number}
     """)
 Long versionId(@Param("space") long space,@Param("number") int number);
}
