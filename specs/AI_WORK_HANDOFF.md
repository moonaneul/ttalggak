# Work B 인수인계

Work A의 현재 저장소는 `C:/ssafy_workspace/ttalggak/repository`다. 현재 열람 가능한 Work 목록 및 이 저장소의 Git worktree 목록에 별도 AI 작업 공간을 확인할 근거가 없었다. 다른 작업 공간의 실행, 파일 또는 Git 기준을 가정하지 않는다.

| 업무 | 범위 |
| --- | --- |
| Work A | 기존 Java/Vue 통합, 공식 요구사항·아키텍처, 공유 계약, 공통 Drive 갱신, 전체 회귀, SUBIN Push |
| Work B | 별도 작업 폴더의 CONSULT 독립 검증 및 다음 RECOMMEND·COMPARE 준비, 프롬프트/검색/정답 라벨 관리, AI 단위 시험, 전달용 증거 |

1. 작업 전에 `specs/ARCHITECTURE.md`, `architecture-rules.json`, `ssafy-compliance.json`, `harness.ps1 trace --id FR-27` 및 v3 `CURRENT.json`·잠금 해시를 확인한다. AI 독립 작업에서 `project/ai-preview/intake.py`와 승인 합성 평가를 재사용한다. 배포 경계는 `project/ai-service/app`의 HTTP/Pydantic과 `model_gateway.py`를 사용한다. 근거 제한, 제외 조건, 정답/corpus 분리, JSON의 미확정 값을 보호한다.
2. 기존 Java의 동의, 최신 `draftId`와 리비전, 응답 기록 `consultation_turns`와 AI 실행 `ai_runs`, 선택 적용을 유지한다. 상담 출력은 후보와 원문 근거다. 수동 편집과 게시, 계약·검수·지급은 Java 및 사용자 행동으로 처리한다. v3 스키마/오류형식 변경은 Work A와 사전 합의한다.
3. 별도 checkout/브랜치, `.harness` 상태·리포트·로컬 구성, 임시 폴더 및 격리 DB를 사용한다. 서비스 임시 포트는 고유하게 배정한다. 실제 Qwen GPU 시험은 담당 Work가 순차 실행하며 다른 Work의 서버에 연결하거나 종료하지 않는다. 모델 호출 없는 계약·fixture 테스트는 분리 실행할 수 있다.
4. 작업 SHA, 변경 경로, 입력 권리, 사용한 Qwen 여부, 실행 명령과 실제 결과, 실패/Skip, FR/NFR/AC, v3 잠금 유지 여부를 전달한다. 인수받을 변경은 커밋과 diff로 대조하고 Work A가 승인한 범위의 패치만 통합한다. 공통 8개 파일과 원격 SUBIN은 Work A가 `finish-task → safe-push`로 관리한다.
