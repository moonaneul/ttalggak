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
    // A stale grant in a previous negotiation must not expose another deal's evidence.
    String CAN_SHARE = """
        (g.share_enabled=1 AND (g.retained_basis=1 OR EXISTS (
            SELECT 1 FROM revision_documents rd
            JOIN agreement_revisions ar ON ar.id=rd.revision_id AND ar.workspace_id=rd.workspace_id
            WHERE rd.document_id=d.id AND rd.workspace_id=g.workspace_id AND ar.status='CONFIRMED'
        ) OR NOT EXISTS (
            SELECT 1 FROM document_grants gx
            LEFT JOIN revision_documents rx ON rx.document_id=gx.document_id AND rx.workspace_id=gx.workspace_id
            LEFT JOIN agreement_revisions ax ON ax.id=rx.revision_id AND ax.workspace_id=gx.workspace_id
            WHERE gx.document_id=d.id AND gx.workspace_id!=g.workspace_id
              AND (gx.retained_basis=1 OR ax.status='CONFIRMED')
        )))
        """;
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

    // Older confirmed revisions may predate the grant marker. Check every
    // confirmed version in this workspace, not just its current revision.
    @Select("""
        SELECT r.id FROM revision_documents r
        JOIN agreement_revisions a ON a.workspace_id=r.workspace_id AND a.id=r.revision_id
        WHERE r.workspace_id=#{workspace} AND r.document_id=#{document}
          AND a.status='CONFIRMED'
        LIMIT 1 FOR UPDATE
        """)
    Long confirmedBasis(@Param("workspace") long workspace, @Param("document") long document);

    @Select("""
        SELECT g.id FROM document_grants g
        LEFT JOIN revision_documents r ON r.workspace_id=g.workspace_id AND r.document_id=g.document_id
        LEFT JOIN agreement_revisions a ON a.workspace_id=g.workspace_id AND a.id=r.revision_id
        WHERE g.document_id=#{document} AND g.workspace_id!=#{workspace}
          AND (g.retained_basis=1 OR a.status='CONFIRMED')
        LIMIT 1 FOR UPDATE
        """)
    Long protectedElsewhere(@Param("workspace") long workspace, @Param("document") long document);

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
        WHERE ((g.id IS NOT NULL AND (
        """ + CAN_SHARE + """
               OR d.owner_id=#{member}))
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
              WHERE g.document_id=d.id AND m.member_id=#{member} AND
              """ + CAN_SHARE + """
          ))
        """)
    Row downloadable(@Param("document") long document, @Param("member") long member);

    // A normal download (including an owner's private file) does not authorize analysis.
    // Lock just for the file read, then check again after parsing in a new transaction.
    @Select("SELECT " + FIELDS + """
        FROM documents d
        JOIN document_grants g ON g.document_id=d.id AND g.granted_by=d.owner_id
        JOIN workspace_members viewer ON viewer.workspace_id=g.workspace_id AND viewer.member_id=#{member}
        JOIN workspace_members counterpart ON counterpart.workspace_id=g.workspace_id AND counterpart.side!=viewer.side
        JOIN members requester ON requester.id=viewer.member_id
        JOIN members participant ON participant.id=counterpart.member_id
        WHERE g.workspace_id=#{workspace} AND d.id=#{document}
          AND requester.auth_version=#{authVersion} AND requester.status='ACTIVE' AND requester.account_type='USER'
          AND participant.status='ACTIVE' AND participant.account_type='USER'
          AND d.owner_id IN (viewer.member_id,counterpart.member_id)
          AND d.owner_ai_allowed=1 AND g.ai_allowed=1 AND
        """ + CAN_SHARE + " FOR SHARE")
    Row extractable(@Param("workspace") long workspace, @Param("document") long document,
                    @Param("member") long member, @Param("authVersion") long authVersion);
}
