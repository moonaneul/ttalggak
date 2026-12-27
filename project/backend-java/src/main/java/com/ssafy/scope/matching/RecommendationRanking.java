package com.ssafy.scope.matching;

import com.ssafy.scope.profile.ProfileMapper.ExperienceRow;
import java.util.*;
import java.util.regex.Pattern;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ArrayNode;

/** Rank the profiles in the authorized snapshot without modifying the AI evidence. */
final class RecommendationRanking {
    static final int SIZE = 3;
    private static final Pattern WORD = Pattern.compile("[가-힣]{2,}|[a-z][a-z0-9+#]*");
    private static final Pattern ENDING = Pattern.compile(
            "(?<=^[가-힣]{2,})(?:에서|으로|까지|부터|하려고|하고|하는|하기|할|을|를|과|와|에|가|은|는|이|로|도|의)$");
    private static final Set<String> COMMON = Set.of("개발","기능","구현","사용","서비스","페이지","웹사이트",
            "웹페이지","이용","가능","지원","제작","작업","필요","싶어요","싶음","싶은","사람","사람들","주세요",
            "있게","있도록","있는","없음","제공","통해","대한","조건","여부","포함","제외","미정","확인","질문","합니다","전에","하고","싶습니다","사람을","요청","먼저","고객","위해","원합니다");
    record Match(String id, JsonNode ai, List<String> hits, int total) {
        int percent() { return total == 0 ? 0 : (int)Math.round(100.0 * hits.size() / total); }
        boolean fromAi() { return ai != null; }
    }

    private static Set<String> words(String value) {
        var result = new LinkedHashSet<String>();
        var matcher = WORD.matcher(value.toLowerCase(Locale.ROOT));
        while (matcher.find()) {
            String word = ENDING.matcher(matcher.group()).replaceFirst("");
            if (word.length() >= 2 && !COMMON.contains(word)) result.add(word);
        }
        return result;
    }

    record Criteria(Map<String,Integer> weights) {
        List<String> hits(String evidence) {
            var tokens = words(evidence);
            return weights.keySet().stream().filter(term -> tokens.contains(term)
                    || (term.charAt(0) >= '가' && tokens.stream().anyMatch(t -> t.contains(term)))).toList();
        }
        int score(List<String> hits) {
            // Cover more distinct terms first, then prefer terms repeated across posting fields.
            return hits.size() * (weightTotal() + 1) + hits.stream().mapToInt(weights::get).sum();
        }
        int weightTotal() { return weights.values().stream().mapToInt(Integer::intValue).sum(); }
    }

    // Match task actions, not the names of tools already credited in the stack score.
    private static final Pattern OPERATION = Pattern.compile(
            "조회|표시|입력|접수|예약|신청|배정|정렬|결제|환불|등록|검색|취소|변경|집계|저장|알림|발송|승인|차단|검수|정산|검증|추천|관리|자동화|동기화|연동|다운로드|업로드");
    private static final Pattern TECH = Pattern.compile(
            "java|spring|boot|mysql|vue|react|javascript|typescript|html|css|python|fastapi|postgresql");
    private static final Pattern NOT_PERFORMED = Pattern.compile(
            "예정|계획|기획만|설계만|미구현|경험이? 없|하지 않|못했|다른 팀|동료가|타사가|문서만|담당하지|구현하지");

    static int relevance(Criteria terms, String summary) {
        if (summary == null || NOT_PERFORMED.matcher(summary).find()) return 0;
        var hits = terms.hits(summary).stream().filter(t -> !TECH.matcher(t).matches()).toList();
        if (hits.size() < 2 || hits.stream().noneMatch(t -> OPERATION.matcher(t).find())) return 0;
        return terms.score(hits);
    }

    static List<ExperienceRow> selected(
            Criteria terms, List<ExperienceRow> all) {
        if (all.size() <= 3) return all;
        var ordered = new ArrayList<>(all);
        var scores = new HashMap<Long,Integer>();
        for (var e : all) scores.put(e.id(), relevance(terms, e.summary()));
        ordered.sort(Comparator.<ExperienceRow>comparingInt(e -> scores.get(e.id()))
                .thenComparingLong(e -> e.id()));
        return ordered.subList(ordered.size() - 3, ordered.size());
    }

