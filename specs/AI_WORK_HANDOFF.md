# 딸깍 Work A와 Work B 인수인계

Work A는 `C:/ssafy_workspace/ttalggak/repository`에서 팀 Java와 Vue를 인수한다. 문하늘은 신수빈이 제작한 발표용 Vue와 시나리오를 기반으로 서버·DB 연결과 신규 화면을 개발한다. 신수빈은 최신 팀 통합 Vue의 업무 흐름을 받아 최종 UI, 접근성, AI 사용 경험과 실제 통합을 개발한다. 팀 기준 `integration/review-20261210`의 Vue 경로만 비교·반영했으며 Java는 이미 인수한 페어 SHA의 검증 경계를 사용한다.

Work B는 별도 Chat에서 독립 checkout을 운영한다. 현재 RECOMMEND 평가는 `ttalggak-work-b-consult`, CONSULT 보완 평가는 `ttalggak-work-b-consult-quality`가 기준이다. 최초 동작은 새 세션에서 Git 경로·HEAD·캐시 표식·공유 handoff 열람·원격 차단을 다시 대조한다. 두 세션이 대화 내용을 서로 열람한다고 가정하지 않는다. Work A만 GitLab의 `feature/subin-ai-vue`와 기존 Drive Markdown을 갱신한다. Work B의 로컬 clone에는 Push URL 및 훅 차단을 둔다.

| 상태 파일 | 작성자 | 목적 |
| --- | --- | --- |
| `handoff/BASELINE.json`, `WORK_A_REPORT.md`, `INTEGRATION_STATUS.md` | Work A | 기준 SHA, 팀 Vue·Java, 기술 계약/구조 규칙 해시, 검증, 최종 적용 |
| `handoff/WORK_B_REPORT.md`, `AI_HANDOFF.md` | Work B | 독립 AI 준비, 결과와 남은 시험 |
| `handoff/bundles/` | Work B 전달, Work A 검증 | 승인된 로컬 커밋과 필수 기준 SHA. 공유 경로 접근이 막히면 검토된 패치나 bundle을 사용자에게 전달 |

## 개발 권한과 공유 상태

Work A와 Work B는 독립된 담당자다. Work B는 FastAPI AI 서비스, AI Preview, 승인 업무 CONSULT·RECOMMEND·COMPARE, LLM·프롬프트, 검색·근거검증, 내부 모듈 구조, 합성 평가 데이터, AI 시험과 자기 복제본의 로컬 커밋을 독립적으로 진행한다. Work A는 자신의 통합 업무를 진행하며 공유 기술 계약 변경 또는 실제 서비스 인수 시점에만 함께 조율한다. 인수할 AI 커밋의 이후 수정 책임을 명시하면 같은 파일의 동시 수정도 피할 수 있다.

`WORK_OWNERSHIP.json`과 `BASELINE.json`은 Work A가 기준을 관리한다. `WORK_A_STATE.json`과 `WORK_B_STATE.json`은 각각 자신의 checkout에서 `python -B harness/work_state.py record --task-id <작업> --feature <FR> --status ACTIVE`로 작성한다. `--base-sha`에 자신의 작업 기준을 고정하고 실행 증거는 `--test`를 반복해 기록한다. 공유 기준의 조회 실패, 상대 상태 파일의 부재·지연 때문에 독립 작업을 멈추지 않는다. 새 Work B 세션이 같은 경로를 읽을 수 있는지는 그 세션에서 확인한다.

`RESOURCE_STATUS.json`은 `python -B harness/work_state.py resources`가 실제 Windows 커널 잠금을 조회한 시점의 상태다. Work A는 스냅샷을 저장하고 Work B는 조회만 한다. GPU가 사용 중이면 실제 모델 시험을 순차 실행하고 AI 코드·모의 시험·Vue·Java·문서는 병렬로 진행한다.

## CONSULT 인수 기준

