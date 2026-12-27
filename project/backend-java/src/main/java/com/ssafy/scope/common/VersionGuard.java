package com.ssafy.scope.common;

public final class VersionGuard {
    private VersionGuard() {}
    public static void matches(long actual, long expected) {
        if (actual != expected) throw new ApiException(409, "STALE_REVISION", "다른 화면에서 변경되었습니다. 최신 내용을 다시 불러와 주세요.");
    }
    public static long ifMatch(String value) {
        if (value == null || !value.matches("\"(0|[1-9][0-9]{0,18})\""))
            throw new ApiException(400, "VALIDATION_FAILED", "If-Match에 대상의 버전을 큰따옴표로 감싸 보내 주세요.");
        try { return Long.parseLong(value.substring(1, value.length() - 1)); }
        catch (NumberFormatException e) { throw new ApiException(400, "VALIDATION_FAILED", "버전 범위를 확인해 주세요."); }
    }
}
