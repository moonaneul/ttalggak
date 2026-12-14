package com.ssafy.scope.auth;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;
@Mapper @Profile("db")
public interface MemberMapper {
 @Select("SELECT password_hash IS NOT NULL FROM members WHERE id=#{id}") boolean hasLocalPassword(long id);
 @Select("SELECT id,login_id,nickname,password_hash,account_type,status,auth_version FROM members WHERE login_id=#{loginId}") Member findLogin(String loginId);
 @Select("SELECT id,login_id,nickname,NULL AS password_hash,account_type,status,auth_version FROM members WHERE id=#{id}") Member findPublic(long id);
 @Select("SELECT id,login_id,nickname,password_hash,account_type,status,auth_version FROM members WHERE id=#{id} FOR UPDATE") Member lock(long id);
 @Select("SELECT EXISTS(SELECT 1 FROM members WHERE nickname=#{nickname})")
 boolean nicknameTaken(@Param("nickname") String nickname);
 @Insert("INSERT INTO members(created_at,login_id,nickname,password_hash,account_type,status,auth_version) VALUES(UTC_TIMESTAMP(6),#{loginId},#{nickname},#{passwordHash},'USER','ACTIVE',0)") void insert(@Param("loginId")String loginId,@Param("nickname")String nickname,@Param("passwordHash")String passwordHash);
 @Select("""
     SELECT m.id,m.login_id,m.nickname,NULL AS password_hash,m.account_type,m.status,m.auth_version
     FROM member_social_accounts s JOIN members m ON m.id=s.member_id
     WHERE s.provider=#{provider} AND s.provider_user_id=CAST(#{subject} AS BINARY)
     """)
 Member findSocial(@Param("provider") String provider,@Param("subject") String subject);
 @Select("SELECT provider FROM member_social_accounts WHERE member_id=#{memberId} ORDER BY provider")
 java.util.List<String> linkedProviders(@Param("memberId") long memberId);
 @Insert("""
     INSERT INTO member_social_accounts(provider,provider_user_id,member_id,created_at)
     VALUES(#{provider},CAST(#{subject} AS BINARY),#{memberId},UTC_TIMESTAMP(6))
     """)
 void insertSocial(@Param("provider") String provider,@Param("subject") String subject,@Param("memberId") long memberId);
 @Insert("INSERT INTO consent_events(created_at,member_id,purpose,policy_version,granted,content_hash) VALUES(UTC_TIMESTAMP(6),#{memberId},#{purpose},#{version},1,#{hash})") void consent(@Param("memberId")long memberId,@Param("purpose")String purpose,@Param("version")String version,@Param("hash")String hash);
 @Update("UPDATE members SET auth_version=auth_version+1 WHERE id=#{id} AND auth_version=#{version}") int bumpAuthVersion(@Param("id")long id,@Param("version")long version);
 @Update("UPDATE members SET password_hash=#{hash},auth_version=auth_version+1 WHERE id=#{id} AND auth_version=#{version}") int changePassword(@Param("id")long id,@Param("version")long version,@Param("hash")String hash);
}
