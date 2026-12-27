package com.ssafy.scope.consultation;
import com.ssafy.scope.draft.DraftHash;
import org.springframework.stereotype.Component;
@Component
public class ConsultationPolicy {
    public static final String VERSION="consult-dev-v1";
    public static final String TEXT="이 상담에서 작성한 의뢰 설명·기능·조건·예산·희망 완료일을 AI 서비스에 전달해 초안과 추가 질문을 받습니다. 연락처·계좌·비밀번호 등 불필요한 개인정보는 입력하지 마세요. AI 제안은 자동으로 공고나 계약에 반영되지 않습니다. 작업별 사용 동의를 철회하면 결과를 사용할 수 없습니다.";
    private final DraftHash hashes;
    public ConsultationPolicy(DraftHash hashes){this.hashes=hashes;}
    public record View(String version,String content,String sha256,boolean developmentDraft) {}
    public View view(){return new View(VERSION,TEXT,hashes.sha(TEXT),true);}
    public String hash(){return hashes.sha(TEXT);}
}
