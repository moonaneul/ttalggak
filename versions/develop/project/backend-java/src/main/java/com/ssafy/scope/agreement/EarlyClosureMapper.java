package com.ssafy.scope.agreement;

import java.util.List;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;
import org.springframework.context.annotation.Profile;

@Mapper
@Profile("db")
interface EarlyClosureMapper {
    record Proposal(long id, long proposerId, long responderId, String status, String snapshotHash, String snapshotJson) {}
    record Request(long id, long rowVersion, String status, String description) {}

    String VIEW = """
            SELECT id, proposer_id, responder_id, status, snapshot_hash, closure_snapshot_json AS snapshot_json
              FROM proposals WHERE workspace_id=#{workspace} AND kind='CLOSE_EARLY'
            """;

    @Select(VIEW + " ORDER BY id DESC LIMIT 1")
    Proposal latest(long workspace);

    @Select(VIEW + " AND id=#{id} FOR UPDATE")
    Proposal lock(@Param("workspace") long workspace, @Param("id") long id);

    @Select("""
            SELECT id, row_version, status, description FROM work_requests
             WHERE workspace_id=#{workspace} AND is_post_closure=0 AND status NOT IN ('DONE','CANCELED') ORDER BY id
            """)
    List<Request> outstanding(long workspace);

    @Insert("""
            INSERT INTO proposals(created_at, workspace_id, kind, proposer_id, responder_id, base_revision_id,
                                  base_delivery_id, guard_epoch, closure_snapshot_json, status, snapshot_hash, submitted_at)
            VALUES(UTC_TIMESTAMP(6), #{workspace}, 'CLOSE_EARLY', #{proposer}, #{responder}, #{revision},
                   #{delivery}, #{epoch}, #{snapshot}, 'PENDING', #{hash}, UTC_TIMESTAMP(6))
            """)
    void submit(@Param("workspace") long workspace, @Param("proposer") long proposer, @Param("responder") long responder,
                @Param("revision") long revision, @Param("delivery") Long delivery, @Param("epoch") long epoch,
                @Param("snapshot") String snapshot, @Param("hash") String hash);

    @Select("SELECT LAST_INSERT_ID()")
    long lastId();

    @Update("""
            UPDATE workspaces SET phase='CLOSED_EARLY', closure_proposal_id=#{proposal}, closed_at=UTC_TIMESTAMP(6),
                                  state_epoch=state_epoch+1, review_deadline_at=NULL
             WHERE id=#{workspace} AND state_epoch=#{epoch} AND current_revision_id=#{revision}
               AND closure_proposal_id IS NULL AND phase IN ('DEVELOPING','REVIEWING','REVIEW_ACCEPTED')
            """)
    int close(@Param("workspace") long workspace, @Param("revision") long revision,
              @Param("proposal") long proposal, @Param("epoch") long epoch);
}
