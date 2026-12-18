package com.ssafy.scope.report;

import com.ssafy.scope.auth.AccessPolicy;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.ssafy.scope.auth.Member;
import com.ssafy.scope.auth.MemberMapper;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.LinkedHashMap;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

@Service
@Profile("db")
public class RestrictionService {
    private static final String TARGET_ID = "[1-9][0-9]{0,18}";

    enum Kind { MEMBER, POSTING }
    enum Status { ACTIVE, RESTRICTED }
    record Target(Kind targetKind, String targetId, String label, Status status, String postingStatus) {}
    record Change(@NotNull Kind targetKind, @NotNull @Pattern(regexp = TARGET_ID) String targetId,
                  Status expectedStatus, @NotNull Status newStatus, @NotBlank @Size(max = 500) String reason,
                  @JsonInclude(JsonInclude.Include.NON_NULL) @Pattern(regexp = TARGET_ID) String reportId) {}
    record Result(Target target, int pausedOrExpiredPostingCount) {}

    private final AccessPolicy access;
    private final MemberMapper members;
    private final RestrictionMapper rows;
    private final ReportMapper reports;
    private final IdempotentCommands commands;
    private final JsonMapper json;

    RestrictionService(AccessPolicy access, MemberMapper members, RestrictionMapper rows, ReportMapper reports,
                       IdempotentCommands commands, JsonMapper json) {
        this.access = access;
        this.members = members;
        this.rows = rows;
        this.reports = reports;
        this.commands = commands;
        this.json = json;
    }

    @Transactional(readOnly = true)
    public Target lookup(Kind kind, String id) {
        access.requireAdmin(false);
        if (kind == null || id == null || !id.matches(TARGET_ID)) {
            throw new ApiException(400, "VALIDATION_FAILED", "대상 종류와 번호를 확인해 주세요.");
        }
        long target = ReportService.identifier(id);
        return kind == Kind.MEMBER ? member(members.findPublic(target)) : posting(rows.posting(target));
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public Result change(Change input, String key) {
        long admin = access.requireAdmin(true).id();
        long id = ReportService.identifier(input.targetId());
        return commands.run(admin, "TRADE_RESTRICTION", key, input, Result.class, () -> {
            Long reportId = input.reportId() == null ? null : ReportService.identifier(input.reportId());
            var report = reportId == null ? null : reports.lock(reportId);
            if (reportId != null) {
                if (report == null) throw ApiException.hidden();
                boolean review = "REVIEW".equals(report.targetKind());
                String kind = review ? "MEMBER" : report.targetKind();
                String reportTarget = review ? report.reviewAuthorId() : Long.toString(report.targetId());
                if (!kind.equals(input.targetKind().name()) || !input.targetId().equals(reportTarget)) {
                    throw new ApiException(400,"VALIDATION_FAILED","신고의 대상과 조치 대상을 확인해 주세요.");
                }
            }
            var post = input.targetKind() == Kind.POSTING ? rows.lockPosting(id) : null;
            var previous = input.targetKind() == Kind.MEMBER ? member(members.lock(id)) : posting(post);
            if (input.expectedStatus() != null && input.expectedStatus() != previous.status()) {
                throw conflict("대상 상태가 바뀌었어요. 다시 조회해 주세요.");
            }
            if (input.newStatus() == previous.status()) throw conflict("이미 동일한 제한 상태예요.");

            boolean restricted = input.newStatus() == Status.RESTRICTED;
            int closedCount = 0;
            String postingStatus = previous.postingStatus();
            if (input.targetKind() == Kind.MEMBER) {
                if (rows.updateMember(id, previous.status().name(), input.newStatus().name()) != 1) throw stale();
                closedCount = restricted ? rows.pauseMemberRecruitment(id) : rows.expirePausedRecruitment(id);
            } else {
                postingStatus = postingStatusAfterChange(post);
                if (rows.updatePosting(id, restricted, postingStatus) != 1) throw stale();
            }
            var next = new Target(previous.targetKind(), previous.targetId(), previous.label(), input.newStatus(), postingStatus);
            var after = snapshot(next);
            after.put("pausedOrExpiredPostingCount", closedCount);
            rows.audit(admin, reportId, input.targetKind().name(), id, restricted ? "TRADE_RESTRICTED" : "TRADE_RESTRICTION_RELEASED",
                    input.reason().strip(), json.writeValueAsString(snapshot(previous)), json.writeValueAsString(after));
            if (report != null && restricted && !"RESOLVED".equals(report.status()) && reports.resolve(reportId, "RESTRICTION") != 1) throw stale();
            return new Result(next, closedCount);
        });
    }

    private static Target member(Member member) {
        if (member == null || !member.canContinueExistingTrade()) throw ApiException.hidden();
        return new Target(Kind.MEMBER, Long.toString(member.id()), member.nickname(), Status.valueOf(member.status()), null);
    }

    private static Target posting(RestrictionMapper.Posting posting) {
        if (posting == null) throw ApiException.hidden();
        String visibleStatus = "OPEN".equals(posting.status()) && posting.expired() ? "EXPIRED" : posting.status();
        return new Target(Kind.POSTING, Long.toString(posting.id()), posting.title(),
                posting.restricted() ? Status.RESTRICTED : Status.ACTIVE, visibleStatus);
    }

    private static String postingStatusAfterChange(RestrictionMapper.Posting posting) {
        if (posting.expired() && ("OPEN".equals(posting.status()) || "PAUSED".equals(posting.status()))) return "EXPIRED";
        return "OPEN".equals(posting.status()) ? "PAUSED" : posting.status();
    }

    private static LinkedHashMap<String, Object> snapshot(Target target) {
        var json = new LinkedHashMap<String, Object>();
        json.put("restrictionStatus", target.status().name());
        if (target.postingStatus() != null) json.put("postingStatus", target.postingStatus());
        return json;
    }

    private static ApiException stale() {
        return conflict("대상 상태가 바뀌었어요. 다시 조회해 주세요.");
    }

    private static ApiException conflict(String message) {
        return new ApiException(409, "STATE_CONFLICT", message);
    }
}
