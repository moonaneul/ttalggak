package com.ssafy.scope.common;

import org.apache.ibatis.annotations.*;
import org.springframework.context.annotation.Profile;

@Mapper @Profile("db")
public interface IdempotencyMapper {
    record Stored(String requestHash, String status, String responseJson, boolean expired) {}
    @Select("SELECT request_hash,status,response_json,(expires_at<=UTC_TIMESTAMP(6)) AS expired FROM idempotency_keys WHERE actor_id=#{actor} AND operation=#{operation} AND idempotency_key=#{key} FOR UPDATE")
    Stored lock(@Param("actor") long actor, @Param("operation") String operation, @Param("key") String key);
    @Insert("INSERT INTO idempotency_keys(created_at,actor_id,operation,idempotency_key,request_hash,expires_at) VALUES(UTC_TIMESTAMP(6),#{actor},#{operation},#{key},#{hash},DATE_ADD(UTC_TIMESTAMP(6),INTERVAL 24 HOUR))")
    void reserve(@Param("actor") long actor, @Param("operation") String operation, @Param("key") String key, @Param("hash") String hash);
    @Update("UPDATE idempotency_keys SET status='COMPLETED',response_json=#{response} WHERE actor_id=#{actor} AND operation=#{operation} AND idempotency_key=#{key} AND status='IN_PROGRESS'")
    int complete(@Param("actor") long actor, @Param("operation") String operation, @Param("key") String key, @Param("response") String response);
}