- Work B 원본은 독립 복제본의 `e988c2af12359c91c2d30bec91958a1f9ff009bd`다. Work A 로컬에는 `f6b7ad751a386ce1ffeb42bfd28b7fc79db81aaa`로 인수했다. Work B의 작업 복제본은 독립적으로 운영한다.
- 팀 Vue `939b2641f2e94b0274b40b525e6883cee8f8e4d5`의 상담·개정 UI와 페어 Java `a58aea601d94df533be1c4a0179cbcb80613d018`를 인수했다. 온보딩 충돌은 팀의 소셜 인증 유지와 Work A의 Pinia 세션을 함께 보존했다.
- 같은 합성 검증 8건에서 Work B는 정상 응답 8/8, 제외 조건 3/3, 제안 출처 15/15였다. 팀 엔진은 정상 응답 7/8, 제외 조건 0/3, 제안 출처 0/7이었다. 운영 엔진으로 Work B 구현을 쓰고 Java 및 Vue의 팀 연결을 사용한다.
- `run-tests --profile real --browser`와 `full --browser`의 `runner-java-consult-real`은 격리 MySQL, Java, FastAPI, 로컬 모델 및 실제 Chrome을 연결한다. 두 상담의 모델 기록과 DB 기록을 묶고 선택 반영·수동 게시·실모델 실패를 확인한다. 구체적 결과는 해당 SHA의 실행 보고서에서 확인한다.
- WORK_HANDOFF Drive에는 Work A의 상태·기준·통합 Markdown 3개만 갱신한다. B의 원본 상태 및 인수인계 문서 수정은 Work B가 담당한다.

## RECOMMEND 실제 서비스 인수

- Work B 엔진 원본은 `ea80b46e0f987e029e5ad55a2bcb3bdc3b06d12d`, Work A 인수 커밋은 `9cb7999`다. 번들 및 단일 패치 ID를 확인했다. Java가 공고 소유자·동의·리비전 및 후보 공개·추천 참여를 확인하고, FastAPI는 전달받은 후보의 경험에 한해 순위와 이유를 검토한다.
- 의뢰인은 추천 결과에서 공개 프로필을 읽고 지원 요청을 보낼 수 있다. 지원 요청 상태와 제출된 지원서는 별도 데이터다. 개발자가 기한 안에 실제 지원서를 제출하면 Java가 기존 지원 요청 ID와 출처를 기록한다. 직접 개발자 조회와 일반 지원도 기존 API를 사용한다.
- Work B 독립셋의 BM25/Qwen 혼합 Recall@3은 86.36%/63.64%였다. nDCG@3은 0.7753/0.8236, 상위 무관 후보는 4/0이었다. 동일 SHA의 실제 브라우저·Java·MySQL·Qwen 증거는 `runner-java-recommend-real`을 확인한다.
- 팀 `4d3807b`에서 공고 삭제 및 취소·지원 이력 보존 경계를 이관했다. 기존 Pinia와 쿠키 세션은 유지한다. 같은 팀 후보의 JWT·소셜 연결·회원 탈퇴는 별도 인증/DB 변화로 추적한다.

## COMPARE 서비스 경계

- 기존 Java 비교 요청과 검증기는 실제로 제출된 지원서의 공고 리비전·지원서 리비전·항목별 답변을 사용한다. 의뢰인 권한을 확인하며 추천 대기 또는 지원 요청만 있는 사람은 입력에 포함하지 않는다.
- Work B에서 COMPARE 엔진을 인계하면 Java 요청·응답, 현재 버전 대조, 다른 후보 근거 배제 및 의뢰인의 수동 선정 시험을 대조한다. 기존 제안·명확화·최초 계약 경로를 사용한다.

## FR-27 CONSULT 연결 조건

