package com.ssafy.scope.matching;

import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import com.ssafy.scope.profile.ProfileMapper.ExperienceRow;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

class RecommendationRankingTest {
    private final JsonMapper json = JsonMapper.builder().build();
    private final JsonNode request = json.readTree("""
        {"sources":[
          {"kind":"POSTING","source_id":"posting-1-title","text":"공방 수업 예약 페이지"},
          {"kind":"POSTING","source_id":"posting-1-brief","text":"예약하고 결제까지 하고 싶음"},
          {"kind":"PROFILE","source_id":"profile-2","text":"무관한 소개"}],
         "payload":{"posting":{"items":[
           {"state":"UNDECIDED","title":"예외 처리","text":"대기 등록"},
           {"state":"EXCLUDED","title":"결제","text":"환불"}]},
           "candidates":[
             {"member_id":"1","skills":["Java"],"experiences":[{"title":"온라인 결제"}]},
             {"member_id":"2","skills":[],"experiences":[{"title":"공방"}]},
             {"member_id":"3","skills":[],"experiences":[{"title":"예약 관리"}]},
             {"member_id":"4","skills":[],"experiences":[{"implemented_features":["수업 예약을 구현"]}]}
           ]}}
        """);
    private List<RecommendationRanking.Match> shortlist(String result) {
        return RecommendationRanking.shortlist(request, json.readTree(result));
    }

    @Test void noConfirmedItemsStillUsePostingWithoutCountingExclusionsOrPrivateFields() {
        assertTrue(shortlist("{\"outcome\":\"NO_CANDIDATES\",\"candidates\":[]}").isEmpty());
        var candidates = RecommendationRanking.profiles(request);
        assertEquals(List.of("4"), candidates.stream().map(RecommendationRanking.Match::id).toList());
        assertEquals(List.of("수업","예약"), candidates.getFirst().hits());
        assertEquals(67, candidates.getFirst().percent());
        assertEquals(3, candidates.getFirst().total());
        assertFalse(candidates.stream().anyMatch(RecommendationRanking.Match::fromAi));
    }

    @Test void publicResultKeepsUpToThreeInAiOrderWithoutChangingStoredEvidence() {
        var ids = List.of("3", "1", "4", "2", "5");
        for (int count = 0; count <= ids.size(); count++) {
            var result = json.createObjectNode();
            result.put("outcome", count == 0 ? "NO_CANDIDATES" : "CANDIDATES");
            var candidates = result.putArray("candidates");
            for (var id : ids.subList(0, count)) {
                candidates.addObject().put("member_id", id).putArray("source_ids").add("profile-" + id);
            }
            var original = result.deepCopy();
            var view = RecommendationRanking.visibleResult(result);
            assertEquals(original, result);
            assertEquals(result.get("outcome"), view.get("outcome"));
            assertEquals(Math.min(3, count), view.get("candidates").size());
            for (int i = 0; i < Math.min(3, count); i++) {
                assertEquals(original.get("candidates").get(i), view.get("candidates").get(i));
            }
        }
    }

    @Test void aiOrderIsKeptWithoutFillingVacantSlots() {
        var candidates = shortlist("""
            {"candidates":[{"member_id":"1"},{"member_id":"4"}]}
            """);
        assertEquals(List.of("1","4"), candidates.stream().map(RecommendationRanking.Match::id).toList());
        assertTrue(candidates.getFirst().fromAi());
        assertEquals(0, candidates.getFirst().percent());
        assertTrue(candidates.getLast().fromAi());
    }

    @Test void neverMoreThanThreeOrMoreThanTheAuthorizedPool() {
        var candidates = shortlist("""
            {"candidates":[{"member_id":"3"},{"member_id":"2"},{"member_id":"1"},{"member_id":"4"}]}
            """);
        assertEquals(List.of("3","2","1"), candidates.stream().map(RecommendationRanking.Match::id).toList());
        var small = json.readTree("""
            {"payload":{"candidates":[{"member_id":"7"},{"member_id":"8"}]}}
            """);
        assertTrue(RecommendationRanking.profiles(small).isEmpty());
        assertTrue(RecommendationRanking.shortlist(json.createObjectNode(),json.createObjectNode()).isEmpty());
    }

    @Test void evidenceBelongsToTheSelectedMemberAndWasCited() {
        var query = json.readTree("""
           {"payload":{"candidates":[
             {"member_id":"7","experiences":[{"title":"예약","source_id":"a","implemented_features":["예약 개발"]},{"source_id":"b"}]},
             {"member_id":"8","experiences":[{"source_id":"c"}]}]}}
           """);
        var card = json.readTree("""
           {"member_id":"7","source_ids":["a","c","profile-7"]}
           """);
        assertEquals(List.of(new MatchingDtos.ExperienceEvidence("a","예약",List.of("예약 개발"))),
                RecommendationService.citedExperience(query, card));
    }

    @Test void knownRequirementsAndWholeTechnologyNamesCount() {
        var query = json.readTree("""
            {"payload":{"posting":{"items":[{"state":"KNOWN","title":"Java MySQL","text":"좌석 선택"}]}}}
            """);
        var criteria = RecommendationRanking.criteria(query);
        assertEquals(List.of("mysql","좌석"), criteria.hits("JavaScript MYSQL 좌석을"));
    }

    private ExperienceRow project(int id, String title, String body) {
        return new ExperienceRow(id, 1, title, "담당", body, null, null, false, null, 1);
    }

    @Test void olderProjectsCountWithoutDilution() {
        var terms = new RecommendationRanking.Criteria(java.util.Map.of("배송",1, "조회",1, "java",1));
        var history = new java.util.ArrayList<ExperienceRow>();
        for (int i=1; i<=30; i++) history.add(project(i, "업무"+i,
                i<=5 ? "배송 상태 조회 화면 " + i + " 구현" : "Java 재고 집계 " + i));
        assertEquals(5, RecommendationRanking.relatedCount(terms, history, List.of()));
        assertEquals(1, RecommendationRanking.relatedCount(terms, List.of(history.get(0), history.get(29)), List.of()));
        var selected = RecommendationRanking.selected(terms, history);
        assertEquals(3, selected.size());
        assertTrue(selected.stream().allMatch(e -> e.id() <= 5));
    }

    @Test void duplicateClaimsAndPlansDoNotAddProjects() {
        var terms = new RecommendationRanking.Criteria(java.util.Map.of("예약",1, "조회",1, "java",1));
        var history = List.of(project(1,"공방","예약 조회 구현"),project(2,"공 방","예약 조회 구현 완료"),
            project(3,"다른 이름","예약 조회 구현"),project(4,"상품","예약 조회 구현 예정"),
            project(5,"제외","다른 팀이 예약 조회 구현"),project(6,"개발","Java 조회"));
        assertEquals(1, RecommendationRanking.relatedCount(terms, history, List.of()));
    }
}
