package com.ssafy.scope.report;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.ssafy.scope.auth.AccessPolicy;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.posting.PostingMapper;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.net.URI;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

@Service
@Profile("db")
public class ReportService {
    enum Kind { POSTING, MEMBER, REVIEW }
    enum Reason { SPAM, ABUSE, PRIVACY, OTHER }
    enum Status { RECEIVED, REVIEWING, RESOLVED }
    enum Resolution { GUIDANCE }
    record Submit(@NotNull @Pattern(regexp = "POSTING|MEMBER") String targetKind,
                  @NotNull @Pattern(regexp = "[1-9][0-9]{0,18}") String targetId,
                  @NotNull Reason reasonCode, @Size(max = 500) String description,
                  @Pattern(regexp = "[1-9][0-9]{0,18}") String expectedPostingRevisionId,
                  @JsonInclude(JsonInclude.Include.NON_NULL) @Size(max = 1000) String evidenceUrl) {}
    record Decision(@NotNull Resolution resolution, @NotBlank @Size(max = 500) String reason) {}
    record Receipt(String reportId, Status status) {}
    record Action(OffsetDateTime createdAt, String targetKind, String targetId, String actionCode, String reason) {}
    record Item(String reportId, OffsetDateTime createdAt, String targetKind, String targetId,
                String postingTitle, String postingRevisionId, String targetLabel, String reviewText, String evidenceUrl,
                String reasonCode, String description, String status, String resolution, String resolutionReason,
                String restrictionTargetKind, String restrictionTargetId, List<Action> actions) {}
    record Page(List<Item> items, String nextCursor) {}

    private final AccessPolicy access;
    private final PostingMapper postings;
    private final ReportMapper reports;
    private final IdempotentCommands commands;
    private final JsonMapper json;

    ReportService(AccessPolicy access, PostingMapper postings, ReportMapper reports, IdempotentCommands commands, JsonMapper json) {
        this.access = access;
        this.postings = postings;
        this.reports = reports;
        this.commands = commands;
        this.json = json;
    }

    @Transactional
    public Receipt receive(Submit input, String key) {
        long reporter = access.lockUser().id();
        long target = identifier(input.targetId());
        Kind kind = Kind.valueOf(input.targetKind());
        if (kind == Kind.REVIEW) throw invalid("후기 신고는 후기 화면에서 접수해 주세요.");
        if (kind == Kind.MEMBER && input.expectedPostingRevisionId() != null) throw invalid("회원 신고에는 공고 버전을 지정할 수 없습니다.");
        String evidence = evidenceLink(input.evidenceUrl());
        String operation = kind == Kind.POSTING ? "POSTING_REPORT_RECEIVE" : "MEMBER_REPORT_RECEIVE";
        return commands.run(reporter, operation, key, input, Receipt.class, () -> {
            var snapshot = new LinkedHashMap<String,Object>();
            if (kind == Kind.POSTING) {
                var posting = postings.publicDetail(target);
                if (posting == null || posting.ownerId() == reporter) throw ApiException.hidden();
                var pending = reports.pendingReport(reporter, kind.name(), target);
                if (pending != null) return receipt(pending);
                if (input.expectedPostingRevisionId() != null && !Long.toString(posting.revisionId()).equals(input.expectedPostingRevisionId())) {
                    throw new ApiException(409, "STALE_REVISION", "공고가 수정됐어요. 최신 공고를 확인하고 다시 신고해 주세요.");
                }
                snapshot.put("postingTitle", posting.title());
                snapshot.put("postingRevisionId", Long.toString(posting.revisionId()));
            } else {
                String label = reports.visibleMember(reporter, target);
                if (label == null) throw ApiException.hidden();
                var pending = reports.pendingReport(reporter, kind.name(), target);
                if (pending != null) return receipt(pending);
                snapshot.put("targetLabel", label);
            }
            if (evidence != null) snapshot.put("evidenceUrl", evidence);
            reports.receive(reporter, kind.name(), target, input.reasonCode().name(),
                    input.description() == null ? "" : input.description().strip(), json.writeValueAsString(snapshot));
            return new Receipt(Long.toString(reports.lastId()), Status.RECEIVED);
        });
    }

