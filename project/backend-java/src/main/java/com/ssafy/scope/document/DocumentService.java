package com.ssafy.scope.document;

import com.ssafy.scope.auth.AccessPolicy;
import com.ssafy.scope.auth.SessionActor;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.draft.DraftMapper;
import com.ssafy.scope.matching.MatchingAccess;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Supplier;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

@Service
@Profile("db")
public class DocumentService {
    public record View(String documentId, String originalName, String mimeType, long sizeBytes, String sha256,
                       OffsetDateTime uploadedAt, boolean owned, boolean shareEnabled,
                       boolean ownerAiAllowed, boolean aiAllowed) {}
    public record Page(List<View> items, String nextCursor) {}
    public record Content(String name, String mime, byte[] bytes) {}

    private static final Set<String> CLOSED = Set.of("NEGOTIATION_CLOSED", "CLOSED_NORMAL", "CLOSED_EARLY");
    private final DocumentMapper rows;
    private final DraftMapper drafts;
    private final MatchingAccess writer;
    private final AccessPolicy access;
    private final DocumentStorage storage;
    private final IdempotentCommands commands;

    public DocumentService(DocumentMapper rows, DraftMapper drafts, MatchingAccess writer, AccessPolicy access,
                           DocumentStorage storage, IdempotentCommands commands) {
        this.rows = rows;
        this.drafts = drafts;
        this.writer = writer;
        this.access = access;
        this.storage = storage;
        this.commands = commands;
    }

    @Transactional
    public View uploadToWorkspace(long workspace, MultipartFile file, boolean ownerAi, String key) {
        long actor = writer.actor(false).id();
        DocumentMapper.Workspace context = lockWorkspace(workspace, actor);
        requireOpen(context);
        return upload(actor, null, workspace, file, ownerAi, key);
    }

    @Transactional
    public View uploadToDraft(long draft, MultipartFile file, boolean ownerAi, String key) {
        long actor = writer.actor(true).id();
        var row = drafts.lock(draft, actor);
        if (row == null) throw ApiException.hidden();
        if (row.archivedAt() != null || row.linkedPosting()) {
            throw conflict("편집 가능한 초안에만 파일을 첨부할 수 있습니다.");
        }
        return upload(actor, draft, null, file, ownerAi, key);
    }

    private View upload(long actor, Long draft, Long workspace, MultipartFile file, boolean ownerAi, String key) {
        var document = DocumentFormat.read(file);
        Supplier<View> save = () -> {
            String objectKey = storage.save(document.bytes());
            rows.insert(actor, draft, objectKey, document.name(), document.mime(), document.bytes().length,
                        document.hash(), ownerAi);
            var row = rows.inserted(objectKey);
            if (workspace != null) rows.grant(workspace, row.id(), actor, false, false);
            return view(row, false, false);
        };
        if (key == null) return save.get();
        return commands.run(actor, "DOCUMENT_UPLOAD", key,
            Map.of("target", workspace == null ? "draft:" + draft : "workspace:" + workspace,
                   "name", document.name(), "sha256", document.hash(), "ownerAiAllowed", ownerAi),
            View.class, save);
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Page workspacePage(long workspace, Long cursor, int limit) {
        MatchingAccess.page(cursor, limit);
        access.requireWorkspace(workspace, null);
        long actor = SessionActor.current().memberId();
        var context = rows.workspace(workspace);
        return page(rows.workspacePage(workspace, actor, context.draftId(), cursor, limit), actor, limit);
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Page draftPage(long draft, Long cursor, int limit) {
        MatchingAccess.page(cursor, limit);
        long actor = access.requireUser().id();
        if (drafts.find(draft, actor) == null) throw ApiException.hidden();
        return page(rows.draftPage(draft, actor, cursor, limit), actor, limit);
    }

    @Transactional
    public View setGrant(long document, long workspace, boolean shared, boolean aiAllowed) {
        long actor = writer.actor(false).id();
        var context = lockWorkspace(workspace, actor);
        var row = rows.lockOwned(document, actor);
        if (row == null) throw ApiException.hidden();
        var grant = rows.lockGrant(workspace, document);
        if (grant == null && (row.draftId() == null || !row.draftId().equals(context.draftId()))) {
            throw ApiException.hidden();
        }
        if (shared) requireOpen(context);
        if (shared && rows.protectedElsewhere(workspace, document) != null) {
            throw conflict("다른 거래의 확정 근거 문서는 이 프로젝트에 공유할 수 없습니다.");
        }
        if (!shared && grant != null && (grant.retainedBasis() || rows.confirmedBasis(workspace, document) != null)) {
            throw conflict("확정본의 근거 문서는 공유를 해제할 수 없습니다.");
        }
        if (aiAllowed && (!shared || !row.ownerAiAllowed())) {
            throw new ApiException(400, "VALIDATION_FAILED", "파일 공유와 소유자의 AI 사용 동의가 필요합니다.");
        }
        rows.grant(workspace, document, actor, shared, aiAllowed);
        return view(row, shared, aiAllowed);
    }

    @Transactional(readOnly = true)
    public Content content(long document) {
        long actor = access.requireUser().id();
        var row = rows.downloadable(document, actor);
        if (row == null) throw ApiException.hidden();
        return new Content(row.originalName(), row.mimeType(), storage.read(row.objectKey(), row.sizeBytes(), row.sha256()));
    }

    private DocumentMapper.Workspace lockWorkspace(long workspace, long actor) {
        if (rows.lockWorkspace(workspace, actor) == null) throw ApiException.hidden();
        return rows.workspace(workspace);
    }

    private static void requireOpen(DocumentMapper.Workspace context) {
        if (CLOSED.contains(context.phase())) throw conflict("종료된 프로젝트에는 파일을 추가하거나 공유할 수 없습니다.");
    }

    private static ApiException conflict(String message) {
        return new ApiException(409, "STATE_CONFLICT", message);
    }

    private static View view(DocumentMapper.Row row, boolean shared, boolean aiAllowed) {
        return new View(Long.toString(row.id()), row.originalName(), row.mimeType(), row.sizeBytes(), row.sha256(),
            row.createdAt().atOffset(ZoneOffset.UTC), true, shared, row.ownerAiAllowed(), aiAllowed);
    }

    private static Page page(List<DocumentMapper.Visible> rows, long actor, int limit) {
        var items = rows.stream().limit(limit).map(row -> {
            boolean owned = row.ownerId() == actor;
            return new View(Long.toString(row.id()), row.originalName(), row.mimeType(), row.sizeBytes(), row.sha256(),
                row.createdAt().atOffset(ZoneOffset.UTC), owned, row.shared(), owned && row.ownerAiAllowed(), row.aiAllowed());
        }).toList();
        return new Page(items, rows.size() > limit ? items.getLast().documentId() : null);
    }
}
