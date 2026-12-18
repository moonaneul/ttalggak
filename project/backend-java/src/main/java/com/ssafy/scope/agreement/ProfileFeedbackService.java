package com.ssafy.scope.agreement;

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
    public record Item(String feedbackId, String body, List<String> tags) {}
    public record Page(String headline, String bio, List<Item> items, String nextCursor) {}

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
        var result = rows.published(member, cursor, limit + 1);
        var items = result.stream().limit(limit).map(row -> new Item(Long.toString(row.id()),
                row.body(), List.of(json.readValue(row.tags(), String[].class)))).toList();
        return new Page(profile.headline(), profile.bio(), items,
                result.size() > limit ? items.getLast().feedbackId() : null);
    }

    @Transactional(isolation=Isolation.READ_COMMITTED)
    public boolean report(long member, long feedback, FeedbackService.Report input, String key) {
        long actor = access.actor(false).id();
        if (!rows.installed()) throw ApiException.hidden();
        profiles.publicView(member);
        FeedbackService.validateReason(input);
        return commands.run(actor, "PROFILE_FEEDBACK_REPORT", key, List.of(member, feedback, input),
                Boolean.class, () -> {
                    if (rows.reportPublished(member, feedback, actor, input.reason()) != 1) throw ApiException.hidden();
                    var target = rows.reportedPublic(feedback, actor);
                    if (target == null) throw ApiException.hidden();
                    reports.recordReview(actor, target.id(), target.authorId(), target.body(), input.reason(), input.evidenceUrl());
                    return true;
                });
    }
}
