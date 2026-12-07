package com.ssafy.scope.auth;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface MemberMapper {
 @Select("SELECT id,login_id,nickname,password_hash,account_type,status,auth_version FROM members WHERE login_id=#{loginId}") Member findLogin(String loginId);
 @Select("SELECT id,login_id,nickname,NULL AS password_hash,account_type,status,auth_version FROM members WHERE id=#{id}") Member findPublic(long id);
 @Select("SELECT id,login_id,nickname,password_hash,account_type,status,auth_version FROM members WHERE id=#{id} FOR UPDATE") Member lock(long id);
 @Insert("INSERT INTO members(created_at,login_id,nickname,password_hash,account_type,status,auth_version) VALUES(UTC_TIMESTAMP(6),#{loginId},#{nickname},#{passwordHash},'USER','ACTIVE',0)") void insert(@Param("loginId")String loginId,@Param("nickname")String nickname,@Param("passwordHash")String passwordHash);
 @Insert("INSERT INTO consent_events(created_at,member_id,purpose,policy_version,granted,content_hash) VALUES(UTC_TIMESTAMP(6),#{memberId},#{purpose},#{version},1,#{hash})") void consent(@Param("memberId")long memberId,@Param("purpose")String purpose,@Param("version")String version,@Param("hash")String hash);
 @Update("UPDATE members SET password_hash=#{hash},auth_version=auth_version+1 WHERE id=#{id} AND auth_version=#{version}") int changePassword(@Param("id")long id,@Param("version")long version,@Param("hash")String hash);
}
