package com.ssafy.scope;
import java.util.Map;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;
import org.springframework.context.annotation.Profile;
/** Read-only environment probe; no business API or user authorization implementation. */
@Mapper
@Profile("db")
public interface DatabaseProbeMapper {
    @Select("SELECT (SELECT COUNT(*) FROM members) AS memberCount, "
        + "(SELECT COUNT(*) FROM workspaces) AS workspaceCount, "
        + "(SELECT COUNT(*) FROM agreement_revisions WHERE status='CONFIRMED') AS confirmedVersionCount")
    Map<String, Object> selectFixtureCounts();
}
