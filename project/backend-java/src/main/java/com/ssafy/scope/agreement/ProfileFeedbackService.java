package com.ssafy.scope.agreement;

import com.ssafy.scope.auth.SessionActor;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.matching.MatchingAccess;
import com.ssafy.scope.profile.ProfileService;
import com.ssafy.scope.report.ReportService;
import java.util.List;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

@Service
@Profile("db & !prod")
public class ProfileFeedbackService {
    @com.fasterxml.jackson.annotation.JsonInclude(com.fasterxml.jackson.annotation.JsonInclude.Include.NON_NULL)
    public record Item(String feedbackId, String body, List<String> tags, Integer rating, Boolean hidden) {}
    public record Page(String headline, String bio, List<Item> items, String nextCursor,
                       Double averageRating, long ratingCount, boolean canHide,
                       @com.fasterxml.jackson.annotation.JsonInclude(com.fasterxml.jackson.annotation.JsonInclude.Include.NON_EMPTY)
                       List<FeedbackMapper.Sample> demoReviews) {}
    public record Visibility(@jakarta.validation.constraints.NotNull Boolean hidden) {}

    private final ProfileService profiles;
    private final FeedbackMapper rows;
    private final MatchingAccess access;
    private final IdempotentCommands commands;
    private final JsonMapper json;
    private final ReportService reports;

    public ProfileFeedbackService(ProfileService profiles, FeedbackMapper rows, MatchingAccess access,
                                  IdempotentCommands commands, JsonMapper json, ReportService reports) {
        this.profiles = profiles;
        this.rows = rows;
        this.access = access;
        this.commands = commands;
        this.json = json;
        this.reports = reports;
    }

    @Transactional(readOnly=true, isolation=Isolation.REPEATABLE_READ)
    public Page page(long member, Long cursor, int limit) {
        MatchingAccess.page(cursor, limit);
        if (!rows.installed()) throw ApiException.hidden();
        var profile = profiles.publicView(member);
        boolean enabled = rows.supportsRating();
        boolean owner = enabled && member == SessionActor.current().memberId();
        var result = enabled ? rows.visible(member, cursor, limit + 1, owner) : rows.published(member, cursor, limit + 1);
        var items = result.stream().limit(limit).map(row -> new Item(Long.toString(row.id()),
                row.body(), List.of(json.readValue(row.tags(), String[].class)), row.rating(), owner ? row.hidden() : null)).toList();
        var summary = enabled ? rows.summary(member) : new FeedbackMapper.Summary(null, 0);
        return new Page(profile.headline(), profile.bio(), items,
                result.size() > limit ? items.getLast().feedbackId() : null,
                summary.averageRating(), summary.ratingCount(), owner,
                rows.demoFeedbackInstalled() ? rows.demoFeedback(member) : List.of());
    }

    @Transactional(isolation=Isolation.READ_COMMITTED)
    public boolean visibility(long member, long feedback, Visibility input, String key) {
        long actor = access.actor(false).id();
        if (actor != member || !rows.supportsRating()) throw ApiException.hidden();
        profiles.publicView(member);
        return commands.run(actor, "FEEDBACK_VISIBILITY", key, List.of(member, feedback, input), Boolean.class, () -> {
            if (rows.visibility(actor, feedback, input.hidden()) != 1) throw ApiException.hidden();
            return true;
        });
    }

    @Transactional(isolation=Isolation.READ_COMMITTED)
    public boolean report(long member, long feedback, FeedbackService.Report input, String key) {
        long actor = access.actor(false).id();
        if (!rows.installed()) throw ApiException.hidden();
        profiles.publicView(member);
        FeedbackService.validateReason(input);
        return commands.run(actor, "PROFILE_FEEDBACK_REPORT", key, List.of(member, feedback, input),
                Boolean.class, () -> {
                    if (rows.reportPublished(member, feedback, actor, input.reason(), rows.supportsRating()) != 1) throw ApiException.hidden();
                    var target = rows.reportedPublic(feedback, actor);
                    if (target == null) throw ApiException.hidden();
                    reports.recordReview(actor, target.id(), target.authorId(), target.body(), input.reason(), input.evidenceUrl());
                    return true;
                });
    }
}
