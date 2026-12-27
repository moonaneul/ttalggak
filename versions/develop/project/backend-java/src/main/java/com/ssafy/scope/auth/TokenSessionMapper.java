package com.ssafy.scope.auth;

import java.time.LocalDateTime;
import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper @Profile("db")
public interface TokenSessionMapper {
    record Row(String id,long memberId,long authVersion,String accountType,LocalDateTime expiresAt,LocalDateTime revokedAt,LocalDateTime dbNow) {}
    record Refresh(String tokenHash,String sessionId,LocalDateTime consumedAt) {}
    String SESSION="SELECT id,member_id,auth_version,account_type,expires_at,revoked_at,UTC_TIMESTAMP(6) AS db_now FROM auth_token_sessions ";
    @Select(SESSION+"WHERE id=#{id}") Row find(String id);
    @Select(SESSION+"WHERE id=#{id} FOR UPDATE") Row lock(String id);
    @Insert("INSERT INTO auth_token_sessions(id,member_id,auth_version,account_type,created_at,expires_at) VALUES(#{id},#{member},#{version},#{type},UTC_TIMESTAMP(6),TIMESTAMPADD(SECOND,#{seconds},UTC_TIMESTAMP(6)))") void create(@Param("id")String id,@Param("member")long member,@Param("version")long version,@Param("type")String type,@Param("seconds")long seconds);
    @Insert("INSERT INTO auth_refresh_credentials(token_hash,session_id,created_at) VALUES(#{hash},#{session},UTC_TIMESTAMP(6))") void refresh(@Param("session")String session,@Param("hash")String hash);
    @Select("SELECT token_hash,session_id,consumed_at FROM auth_refresh_credentials WHERE token_hash=#{hash}") Refresh credential(String hash);
    @Update("UPDATE auth_refresh_credentials SET consumed_at=UTC_TIMESTAMP(6) WHERE token_hash=#{hash} AND consumed_at IS NULL") int consume(String hash);
    @Update("UPDATE auth_token_sessions SET revoked_at=COALESCE(revoked_at,UTC_TIMESTAMP(6)) WHERE id=#{id}") void revoke(String id);
    @Update("UPDATE auth_token_sessions SET revoked_at=COALESCE(revoked_at,UTC_TIMESTAMP(6)) WHERE member_id=#{member}") void revokeAll(long member);
    @Delete("DELETE FROM auth_token_sessions WHERE expires_at<=UTC_TIMESTAMP(6)") int cleanupSessions();
}
