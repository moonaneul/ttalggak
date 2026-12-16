package com.ssafy.scope.profile;

import java.time.LocalDate;
import java.util.List;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper @Profile("db")
public interface ProfileMapper {
    record ProfileRow(long id,long memberId,String headline,String bio,String field,boolean isPublic,
        boolean matchingOptIn,boolean availableForNewWork,boolean isRestricted,long rowVersion) {}
    record SkillRow(long id,String code,String name) {}
    record ExperienceRow(long id,long profileId,String title,String roleName,String summary,
        LocalDate startMonth,LocalDate endMonth,boolean isOngoing,String portfolioUrl,long rowVersion) {}
    record VisibleVersion(String memberId,long rowVersion) {}
    // Same access conditions as ProfileService.publicView. No private rows or owner override.
    @Select("""
        <script>
        SELECT CAST(p.member_id AS CHAR) AS member_id, p.row_version
        FROM developer_profiles p JOIN members m ON m.id=p.member_id
        WHERE m.account_type='USER' AND m.status='ACTIVE' AND p.is_public=1
          AND p.matching_opt_in=1 AND p.is_restricted=0 AND p.member_id IN
        <foreach collection="ids" item="id" open="(" separator="," close=")">#{id}</foreach>
        </script>
        """)
    List<VisibleVersion> visibleVersions(@Param("ids") List<Long> ids);
    String PROFILE="SELECT id,member_id,headline,bio,field,is_public,matching_opt_in,available_for_new_work,is_restricted,row_version FROM developer_profiles ";
    @Select(PROFILE+"WHERE member_id=#{member}") ProfileRow find(long member);
    @Select(PROFILE+"WHERE member_id=#{member} FOR UPDATE") ProfileRow lock(long member);
    @Select(PROFILE+"WHERE member_id=#{member} FOR SHARE") ProfileRow lockForReading(long member);
    @Select("SELECT id,code,name FROM skills WHERE code LIKE #{pattern} ESCAPE '!' OR name LIKE #{pattern} ESCAPE '!' ORDER BY name,id LIMIT #{limit}")
    List<SkillRow> searchSkills(@Param("pattern") String pattern,@Param("limit") int limit);
    @Select("SELECT id,code,name FROM skills WHERE id=#{id}") SkillRow skill(long id);
    @Select("SELECT s.id,s.code,s.name FROM skills s JOIN profile_skills ps ON ps.skill_id=s.id WHERE ps.profile_id=#{profile} ORDER BY s.id") List<SkillRow> skills(long profile);
    @Insert("INSERT INTO developer_profiles(created_at,member_id,headline,bio,field,experience_json,is_public,matching_opt_in,available_for_new_work,row_version) VALUES(UTC_TIMESTAMP(6),#{member},#{input.headline},#{input.bio},#{input.field},'[]',#{input.isPublic},#{input.matchingOptIn},#{input.availableForNewWork},1)")
    void insert(@Param("member") long member,@Param("input") ProfileDtos.SaveProfile input);
    @Update("UPDATE developer_profiles SET headline=#{input.headline},bio=#{input.bio},field=#{input.field},is_public=#{input.isPublic},matching_opt_in=#{input.matchingOptIn},available_for_new_work=#{input.availableForNewWork},row_version=row_version+1 WHERE id=#{id} AND row_version=#{input.expectedRowVersion}")
    int update(@Param("id") long id,@Param("input") ProfileDtos.SaveProfile input);
    @Delete("DELETE FROM profile_skills WHERE profile_id=#{profile}") void clearSkills(long profile);
    @Insert("INSERT INTO profile_skills(created_at,profile_id,skill_id) VALUES(UTC_TIMESTAMP(6),#{profile},#{skill})") void addSkill(@Param("profile") long profile,@Param("skill") long skill);
    @Select("SELECT id,profile_id,title,role_name,summary,start_month,end_month,is_ongoing,portfolio_url,row_version FROM developer_experiences WHERE profile_id=#{profile} ORDER BY id") List<ExperienceRow> experiences(long profile);
    @Select("SELECT id,profile_id,title,role_name,summary,start_month,end_month,is_ongoing,portfolio_url,row_version FROM developer_experiences WHERE id=#{id} AND profile_id=#{profile}")
    ExperienceRow experience(@Param("profile") long profile,@Param("id") long id);
    @Insert("INSERT INTO developer_experiences(profile_id,title,role_name,summary,start_month,end_month,is_ongoing,portfolio_url) VALUES(#{profile},#{input.title},#{input.roleName},#{input.summary},#{start},#{end},#{input.ongoing},#{input.portfolioUrl})")
    void insertExperience(@Param("profile") long profile,@Param("input") ProfileDtos.SaveExperience input,@Param("start") LocalDate start,@Param("end") LocalDate end);
    @Select("SELECT LAST_INSERT_ID()") long lastInsertId();
    @Update("UPDATE developer_experiences SET title=#{input.title},role_name=#{input.roleName},summary=#{input.summary},start_month=#{start},end_month=#{end},is_ongoing=#{input.ongoing},portfolio_url=#{input.portfolioUrl},row_version=row_version+1 WHERE id=#{id} AND profile_id=#{profile} AND row_version=#{input.expectedVersion}")
    int updateExperience(@Param("profile") long profile,@Param("id") long id,@Param("input") ProfileDtos.SaveExperience input,@Param("start") LocalDate start,@Param("end") LocalDate end);
    @Delete("DELETE FROM developer_experiences WHERE id=#{id} AND profile_id=#{profile} AND row_version=#{version}")
    int deleteExperience(@Param("profile") long profile,@Param("id") long id,@Param("version") long version);
    @Update("UPDATE developer_profiles SET row_version=row_version+1 WHERE id=#{id}") void touch(long id);
    @Insert("INSERT INTO consent_events(created_at,member_id,purpose,policy_version,granted,content_hash) VALUES(UTC_TIMESTAMP(6),#{member},#{purpose},'profile-dev-v1',#{granted},#{hash})")
    void consent(@Param("member") long member,@Param("purpose") String purpose,@Param("granted") boolean granted,@Param("hash") String hash);
}
