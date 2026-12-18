package com.ssafy.scope.workspace;

import com.ssafy.scope.auth.AccessPolicy;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.ssafy.scope.common.ApiException;
import java.nio.charset.StandardCharsets;
import java.time.DateTimeException;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.List;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
@Profile("db")
public class WorkspaceHistoryService {
    public record Event(String eventId, String kind, OffsetDateTime occurredAt, Integer sequenceNo, String inspectionId,
                        @JsonInclude(JsonInclude.Include.NON_NULL) String note) {}
    public record Page(List<Event> items, String nextCursor) {}
    private record Cursor(LocalDateTime before, int step, long sourceId) {}

    private final AccessPolicy access;
    private final WorkspaceHistoryMapper mapper;

    public WorkspaceHistoryService(AccessPolicy access, WorkspaceHistoryMapper mapper) {
        this.access = access;
        this.mapper = mapper;
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Page page(long workspace, String cursor, int limit) {
        access.requireWorkspace(workspace, null);
        if (limit < 1 || limit > 50) throw invalid();
        var key = decode(workspace, cursor);
        var rows = mapper.find(workspace, key.before(), key.step(), key.sourceId(), limit + 1);
        var items = rows.stream().limit(limit).map(WorkspaceHistoryService::event).toList();
        return new Page(items, rows.size() > limit ? encode(workspace, rows.get(limit - 1)) : null);
    }

    private static Event event(WorkspaceHistoryMapper.Row row) {
        String inspectionId = switch (row.kind()) {
            case "INSPECTION_STARTED", "CORRECTION_REQUESTED", "INSPECTION_ACCEPTED" -> Long.toString(row.sourceId());
            default -> null;
        };
        return new Event(row.step() + "-" + row.sourceId(), row.kind(), row.occurredAt().atOffset(ZoneOffset.UTC),
                row.sequenceNo(), inspectionId, row.note());
    }

    private static String encode(long workspace, WorkspaceHistoryMapper.Row row) {
        String raw = workspace + "|" + row.occurredAt() + "|" + row.step() + "|" + row.sourceId();
        return Base64.getUrlEncoder().withoutPadding().encodeToString(raw.getBytes(StandardCharsets.US_ASCII));
    }

    private static Cursor decode(long workspace, String value) {
        if (value == null) return new Cursor(null, 0, 0);
        if (value.length() > 128) throw invalid();
        try {
            String raw = new String(Base64.getUrlDecoder().decode(value), StandardCharsets.US_ASCII);
            String[] parts = raw.split("[|]", -1);
            if (parts.length != 4 || !Long.toString(workspace).equals(parts[0])) throw invalid();
            var key = new Cursor(LocalDateTime.parse(parts[1]), Integer.parseInt(parts[2]), Long.parseLong(parts[3]));
            if (key.before().getYear() < 1000 || key.before().getYear() > 9999
                    || key.step() < 10 || key.step() > 170 || key.step() % 10 != 0 || key.sourceId() <= 0) {
                throw invalid();
            }
            return key;
        } catch (IllegalArgumentException | DateTimeException e) {
            throw invalid();
        }
    }

    private static ApiException invalid() {
        return new ApiException(400, "VALIDATION_FAILED", "진행 이력의 조회 개수와 페이지 정보를 확인해 주세요.");
    }
}
