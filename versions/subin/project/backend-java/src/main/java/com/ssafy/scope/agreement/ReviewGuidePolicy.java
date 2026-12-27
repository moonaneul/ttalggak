package com.ssafy.scope.agreement;
import com.ssafy.scope.consultation.ConsultationPolicy;import com.ssafy.scope.draft.DraftHash;import org.springframework.stereotype.Component;
@Component
public class ReviewGuidePolicy {
    public static final String VERSION="review-guide-dev-v1";
    public static final String TEXT="현재 확정 계약의 검수 기준과 현재 납품본·개발자 자체 확인·수정/재납품·도움 응답을 AI에 전달해 확인 순서를 받습니다. AI는 사이트를 직접 실행하거나 합격 판정을 하지 않습니다. 예상 결과는 계약 그대로 유지하고 최종 검수 결과는 사장님이 기록합니다. 연락처·계좌·비밀번호 등은 입력하지 마세요. 작업별 동의 철회 시 이전 안내를 사용할 수 없습니다.";
    private final DraftHash hashes;public ReviewGuidePolicy(DraftHash hashes){this.hashes=hashes;}public String hash(){return hashes.sha(TEXT);}public ConsultationPolicy.View view(){return new ConsultationPolicy.View(VERSION,TEXT,hash(),true);}
}
