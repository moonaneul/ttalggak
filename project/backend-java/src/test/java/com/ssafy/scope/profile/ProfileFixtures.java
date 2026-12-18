package com.ssafy.scope.profile;

import java.net.http.HttpResponse;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.assertEquals;

/** Publishes complete synthetic profiles through the same API used by the Vue form. */
public final class ProfileFixtures {
    @FunctionalInterface
    public interface Request {
        HttpResponse<String> call(String method, String path, Object body, String key, boolean csrf) throws Exception;
    }

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private ProfileFixtures() {}

    public static JsonNode publish(Request request, JdbcTemplate jdbc, Map<String, Object> desired) throws Exception {
        Map<String, Object> fields = new LinkedHashMap<>(desired);
        if (((List<?>) fields.get("skills")).isEmpty()) {
            jdbc.update("INSERT IGNORE INTO skills(created_at,code,name) VALUES(UTC_TIMESTAMP(6),'TEST_PROFILE_WEB','합성 웹 개발 기술')");
            Long skill = jdbc.queryForObject("SELECT id FROM skills WHERE code='TEST_PROFILE_WEB'", Long.class);
            fields.put("skills", List.of(Map.of("skillId", Long.toString(skill))));
        }
        JsonNode current = data(request.call("GET", "/members/me/profile", null, null, false));
        if (current.isNull()) {
            Map<String, Object> draft = new LinkedHashMap<>(fields);
            draft.put("isPublic", false);
            draft.put("matchingOptIn", false);
            draft.put("availableForNewWork", false);
            draft.put("expectedRowVersion", 0);
            current = data(request.call("PUT", "/members/me/profile", draft, key(), true));
        }
        long version = current.path("rowVersion").asLong();
        if (current.path("experiences").isEmpty()) {
            JsonNode experience = data(request.call("POST", "/members/me/experiences", Map.of(
                "title", "합성 메뉴·예약 프로젝트", "roleName", "개발", "summary", "메뉴 소개와 예약 API 구현",
                "ongoing", false, "expectedVersion", version), key(), true));
            version = experience.path("profileRowVersion").asLong();
        }
        fields.put("expectedRowVersion", version);
        return data(request.call("PUT", "/members/me/profile", fields, key(), true));
    }

    private static JsonNode data(HttpResponse<String> response) {
        assertEquals(200, response.statusCode(), response.body());
        return JSON.readTree(response.body()).path("data");
    }

    private static String key() { return UUID.randomUUID().toString(); }
}
