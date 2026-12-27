package com.ssafy.scope.agreement;
import com.ssafy.scope.consultation.ConsultationPolicy;import com.ssafy.scope.draft.DraftHash;import org.springframework.stereotype.Component;
@Component
public class ChangePolicy {
    public static final String VERSION="change-dev-v1";
    public static final String TEXT="현재 확정 계약의 조건·금액·검수 기준과 추가 요청을 AI에 전달해 기존 범위의 오류 수정·계약 변경 후보·확인할 점을 받습니다. AI는 금액·기간을 정하거나 계약을 자동 변경하지 않습니다. 최종 변경안은 양측이 같은 전체 계약본에 동의합니다. 연락처·계좌·비밀번호 등은 입력하지 마세요. 작업별 동의 철회 시 이전 결과를 사용할 수 없습니다.";
    private final DraftHash hashes;public ChangePolicy(DraftHash hashes){this.hashes=hashes;}public String hash(){return hashes.sha(TEXT);}public ConsultationPolicy.View view(){return new ConsultationPolicy.View(VERSION,TEXT,hash(),true);}
}
