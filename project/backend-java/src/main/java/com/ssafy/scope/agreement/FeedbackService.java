package com.ssafy.scope.agreement;

import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.notification.NotificationService;
import com.ssafy.scope.report.ReportService;
import com.fasterxml.jackson.annotation.JsonInclude;
import jakarta.validation.constraints.*;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.*;
import java.util.regex.Pattern;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

@Service
@Profile("db & !prod")
@Transactional(isolation=Isolation.READ_COMMITTED)
public class FeedbackService {
    public record Submit(@NotBlank @Size(max=300) String body,
                         @NotNull @Size(max=3) List<@NotNull String> tags,
                         @NotNull @AssertTrue Boolean confirmProfileSharing,
                         @JsonInclude(JsonInclude.Include.NON_NULL) @Min(1) @Max(5) Integer rating) {}
    public record Report(@NotBlank String reason, @JsonInclude(JsonInclude.Include.NON_NULL) @Size(max=1000) String evidenceUrl) {}
    public record Entry(String body, List<String> tags, OffsetDateTime submittedAt, Integer rating) {}
    public record View(Entry mine, Entry received, boolean reported, boolean ratingAvailable) {}
    private record Parties(long space, long me, long other) {}

    private static final Set<String> TAGS = Set.of("CLEAR", "RESPONSIVE", "PUNCTUAL", "THOROUGH", "RESPECTFUL");
    private static final Set<String> REASONS = Set.of("PRIVACY", "ABUSE", "SPAM", "OTHER");
    private static final Pattern CONTACT = Pattern.compile(
            "(?i)https?://|www[.]|[^\\s@]+@[^\\s@]+[.][^\\s@]+|(?:[+]82|0)[- .()]*[0-9](?:[- .()]*[0-9]){7,}");

    private final ChangeAccess access;
    private final SettlementService settlements;
    private final FeedbackMapper rows;
    private final IdempotentCommands commands;
    private final JsonMapper json;
    private final NotificationService notifications;
    private final ReportService reports;

    public FeedbackService(ChangeAccess access, SettlementService settlements, FeedbackMapper rows,
                           IdempotentCommands commands, JsonMapper json, NotificationService notifications, ReportService reports) {
        this.access = access;
        this.settlements = settlements;
        this.rows = rows;
        this.commands = commands;
        this.json = json;
        this.notifications = notifications;
        this.reports = reports;
    }

    // Reuse the completion read's participant checks, workspace lock and snapshot verification.
    private Parties parties(long space, boolean writing) {
        if (!rows.installed()) throw ApiException.hidden();
        var locked = access.lock(space, null, writing);
        settlements.verifiedCompletion(locked);
        var basis = locked.basis();
        long me = basis.actor().id();
        long other = me == basis.clientId() ? basis.developerId() : basis.clientId();
        if (me == other || (me != basis.clientId() && me != basis.developerId())) throw ApiException.hidden();
        return new Parties(space, me, other);
    }

    public View get(long space) {
        return view(parties(space, false));
    }

    public View submit(long space, Submit input, String key) {
        var p = parties(space, true);
        var body = input.body().strip();
        if (body.isBlank() || CONTACT.matcher(body).find()) {
            throw invalid("연락처와 링크를 제외하고 함께 일한 경험을 입력해 주세요.");
        }
        if (!TAGS.containsAll(input.tags()) || new HashSet<>(input.tags()).size() != input.tags().size()) {
            throw invalid("목록의 태그를 중복 없이 선택해 주세요.");
        }
        // Cache only the acknowledgement. A replay must recheck whether a received entry is hidden.
        commands.run(p.me(), "FEEDBACK_SUBMIT", key, List.of(space, input), Boolean.class, () -> {
            if (rows.find(space, p.me(), p.other()) != null) {
                throw new ApiException(409, "STATE_CONFLICT", "이 프로젝트에 이미 후기를 남겼어요.");
            }
            if (input.rating() != null && !rows.supportsRating()) {
                throw new ApiException(409, "STATE_CONFLICT", "별점 설정이 변경됐어요. 후기를 다시 열어 주세요.");
            }
            rows.submit(space, p.me(), p.other(), body, json.writeValueAsString(input.tags()), input.rating());
            if (rows.find(space, p.other(), p.me()) != null) {
                notifications.feedbackAvailable(p.other(), space);
            }
            return true;
        });
        return view(p);
    }

    public View report(long space, Report input, String key) {
        var p = parties(space, false);
        validateReason(input);
        commands.run(p.me(), "FEEDBACK_REPORT", key, List.of(space, input), Boolean.class, () -> {
            if (rows.find(space, p.me(), p.other()) == null ||
                    rows.report(space, p.other(), p.me(), input.reason()) != 1) throw ApiException.hidden();
            var target = rows.reportedInWorkspace(space, p.other(), p.me());
            if (target == null) throw ApiException.hidden();
            reports.recordReview(p.me(), target.id(), target.authorId(), target.body(), input.reason(), input.evidenceUrl());
            return true;
        });
        return view(p);
    }

    static void validateReason(Report input) {
        if (!REASONS.contains(input.reason())) throw invalid("신고 사유를 선택해 주세요.");
        ReportService.evidenceLink(input.evidenceUrl());
    }

    private View view(Parties p) {
        var mine = rows.find(p.space(), p.me(), p.other());
        boolean enabled = rows.supportsRating();
        if (mine == null) return new View(null, null, false, enabled);
        var other = rows.find(p.space(), p.other(), p.me());
        boolean reported = other != null && other.reported();
        return new View(entry(mine, enabled ? rows.rating(p.space(),p.me()) : null),
                other == null || reported ? null : entry(other, enabled ? rows.rating(p.space(),p.other()) : null),
                reported, enabled);
    }

    private Entry entry(FeedbackMapper.Row row, Integer rating) {
        return new Entry(row.body(), List.of(json.readValue(row.tags(), String[].class)),
                row.submittedAt().atOffset(ZoneOffset.UTC), rating);
    }

    private static ApiException invalid(String message) {
        return new ApiException(400, "VALIDATION_FAILED", message);
    }
}
