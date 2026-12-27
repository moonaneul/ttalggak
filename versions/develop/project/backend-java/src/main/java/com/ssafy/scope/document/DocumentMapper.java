package com.ssafy.scope.document;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper
@Profile("db")
public interface DocumentMapper {
    record Row(long id, long ownerId, Long draftId, String objectKey, String originalName, String mimeType,
               long sizeBytes, String sha256, LocalDateTime createdAt, boolean ownerAiAllowed) {}
    record Visible(long id, long ownerId, String originalName, String mimeType, long sizeBytes, String sha256,
                   LocalDateTime createdAt, boolean shared, boolean ownerAiAllowed, boolean aiAllowed) {}
    record Workspace(String phase, Long draftId) {}
    record Grant(boolean retainedBasis) {}

    String FIELDS = "d.id,d.owner_id,d.draft_id,d.object_key,d.original_name,d.mime_type,d.size_bytes,"
            + "d.sha256,d.created_at,d.owner_ai_allowed ";
    String VIEW = "d.id,d.owner_id,d.original_name,d.mime_type,d.size_bytes,d.sha256,d.created_at,";
    String ORIGIN = """
        SELECT w.phase, COALESCE(i.draft_id,p.draft_id) AS draft_id
        FROM workspaces w
        LEFT JOIN invitations i ON i.id=w.source_invitation_id
        LEFT JOIN selection_offers o ON o.id=w.source_offer_id
        LEFT JOIN postings p ON p.id=o.posting_id
        WHERE w.id=#{workspace}
        """;

    @Select(ORIGIN)
    Workspace workspace(long workspace);

    @Select("""
        SELECT w.id FROM workspaces w JOIN workspace_members m ON m.workspace_id=w.id
        WHERE w.id=#{workspace} AND m.member_id=#{member} FOR UPDATE
        """)
    Long lockWorkspace(@Param("workspace") long workspace, @Param("member") long member);

    @Insert("""
        INSERT INTO documents(created_at,owner_id,draft_id,object_key,original_name,mime_type,size_bytes,
                              sha256,owner_ai_allowed,source_kind)
        VALUES(UTC_TIMESTAMP(6),#{owner},#{draft},#{key},#{name},#{mime},#{size},#{sha},#{ownerAiAllowed},'OWNER_UPLOAD')
        """)
    void insert(@Param("owner") long owner, @Param("draft") Long draft, @Param("key") String key,
                @Param("name") String name, @Param("mime") String mime, @Param("size") long size,
                @Param("sha") String sha, @Param("ownerAiAllowed") boolean ownerAiAllowed);

    @Select("SELECT " + FIELDS + " FROM documents d WHERE d.object_key=#{key}")
    Row inserted(String key);

    @Select("SELECT " + FIELDS + " FROM documents d WHERE d.id=#{id} AND d.owner_id=#{owner} FOR UPDATE")
    Row lockOwned(@Param("id") long id, @Param("owner") long owner);

    @Select("""
        SELECT retained_basis FROM document_grants
        WHERE workspace_id=#{workspace} AND document_id=#{document} FOR UPDATE
        """)
    Grant lockGrant(@Param("workspace") long workspace, @Param("document") long document);

    @Insert("""
        INSERT INTO document_grants(created_at,document_id,workspace_id,granted_by,share_enabled,ai_allowed)
        VALUES(UTC_TIMESTAMP(6),#{document},#{workspace},#{owner},#{shared},#{aiAllowed})
        ON DUPLICATE KEY UPDATE share_enabled=#{shared},ai_allowed=#{aiAllowed}
        """)
    void grant(@Param("workspace") long workspace, @Param("document") long document, @Param("owner") long owner,
               @Param("shared") boolean shared, @Param("aiAllowed") boolean aiAllowed);

    @Select("SELECT " + VIEW + """
        g.share_enabled IS TRUE AS shared,d.owner_ai_allowed,g.ai_allowed IS TRUE AS ai_allowed
        FROM documents d
        LEFT JOIN document_grants g ON g.document_id=d.id AND g.workspace_id=#{workspace}
        WHERE ((g.id IS NOT NULL AND (g.share_enabled=TRUE OR d.owner_id=#{member}))
               OR (d.draft_id=#{draft} AND d.owner_id=#{member}))
          AND (#{cursor} IS NULL OR d.id<#{cursor})
        ORDER BY d.id DESC LIMIT #{limit}
        """)
    List<Visible> workspacePage(@Param("workspace") long workspace, @Param("member") long member,
                                @Param("draft") Long draft, @Param("cursor") Long cursor, @Param("limit") int limit);

    @Select("SELECT " + VIEW + """
        FALSE AS shared,d.owner_ai_allowed,FALSE AS ai_allowed FROM documents d
        WHERE d.draft_id=#{draft} AND d.owner_id=#{owner} AND (#{cursor} IS NULL OR d.id<#{cursor})
        ORDER BY d.id DESC LIMIT #{limit}
        """)
    List<Visible> draftPage(@Param("draft") long draft, @Param("owner") long owner,
                            @Param("cursor") Long cursor, @Param("limit") int limit);

    @Select("SELECT " + FIELDS + """
        FROM documents d WHERE d.id=#{document} AND
          (d.owner_id=#{member} OR EXISTS (
              SELECT 1 FROM document_grants g JOIN workspace_members m ON m.workspace_id=g.workspace_id
              WHERE g.document_id=d.id AND g.share_enabled=TRUE AND m.member_id=#{member}
          ))
        """)
    Row downloadable(@Param("document") long document, @Param("member") long member);
}
