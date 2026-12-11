package com.ssafy.scope.draft;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper @Profile("db")
public interface DraftMapper {
    record Row(long id,long ownerId,String title,String contentJson,long rowVersion,LocalDateTime archivedAt,boolean linkedPosting) {}
    String SELECT="SELECT d.id,d.owner_id,d.title,d.content_json,d.row_version,d.archived_at,(EXISTS(SELECT 1 FROM postings p WHERE p.draft_id=d.id) OR EXISTS(SELECT 1 FROM invitations i WHERE i.draft_id=d.id AND i.kind='DIRECT' AND i.status='ACCEPTED' AND NOT EXISTS (SELECT 1 FROM workspaces w WHERE w.source_invitation_id=i.id AND w.phase='NEGOTIATION_CLOSED'))) AS linked_posting FROM project_drafts d ";
    @Select(SELECT+"WHERE d.id=#{id} AND d.owner_id=#{owner}") Row find(@Param("id")long id,@Param("owner")long owner);
    @Select(SELECT+"WHERE d.id=#{id} AND d.owner_id=#{owner} FOR UPDATE") Row lock(@Param("id")long id,@Param("owner")long owner);
    @Select(SELECT+"WHERE d.owner_id=#{owner} AND (#{includeArchived}=TRUE OR d.archived_at IS NULL) AND (#{cursor} IS NULL OR d.id<#{cursor}) ORDER BY d.id DESC LIMIT #{limit}")
    List<Row> list(@Param("owner")long owner,@Param("includeArchived")boolean includeArchived,@Param("cursor")Long cursor,@Param("limit")int limit);
    @Insert("INSERT INTO project_drafts(created_at,owner_id,title,content_json,row_version) VALUES(UTC_TIMESTAMP(6),#{owner},#{title},#{content},1)")
    void insert(@Param("owner")long owner,@Param("title")String title,@Param("content")String content);
    @Select("SELECT LAST_INSERT_ID()") long lastInsertId();
    @Update("UPDATE project_drafts SET title=#{title},content_json=#{content},row_version=row_version+1 WHERE id=#{id} AND owner_id=#{owner} AND row_version=#{version} AND archived_at IS NULL")
    int update(@Param("id")long id,@Param("owner")long owner,@Param("version")long version,@Param("title")String title,@Param("content")String content);
    @Update("UPDATE ai_runs SET status='STALE',error_code='DRAFT_CHANGED',completed_at=UTC_TIMESTAMP(6) WHERE draft_id=#{draft} AND kind='CONSULT' AND status IN ('PENDING','RUNNING','SUCCEEDED')") void invalidateConsultations(long draft);
    @Update("UPDATE project_drafts SET archived_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE id=#{id} AND owner_id=#{owner} AND row_version=#{version} AND archived_at IS NULL")
    int archive(@Param("id")long id,@Param("owner")long owner,@Param("version")long version);
}
