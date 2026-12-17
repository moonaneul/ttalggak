package com.ssafy.scope.report;

import com.ssafy.scope.auth.AccessPolicy;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.posting.PostingMapper;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Set;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Profile("db")
public class ReportService {
    enum Reason { SPAM, ABUSE, PRIVACY, OTHER }
    enum Status { RECEIVED, REVIEWING, RESOLVED }
    enum Resolution { GUIDANCE }
    record Submit(@NotNull @Pattern(regexp = "POSTING") String targetKind,
                  @NotNull @Pattern(regexp = "[1-9][0-9]{0,18}") String targetId,
                  @NotNull Reason reasonCode, @Size(max = 500) String description,
                  @Pattern(regexp = "[1-9][0-9]{0,18}") String expectedPostingRevisionId) {}
    record Decision(@NotNull Resolution resolution, @NotBlank @Size(max = 500) String reason) {}
    record Receipt(String reportId, Status status) {}
    record Item(String reportId, OffsetDateTime createdAt, String targetId, String postingTitle,
                String postingRevisionId, String reasonCode, String description, String status, String resolution,
                String resolutionReason) {}
    record Page(List<Item> items, String nextCursor) {}

    private final AccessPolicy access;
    private final PostingMapper postings;
    private final ReportMapper reports;
    private final IdempotentCommands commands;

    ReportService(AccessPolicy access, PostingMapper postings, ReportMapper reports, IdempotentCommands commands) {
        this.access = access;
        this.postings = postings;
        this.reports = reports;
        this.commands = commands;
    }

    @Transactional
    public Receipt receive(Submit input, String key) {
        long reporter = access.lockUser().id();
        long target = identifier(input.targetId());
        return commands.run(reporter, "POSTING_REPORT_RECEIVE", key, input, Receipt.class, () -> {
            var posting = postings.publicDetail(target);
            if (posting == null || posting.ownerId() == reporter) throw ApiException.hidden();
            var pending = reports.pendingReport(reporter, target);
            if (pending != null) return new Receipt(pending.toString(), Status.RECEIVED);
            if (input.expectedPostingRevisionId() != null && !Long.toString(posting.revisionId()).equals(input.expectedPostingRevisionId())) {
                throw new ApiException(409, "STALE_REVISION", "공고가 수정됐어요. 최신 공고를 확인하고 다시 신고해 주세요.");
            }
            var description = input.description() == null ? "" : input.description().strip();
            reports.receive(reporter, target, posting.revisionId(), posting.title(), input.reasonCode().name(), description);
            return new Receipt(Long.toString(reports.lastId()), Status.RECEIVED);
        });
    }

    @Transactional(readOnly = true)
    public Page page(Status status, Long cursor, int limit) {
        access.requireAdmin(false);
        if (limit < 1 || limit > 50 || (cursor != null && cursor < 1)) throw invalid("조회 기준을 확인해 주세요.");
        var rows = reports.page(status == null ? null : status.name(), cursor, limit + 1);
        var items = rows.stream().limit(limit).map(ReportService::item).toList();
        return new Page(items, rows.size() > limit ? items.getLast().reportId() : null);
    }

    @Transactional
    public Receipt resolve(long report, Decision input, String key) {
        long administrator = access.requireAdmin(true).id();
        return commands.run(administrator, "POSTING_REPORT_RESOLVE", key, List.of(report, input), Receipt.class, () -> {
            var row = reports.lock(report);
            if (row == null) throw ApiException.hidden();
            if (!Set.of("RECEIVED", "REVIEWING").contains(row.status()) || reports.resolve(report) != 1) {
                throw new ApiException(409, "STATE_CONFLICT", "이미 처리가 완료된 신고예요.");
            }
            reports.recordGuidance(administrator, report, row.targetId(), row.status(), row.resolution(), input.reason().strip());
            return new Receipt(Long.toString(report), Status.RESOLVED);
        });
    }

    private static Item item(ReportMapper.Row row) {
        return new Item(Long.toString(row.id()), row.createdAt().atOffset(ZoneOffset.UTC), Long.toString(row.targetId()),
                row.postingTitle(), row.postingRevisionId(), row.reasonCode(), row.description(), row.status(), row.resolution(),
                row.resolutionReason());
    }

    private static long identifier(String value) {
        try {
            long id = Long.parseLong(value);
            if (id > 0) return id;
        } catch (NumberFormatException ignored) { }
        throw invalid("신고할 공고를 확인해 주세요.");
    }

    private static ApiException invalid(String detail) {
        return new ApiException(400, "VALIDATION_FAILED", detail);
    }
}
