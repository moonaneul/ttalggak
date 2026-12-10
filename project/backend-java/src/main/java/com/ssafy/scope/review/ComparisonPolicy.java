package com.ssafy.scope.review;
import com.ssafy.scope.consultation.ConsultationPolicy;import com.ssafy.scope.draft.DraftHash;import org.springframework.stereotype.Component;
@Component
public class ComparisonPolicy {
    public static final String VERSION="compare-dev-v1";
    public static final String TEXT="현재 공고와 실제 제출된 지원서의 기능별 답변·견적·기간·작업 계획·추가 비용, 최신 조건 협의 제안을 AI에 전달해 누락·확인 필요 항목을 받습니다. 연락처·계좌·비밀번호 등은 입력하지 마세요. 프로필 원문은 이 분석에 보내지 않습니다. 협의 답변은 미확정 제안이며 AI가 원지원서·계약·금액을 자동 변경하지 않습니다. 작업별 사용 동의를 철회하면 이전 결과를 사용할 수 없습니다.";
    private final DraftHash hashes;public ComparisonPolicy(DraftHash hashes){this.hashes=hashes;}public String hash(){return hashes.sha(TEXT);}public ConsultationPolicy.View view(){return new ConsultationPolicy.View(VERSION,TEXT,hash(),true);}
}
