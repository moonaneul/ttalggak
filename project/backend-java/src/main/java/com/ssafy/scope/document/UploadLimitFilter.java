package com.ssafy.scope.document;

import com.ssafy.scope.auth.SessionActor;
import com.ssafy.scope.common.ApiErrors;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.time.Clock;
import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.Semaphore;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

/** Shared by draft and workspace uploads. Count attempts before MVC resolves file parts. */
public final class UploadLimitFilter extends OncePerRequestFilter {
    private static final int LIMIT = 10;
    private static final long WINDOW_MS = 60_000;
    private final Map<Long, ArrayDeque<Long>> attempts = new HashMap<>();
    private final Semaphore slots = new Semaphore(8);
    private final ApiErrors errors;
    private final Clock clock;

    public UploadLimitFilter(ApiErrors errors) {
        this(errors, Clock.systemUTC());
    }

    UploadLimitFilter(ApiErrors errors, Clock clock) {
        this.errors = errors;
        this.clock = clock;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String type = request.getContentType();
        return type == null || !type.regionMatches(true, 0, "multipart/", 0, 10);
    }

    private synchronized long reserve(long memberId) {
        long now = clock.millis();
        long cutoff = now - WINDOW_MS;
        attempts.values().removeIf(times -> times.getLast() <= cutoff);
        if (attempts.size() >= 10_000 && !attempts.containsKey(memberId)) return 60;
        var times = attempts.computeIfAbsent(memberId, id -> new ArrayDeque<>());
        while (!times.isEmpty() && times.getFirst() <= cutoff) times.removeFirst();
        if (times.size() >= LIMIT) return Math.ceilDiv(times.getFirst() - cutoff, 1000L);
        times.addLast(now);
        return 0;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws IOException, ServletException {
        var auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth == null || !auth.isAuthenticated() || !(auth.getPrincipal() instanceof SessionActor actor)) {
            errors.write(request, response, 401, "AUTHENTICATION_REQUIRED", "로그인이 필요합니다.");
            return;
        }
        long retry = reserve(actor.memberId());
        if (retry > 0 || !slots.tryAcquire()) {
            response.setHeader("Retry-After", Long.toString(Math.max(1, retry)));
            errors.write(request, response, 429, "RATE_LIMITED", retry > 0
                ? "첨부 요청은 1분에 10회까지 가능해요. " + retry + "초 후 다시 시도해 주세요."
                : "첨부 요청이 많아요. 잠시 후 다시 시도해 주세요.");
            return;
        }
        try {
            chain.doFilter(request, response);
        } finally {
            slots.release();
        }
    }
}
