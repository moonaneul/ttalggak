package com.ssafy.scope.matching;
import com.ssafy.scope.draft.DraftHash;import com.ssafy.scope.consultation.ConsultationPolicy;
import org.springframework.stereotype.Component;
@Component
public class RecommendationPolicy {
    public static final String VERSION="recommend-dev-v1";
    public static final String TEXT="공개한 공고와 추천 참여에 동의한 개발자의 공개 기술·최근 작업 경험을 AI에 전달해 후보와 추천 이유를 받습니다. 추천은 개발자의 현재 가능 여부·경험을 보장하지 않으며, 지원 요청과 계약은 직접 결정합니다. 이 작업의 AI 사용 동의를 철회하면 추천 결과를 다시 사용할 수 없습니다.";
    private final DraftHash hashes;public RecommendationPolicy(DraftHash hashes){this.hashes=hashes;}
    public String hash(){return hashes.sha(TEXT);}public ConsultationPolicy.View view(){return new ConsultationPolicy.View(VERSION,TEXT,hash(),true);}
}
