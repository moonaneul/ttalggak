package com.ssafy.scope.profile;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.springframework.stereotype.Component;

@Component
public class ProfilePolicy {
    public static final String VERSION="profile-dev-v1";
    public static final String PUBLIC="프로필 공개를 선택하면 등록한 소개·사용 기술·작업 경험·포트폴리오 링크가 다른 로그인 사용자에게 공개됩니다. 언제든 공개를 해제할 수 있습니다.";
    public static final String RECOMMEND="AI 추천 참여를 선택하면 공개 프로필·사용 기술·작업 경험이 의뢰와의 적합도 추천에 사용됩니다. 실제 추천에는 공개·추천 참여·신규 작업 가능 및 계정 상태를 함께 확인합니다. 참여를 해제할 수 있습니다.";
    public record View(String version,String publicNotice,String publicNoticeHash,String recommendationNotice,String recommendationNoticeHash,boolean developmentDraft) {}
    public View view() { return new View(VERSION,PUBLIC,hash(PUBLIC),RECOMMEND,hash(RECOMMEND),true); }
    public String hash(String text) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8))); }
        catch (Exception e) { throw new IllegalStateException(e); }
    }
}