    static int relatedCount(Criteria terms, List<ExperienceRow> all,
                            List<MatchingDtos.ExperienceEvidence> cited) {
        var ids = new HashSet<String>();
        for (var e : cited) ids.add(e.sourceId());
        var projects = new HashSet<String>();
        var summaries = new HashSet<String>();
        int count = 0;
        for (var e : all) {
            if (!ids.contains("experience-" + e.id() + "-v" + e.rowVersion()) && relevance(terms, e.summary()) == 0) continue;
            var title = e.title().replaceAll("\\s+", "").toLowerCase(Locale.ROOT);
            var body = e.summary().replaceAll("\\s+", "").toLowerCase(Locale.ROOT);
            if (!title.isBlank() && !body.isBlank() && projects.add(title) && summaries.add(body)) count++;
        }
        return count;
    }

    static Criteria criteria(JsonNode request) {
        var terms = new LinkedHashMap<String,Integer>();
        var excluded = new HashSet<String>();
        for (var item : request.path("payload").path("posting").path("items")) {
            var state = item.path("state").asText();
            if ("UNDECIDED".equals(state)) continue;
            var tokens = words(item.path("title").asText() + " " + item.path("text").asText());
            if ("EXCLUDED".equals(state)) excluded.addAll(tokens);
            else tokens.forEach(word -> terms.merge(word, 1, Integer::sum));
        }
        for (var source : request.path("sources")) {
            var id = source.path("source_id").asText();
            if ("POSTING".equals(source.path("kind").asText()) && (id.endsWith("-title") || id.endsWith("-brief")))
                words(source.path("text").asText()).forEach(word -> terms.merge(word, 1, Integer::sum));
        }
        terms.keySet().removeAll(excluded);
        return new Criteria(Collections.unmodifiableMap(terms));
    }

    static List<Match> profiles(JsonNode request) {
        return shortlist(request, null);
    }

    // Keep the validated model envelope intact. Both API views expose only selectable candidates.
    static JsonNode visibleResult(JsonNode validatedResult) {
        JsonNode view = validatedResult.deepCopy();
        var candidates = (ArrayNode) view.required("candidates");
        while (candidates.size() > SIZE) candidates.remove(candidates.size() - 1);
        return view;
    }

    static List<Match> shortlist(JsonNode request, JsonNode result) {
        var terms = criteria(request);
        int total = terms.weights().size();
        var profiles = new LinkedHashMap<String, List<String>>();
        var fallback = new HashSet<String>();
        for (var candidate : request.path("payload").path("candidates")) {
            var evidence = new StringJoiner(" ");
            candidate.path("skills").forEach(s -> evidence.add(s.asText()));
            boolean skillHit = !terms.hits(evidence.toString()).isEmpty();
            boolean workHit = false;
            for (var exp : candidate.path("experiences")) {
                evidence.add(exp.path("title").asText());
                for (var feature : exp.path("implemented_features")) {
                    var summary = feature.asText();
                    evidence.add(summary);
                    if (!terms.hits(summary).isEmpty()) workHit = true;
                }
            }
            String id = candidate.path("member_id").asText();
            profiles.put(id, terms.hits(evidence.toString()));
            if (skillHit || workHit) fallback.add(id);
        }
        var list = new ArrayList<Match>();
        // An empty successful response is a decision. Only an unavailable model uses profile search.
        if (result != null) {
            for (var candidate : result.path("candidates")) {
                String id = candidate.path("member_id").asText();
                var hits = profiles.remove(id);
                if (hits != null) list.add(new Match(id, candidate, hits, total));
                if (list.size() == SIZE) break;
            }
            return List.copyOf(list);
        }
        profiles.entrySet().stream().filter(e -> fallback.contains(e.getKey()))
                .sorted(Comparator.<Map.Entry<String,List<String>>>comparingInt(e -> terms.score(e.getValue())).reversed())
                .limit(SIZE - list.size())
                .forEach(e -> list.add(new Match(e.getKey(), null, e.getValue(), total)));
        return List.copyOf(list);
    }
}