1. TeamIntake의 수동 초안과 게시, `intake-api.ts`의 동일 출처·CSRF·Idempotency-Key를 재사용한다. 초안과 현재 `rowVersion`을 저장한 뒤 최신 정책을 조회해 사용자가 동의했을 때만 요청한다. 현재 TeamIntake는 수동 의뢰·공개 모집·초대까지 연결돼 있다.
2. Java의 `GET /api/v1/ai-consultation-policy`, `POST /api/v1/drafts/{draftId}/consultations`의 `expectedVersion`, `allowAiUse`, `consentVersion`과 202 응답의 `aiRunId`를 보존한다. `GET /api/v1/ai-runs/{aiRunId}`와 별도 상담 이력 조회는 실행 상태와 결과를 표시한다. Java가 초안 소유권·동의·현재 리비전을 확인하고 `consultation_turns`, `ai_runs`를 관리한다.
3. 내부 `POST /internal/v3/analyses`의 `CONSULT`는 `context.draft_id`, `draft_version`, `scope_hash`, `payload.brief`, `known_items`, `answers`, 허용 `sources`를 사용한다. 인증 토큰과 원문 해시를 포함한 봉투는 v3 `examples/CONSULT_wire.json` 및 계약을 따르며 예제 자체는 합성이다.
4. 응답은 `context_echo`, `suggested_items`, `excluded_item_keys`, `questions`, `unresolved_topics`와 검증 가능한 근거 ID를 제공한다. 비밀·외부 조회·업무 확정 지시를 받아들이지 않는다. `app/model_gateway.py`를 공용 모델 경계로 사용한다. `ConsultResponseValidator` 및 v3 잠금과 `peer_acknowledged=false`를 유지한다.
5. 답변 등록과 결과 적용은 별도 `consultation-answers` 및 `consultation-results/apply` 사용자 동작이다. 적용할 선택과 새 리비전을 확인한다. 실패, 타임아웃, 동의 취소, 최신 버전 변화 또는 타인 요청에서 기존 수동 초안·게시를 유지한다. UI는 대기·성공·실패와 근거를 구분하고 사용자 선택 없이 게시하지 않는다.
6. 독립 시험은 계약과 정상·실패·제외 조건, 허용 근거, 다중 턴, 입력/정답 provenance를 남긴다. 합성 평가와 운영 정확도를 구분한다. Work A가 동일 기준에서 실제 Vue → Java → FastAPI → Qwen → Vue, 선택 적용과 수동 게시까지 검증한 뒤에만 통합 상태를 올린다.

## 자원 소유와 전달

- checkout과 `.git`, `.harness` 보고서·캐시·임시 파일은 각 Work가 소유한다. 같은 머신에서는 Java·DB·FastAPI·Vite 테스트가 loopback의 각 임시 포트를 사용한다. 실자료와 외부 제공자 키는 사용하지 않는다.
- 새 공유 경로는 프로젝트 작업공간의 `work-ab-shared/handoff`다. 로컬 `.harness/local.json`의 `handoff_dir` 또는 `DDALKKAK_HANDOFF_DIR`로 해석하며, 두 값이 다르면 실행을 중지한다. 코드·모의 시험은 계속 진행할 수 있다.
- 모든 로컬 모델 런처는 같은 `model.lease`의 Windows 커널 바이트 잠금을 사용한다. Java 실모델 러너와 Work B 평가기가 이미 같은 잠금을 잡은 경우 모델 서버는 그 임대를 재사용한다. 이전 경로는 읽기 전용 핸들로 확인하고, 새 임대가 유지되는 동안 이전 러너의 쓰기 핸들을 차단한다. 이전 파일 내용과 권한은 보존한다.
- 새 공유 폴더의 `transfer/WORK_B_SETUP.md`에 최소 패치와 독립 검증 명령을 둔다. Work B는 각 평가 checkout에서 설정 및 검증을 실행해 자신의 확인 파일을 작성한다. Work A는 세 checkout의 설정·잠금 검증과 기존 모델 종료를 확인한 뒤 전환을 활성화한다. 전환 중에는 `MODEL_LEASE.json`이 실제 모델 시작을 차단한다.
- 기본 기준, 최종 Work B SHA, 변경 목록, 외부 전송/재배포 권리, 스키마 해시, 실제·모의 시험, 코드/데이터 경로, 실패·미검증 항목을 넘긴다. Work A는 bundle의 기준 SHA·diff·비밀정보를 검사하고 승인 범위의 커밋을 가져온 뒤 CHANGE·REVIEW_GUIDE 및 신규 CONSULT의 전체 회귀를 실행한다.
