package com.ssafy.scope.document;

import com.ssafy.scope.auth.AccessPolicy;
import com.ssafy.scope.auth.SessionActor;
import com.ssafy.scope.common.ApiException;
import java.util.concurrent.Semaphore;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

/** Local, read-only candidate preview. No document or contract state transitions. */
@Service
@Profile("db")
public class DocumentExtractionService {
    private final TransactionTemplate transaction;
    private final AccessPolicy access;
    private final DocumentMapper rows;
    private final DocumentStorage storage;
    private final Semaphore slots = new Semaphore(2);

    public DocumentExtractionService(PlatformTransactionManager manager, AccessPolicy access,
                                     DocumentMapper rows, DocumentStorage storage) {
        this.transaction = new TransactionTemplate(manager);
        this.access = access;
        this.rows = rows;
        this.storage = storage;
    }

    private DocumentMapper.Row permitted(long workspace, long document) {
        access.requireWorkspace(workspace, null);
        var user = SessionActor.current();
        var row = rows.extractable(workspace, document, user.memberId(), user.authVersion());
        if (row == null) throw ApiException.hidden();
        return row;
    }

    public DocumentExtraction preview(long workspace, long document) {
        if (!slots.tryAcquire()) {
            throw new ApiException(503, "EXTRACTION_BUSY", "다른 문서를 확인 중입니다. 잠시 뒤 다시 시도해 주세요.");
        }
        try {
            var source = transaction.execute(status -> {
                var row = permitted(workspace, document);
                if (row.sizeBytes() > DocumentExtraction.MAX_BYTES) throw DocumentExtraction.tooLarge();
                var bytes = storage.read(row.objectKey(), row.sizeBytes(), row.sha256());
                return new Source(row, bytes);
            });
            // Let a grant be withdrawn while we process the bytes. Never retain a result for later requests.
            var preview = DocumentExtraction.parse(source.row(), source.bytes());
            transaction.executeWithoutResult(status -> {
                if (!permitted(workspace, document).equals(source.row())) throw ApiException.hidden();
            });
            return preview;
        } finally {
            slots.release();
        }
    }

    private record Source(DocumentMapper.Row row, byte[] bytes) {}
}
