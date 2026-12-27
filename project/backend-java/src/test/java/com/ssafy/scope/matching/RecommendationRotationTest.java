package com.ssafy.scope.matching;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

import java.util.*;
import java.util.stream.LongStream;

import static org.junit.jupiter.api.Assertions.*;

class RecommendationRotationTest {
    private final JsonMapper json = JsonMapper.builder().build();
    private final List<RecommendationMapper.Round> history = new ArrayList<>();

    private List<Long> pool(List<Long> eligible) {
        return eligible.stream().sorted(new RecommendationRotation(history, json).priority()).limit(20).toList();
    }

    private static List<Long> ids(long first, long last) {
        return LongStream.rangeClosed(first, last).boxed().toList();
    }

    private void recordRound(List<Long> pool, List<Long> ai, List<Long> profile) {
        history.add(new RecommendationMapper.Round(history.size() + 1L,
                json.writeValueAsString(pool),
                json.writeValueAsString(ai.stream().map(String::valueOf).toList()),
                json.writeValueAsString(profile.stream().map(String::valueOf).toList())));
    }

    @Test void fortySixDevelopersRotateInTwentyPersonPools() {
        var eligible = ids(1, 46);
        var seen = new HashSet<Long>();
        List<Long> previous = List.of();
        for (int i = 0; i < 10; i++) {
            var current = pool(eligible);
            assertEquals(20, new HashSet<>(current).size());
            assertTrue(Collections.disjoint(previous, current));
            if (i == 0) assertEquals(ids(1, 20), current);
            if (i == 1) assertEquals(ids(21, 40), current);
            if (i == 2) {
                assertEquals(ids(41, 46), current.subList(0, 6));
                assertEquals(ids(4, 17), current.subList(6, 20));
            }
            seen.addAll(current);
            if (i == 2) assertEquals(46, seen.size());
            recordRound(current, List.of(), current.subList(0, 3));
            previous = current;
        }
    }

    @Test void repeatOnlyWhenNecessaryAndAvoidRecommendingSamePeople() {
        for (int count = 0; count <= 46; count++) {
            history.clear();
            var eligible = ids(1, count);
            var first = pool(eligible);
            var picked = first.stream().limit(3).toList();
            recordRound(first, List.of(), picked);
            var next = pool(eligible);
            assertTrue(eligible.containsAll(next));
            assertEquals(next.size(), new HashSet<>(next).size());
            assertTrue(next.size() >= Math.min(count, 3));
            assertEquals(Math.max(0, Math.min(3, count) * 2 - count),
                    next.stream().limit(3).filter(picked::contains).count(), "eligible=" + count);
        }
    }

    @Test void olderMixedHistoryOnlyAffectsCurrentlyEligibleDevelopers() {
        recordRound(ids(1, 20), List.of(7L, 3L), List.of(1L, 2L, 3L));
        var current = pool(List.of(1L, 2L, 3L, 4L, 5L, 7L, 21L, 22L));
        assertEquals(List.of(21L, 22L), current.subList(0, 2));
        assertTrue(Collections.disjoint(List.of(1L, 3L, 7L), current.subList(0, 3)));
        assertTrue(current.contains(2L));
        assertFalse(current.contains(6L));
    }

    @Test void olderSnapshotsWithoutProfileOrderStillRotate() {
        recordRound(ids(1, 20), List.of(), List.of());
        assertEquals(ids(21, 40), pool(ids(1, 46)));
    }
}
