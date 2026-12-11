package com.ssafy.scope.auth;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component @Profile("db") @ConditionalOnProperty(name="app.auth.jwt.enabled",havingValue="true")
public class TokenSessionCleanup {
    private final TokenSessionService tokens;
    public TokenSessionCleanup(TokenSessionService tokens){this.tokens=tokens;}
    @Scheduled(fixedDelayString="${app.auth.jwt.cleanup-delay-ms:60000}") public void cleanup(){tokens.cleanupExpired();}
}