    // Called in the same transaction that authorizes and hides the reported feedback.
    @Transactional(propagation = Propagation.MANDATORY)
    public void recordReview(long reporter, long feedback, long author, String reviewText, String reason, String evidenceUrl) {
        var snapshot = new LinkedHashMap<String,Object>();
        snapshot.put("reviewAuthorId", Long.toString(author));
        snapshot.put("reviewText", reviewText);
        String evidence = evidenceLink(evidenceUrl);
        if (evidence != null) snapshot.put("evidenceUrl", evidence);
        reports.receive(reporter, Kind.REVIEW.name(), feedback, Reason.valueOf(reason).name(), "", json.writeValueAsString(snapshot));
    }

    @Transactional(readOnly = true)
    public Page page(Status status, Kind kind, Long cursor, int limit) {
        access.requireAdmin(false);
        if (limit < 1 || limit > 50 || (cursor != null && cursor < 1)) throw invalid("조회 기준을 확인해 주세요.");
        var rows = reports.page(status == null ? null : status.name(), kind == null ? null : kind.name(), cursor, limit + 1);
        var selected = rows.stream().limit(limit).toList();
        var actions = new HashMap<Long,List<Action>>();
        if (!selected.isEmpty()) {
            for (var row : reports.actions(selected.stream().map(ReportMapper.Row::id).toList())) {
                actions.computeIfAbsent(row.reportId(), ignored -> new ArrayList<>()).add(new Action(
                        row.createdAt().atOffset(ZoneOffset.UTC), row.targetKind(), Long.toString(row.targetId()), row.actionCode(), row.reason()));
            }
        }
        var items = selected.stream().map(row -> item(row, actions.getOrDefault(row.id(), List.of()))).toList();
        return new Page(items, rows.size() > limit ? items.getLast().reportId() : null);
    }

    @Transactional
    public Receipt resolve(long report, Decision input, String key) {
        long administrator = access.requireAdmin(true).id();
        return commands.run(administrator, "POSTING_REPORT_RESOLVE", key, List.of(report, input), Receipt.class, () -> {
            var row = reports.lock(report);
            if (row == null) throw ApiException.hidden();
            if (!Set.of("RECEIVED", "REVIEWING").contains(row.status()) || reports.resolve(report, "GUIDANCE") != 1) {
                throw new ApiException(409, "STATE_CONFLICT", "이미 처리가 완료된 신고예요.");
            }
            reports.recordGuidance(administrator, report, row.targetKind(), row.targetId(), row.status(), row.resolution(), input.reason().strip());
            return new Receipt(Long.toString(report), Status.RESOLVED);
        });
    }

    private static Receipt receipt(ReportMapper.Pending pending) {
        return new Receipt(Long.toString(pending.id()), Status.valueOf(pending.status()));
    }

    private static Item item(ReportMapper.Row row, List<Action> actions) {
        boolean review = "REVIEW".equals(row.targetKind());
        return new Item(Long.toString(row.id()), row.createdAt().atOffset(ZoneOffset.UTC), row.targetKind(), Long.toString(row.targetId()),
                row.postingTitle(), row.postingRevisionId(), row.targetLabel(), row.reviewText(), row.evidenceUrl(),
                row.reasonCode(), row.description(), row.status(), row.resolution(), row.resolutionReason(),
                review ? "MEMBER" : row.targetKind(), review ? row.reviewAuthorId() : Long.toString(row.targetId()), actions);
    }

    public static String evidenceLink(String input) {
        if (input == null || input.isBlank()) return null;
        String value = input.strip();
        try {
            URI url = URI.create(value);
            if (value.length() <= 1000 && ("http".equals(url.getScheme()) || "https".equals(url.getScheme())) && url.getHost() != null && url.getUserInfo() == null) return value;
        } catch (IllegalArgumentException ignored) { }
        throw invalid("계정 정보가 포함되지 않은 HTTP(S) 증빙 링크를 확인해 주세요.");
    }

    static long identifier(String value) {
        try {
            long id = Long.parseLong(value);
            if (id > 0) return id;
        } catch (NumberFormatException ignored) { }
        throw invalid("대상 번호를 확인해 주세요.");
    }

    private static ApiException invalid(String detail) {
        return new ApiException(400, "VALIDATION_FAILED", detail);
    }
}
