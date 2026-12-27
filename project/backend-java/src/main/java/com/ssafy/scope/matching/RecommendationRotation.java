package com.ssafy.scope.matching;

import java.util.*;
import tools.jackson.databind.json.JsonMapper;

/** Per posting revision. The eligibility query, never history, supplies the candidate IDs. */
final class RecommendationRotation {
    private final Map<Long, Long> reviewed = new HashMap<>();
    private final Map<Long, Long> shown = new HashMap<>();
    private long latest;

    RecommendationRotation(List<RecommendationMapper.Round> rounds, JsonMapper json) {
        for (var round : rounds) {
            latest = Math.max(latest, round.runId());
            for (var id : json.readTree(round.poolIds()))
                reviewed.merge(id.asLong(), round.runId(), Math::max);
            // The query supplies profile picks only for model outages.
            var picks = new LinkedHashSet<Long>();
            for (var id : json.readTree(round.aiIds())) picks.add(id.asLong());
            for (var id : json.readTree(round.profileIds())) picks.add(id.asLong());
            picks.stream().limit(RecommendationRanking.SIZE)
                    .forEach(id -> shown.merge(id, round.runId(), Math::max));
        }
    }

    Comparator<Long> priority() {
        return Comparator.comparing((Long id) -> latest != 0 && shown.getOrDefault(id, 0L) == latest)
                .thenComparing(id -> latest != 0 && reviewed.getOrDefault(id, 0L) == latest)
                .thenComparing(id -> reviewed.containsKey(id))
                .thenComparingLong(id -> shown.getOrDefault(id, 0L))
                .thenComparingLong(id -> reviewed.getOrDefault(id, 0L));
    }
}
