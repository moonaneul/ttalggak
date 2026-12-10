package com.ssafy.scope.common;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.*;
import java.util.function.Supplier;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

@Service @Profile("db")
public class IdempotentCommands {
    private final IdempotencyMapper keys;
    private final JsonMapper json;
    public IdempotentCommands(IdempotencyMapper keys, JsonMapper json) { this.keys=keys; this.json=json; }

    // Caller must first lock and reauthorize members[actor] in the same transaction.
    // This parent lock serializes commands even when no idempotency row exists yet.
    @Transactional(propagation=Propagation.MANDATORY)
    public <T> T run(long actor, String operation, String key, Object input, Class<T> type, Supplier<T> action) {
        if (key == null || !key.matches("[A-Za-z0-9._:-]{1,100}"))
            throw new ApiException(400, "VALIDATION_FAILED", "Idempotency-Key를 1~100자의 영문·숫자·._:-로 보내 주세요.");
        if (operation.length()>60) throw new IllegalArgumentException("Operation identifier too long");
        String keyHash=sha(key);
        String requestHash=sha(json.writeValueAsString(sorted(json.convertValue(input,Object.class))));
        var stored=keys.lock(actor,operation,keyHash);
        if (stored!=null) {
            if (!stored.requestHash().equals(requestHash))
                throw new ApiException(409,"IDEMPOTENCY_CONFLICT","같은 요청 키로 다른 내용을 보낼 수 없습니다.");
            if (stored.expired()) throw new ApiException(409,"IDEMPOTENCY_EXPIRED","기존 요청 키가 만료되었습니다. 최신 내용을 확인하고 새 키로 요청해 주세요.");
            if (!stored.status().equals("COMPLETED")) throw new ApiException(409,"STATE_CONFLICT","처리 중인 요청입니다.");
            return json.readValue(stored.responseJson(),type);
        }
        keys.reserve(actor,operation,keyHash,requestHash);
        T result=action.get();
        if (keys.complete(actor,operation,keyHash,json.writeValueAsString(result))!=1) throw new IllegalStateException("Lost idempotency reservation");
        return result;
    }
    private Object sorted(Object value) {
        if (value instanceof Map<?,?> map) {
            var result=new TreeMap<String,Object>();
            map.forEach((k,v)->result.put((String)k,sorted(v)));
            return result;
        }
        if (value instanceof List<?> list) return list.stream().map(this::sorted).toList();
        return value;
    }
    private String sha(String value) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8))); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
}
