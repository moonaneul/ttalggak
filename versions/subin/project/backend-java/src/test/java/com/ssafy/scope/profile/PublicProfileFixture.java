package com.ssafy.scope.profile;

import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import static org.junit.jupiter.api.Assertions.assertEquals;

/** Shared inputs only. Tests create the profile, experience and consent through HTTP. */
public final class PublicProfileFixture {
    private PublicProfileFixture() {}

    public static List<Map<String, String>> skills(JdbcTemplate jdbc) {
        assertEquals("ddalkkak_auth_test", jdbc.queryForObject("SELECT DATABASE()", String.class));
        jdbc.update("INSERT INTO skills(created_at,code,name) VALUES(UTC_TIMESTAMP(6),'JAVA','Java') ON DUPLICATE KEY UPDATE name='Java'");
        var id = jdbc.queryForObject("SELECT id FROM skills WHERE code='JAVA'", Long.class);
        return List.of(Map.of("skillId", Long.toString(id)));
    }

    public static Map<String, Object> experience(long version) {
        return Map.of("expectedVersion", version, "title", "예약 시스템",
                "roleName", "백엔드 개발자", "summary", "예약 시간의 중복 여부 검사와 변경 이력을 구현했습니다.",
                "ongoing", false);
    }
}
