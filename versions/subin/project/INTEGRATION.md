# Java·Vue·AI 연결 점검

공고를 삭제하거나 취소할 때 팀 통합 브랜치의 이력 보존 정책을 적용합니다. 연동 DB에는
`docs/service-design-v3/DB/10_policy_lifecycle_delta.sql`이 필요합니다. 기존 DB에는 관리자가
현재 스키마를 확인하고 적용하며, 검증 러너는 새 격리 DB에 적용합니다.

기준은 GitLab Java 브랜치의 `a61712ed`입니다. API 사용처는 같은 저장소의 Java 소스와 `project/contracts/v3/`에 있습니다.

| 흐름 | 팀 Java 구현 또는 규격 | 연결 조건 |
| --- | --- | --- |
| Vue 인증·프로젝트 목록 | `GET /api/v1/csrf`, 인증 API와 `GET /api/v1/members/me/workspaces`, `GET /api/v1/members/me/tasks` | Vue API 클라이언트에서 기존 세션 쿠키·CSRF 헤더 사용. 개발 포트 `5173` 또는 백엔드에 등록한 명시적 출처 사용. |
| 변경 비교 FR-22 | `POST /api/v1/workspaces/{workspaceId}/work-requests`, `POST /api/v1/work-requests/{requestId}/analyses`, `GET /api/v1/ai-runs/{aiRunId}` | 실제 식별자와 `expectedVersion`, `expectedEpoch`, `baseRevisionId`, AI 이용 동의를 요청에 사용. `202 Accepted` 이후 결과 조회. |
| 납품과 검수 | 납품 등록·검수 결과·수정·항목 도움 API 및 `POST /api/v1/inspections/{inspectionId}/guides` | Vue 메모리의 납품/검수 상태를 Java·DB 응답에 매핑. 사용자 실행에 따라 상태가 바뀜. |
| Java → AI | `AiConsultHttpClient`가 `/internal/v3/analyses`를 사용. `X-Internal-Token`, `X-Request-SHA256`, v3 요청·응답 모델과 예제 존재. | 이 로컬 브랜치의 FastAPI에서 `CHANGE`를 실행한다. 나머지 작업은 v3 규격의 모델 미설정 응답을 반환한다. |

v3 어댑터는 인증과 요청 바이트의 SHA-256을 검사하고 기준 계약과 근거 ID를 보존합니다. 비용은 Java 흐름에서 양측이 협의합니다. Java `ChangeHttpIntegrationTest`의 기존 케이스는 모의 AI를 사용합니다. 실제 모델을 검증하는 별도 테스트는 `RUN_CHANGE_REAL_MODEL`과 `CHANGE_TEST_AI_URL`이 설정된 경우 실행합니다.

## 로컬 팀 통합

`ai-service/app/change_v3.py`는 팀이 정의한 `POST /internal/v3/analyses`의 `CHANGE`를 구현합니다. `contracts/v3`의 요청·응답과 자료 범위를 검증하고 `ai-preview`의 기존 검색, 조건 판별, 구조화 응답을 재사용합니다. 같은 현행 계약의 확정 항목과 해당 검수 기준을 비교합니다. 계약 미확정·과거·참고 자료와 추론에 필요하지 않은 금액을 모델 입력에서 제외합니다. 복합 요청은 v3 기존 세 분류 안에서 추가 확인과 질문으로 표시합니다.

`frontend-vue/team/`의 로그인, 프로젝트 목록, 계약 열기, 동의, 분석 등록과 결과는 Spring API를 호출합니다. 개발 Vite는 같은 출처의 `/api`를 로컬 Spring으로 전달합니다. `/demo/`는 레스토랑 독립 시연 경로입니다. 팀 분석의 정상 경로는 Java와 격리 MySQL, 로컬 Qwen을 실행하여 실제 브라우저에서 시험합니다.

Windows에서 `project/scripts/start_local_ai.py`와 `verify_java_change.py`의 `--help`로 실행 옵션을 확인할 수 있습니다. 모델 런타임은 기존 파일을 지정합니다. `AI_SERVICE_TOKEN`은 Java와 FastAPI 환경에서만 관리합니다. 모델 주소는 루프백에서 고정되며 외부 제공자로 넘어가지 않습니다.

## 2차 실제 연동

- `/team/`의 계약 기준 검수에서 프로젝트·납품본·검수 차수를 선택합니다. AI 이용 안내에 동의하면 Java의 `POST /api/v1/inspections/{id}/guides`에 접수되고 같은 Spring 세션으로 초안과 근거를 조회합니다.
- FastAPI는 기존 v3의 `REVIEW_GUIDE`를 처리합니다. 확정 검수 기준의 원문과 ID를 유지하고, 모델은 확정 기준 또는 현재 납품본이 가리키는 절차만 고릅니다. 시간·대상·중복·수신 증빙 지시를 각각 제시합니다. Java의 관찰과 합격 확정은 기존 업무 API를 사용합니다.
- `verify_java_change.py --suite races`는 별도 MySQL을 만든 뒤 실제 모델의 첫 토큰, Java 상태 변경, 모델 응답 종료를 비교합니다. 같은 스크립트에서 `--suite review`는 최초 납품본과 수정 납품본을 각각 연결합니다. `RUN_REVIEW_CHROME` 또는 `RUN_CHANGE_FAILURE_CHROME`를 켜면 브라우저 결과 화면을 확인합니다.
- `evaluate_phase2.py`는 동일 근거 입력과 검색 포함 입력을 각각 평가합니다. `--candidate <이름> <GGUF>`를 반복해 모델을 추가할 수 있습니다. `audit_delivery_stack.py <저장소> --revision <SHA>`는 Git 트리에서 의존성·코드·설정·테스트 위치를 찾습니다.
- 팀 v3 데이터는 로컬 경로로만 전달합니다. 외부 제공자 어댑터는 서버가 사전에 승인한 합성 데이터의 필드와 해시를 검증한 뒤 동작합니다. 현행 v3 요청에 외부 전송 권한을 추가해 해석하지 않습니다.

## 제출 제안 비교와 핵심 AI 연결

의뢰인은 받은 지원서에서 실제 제출된 제안을 선택한다. `GET` 및 `POST /api/v1/applications/{applicationId}/analyses`는 요청당 하나의 현재 제안을 처리하고, Vue가 같은 공고 항목 ID에 맞춰 결과를 나란히 표시한다. Java는 공고와 지원서 리비전, 허용 원문, 동의와 의뢰인 권한을 확인한다. 사용자가 별도 선정 요청을 보내고 상대가 수락한 뒤 기존 최초 계약안을 작성한다.

`run-tests --profile full --browser`의 `runner-java-compare-real`은 두 실제 지원서의 제출 응답과 근거 분리, 장애 후 수동 선정, 계약, 검수 및 지급 기록을 격리 MySQL과 로컬 Qwen으로 검증한다. 공식 제출 판정은 별도 실행한다.

## 팀 최신 Vue와 진행 이력·첨부·AI 통합

공개 공고의 **지원자 확인**에서 제출 제안 비교를 열 수 있다. 지원서 스냅샷·공고 리비전을 Java가 검증하고, Vue는 동일한 공고 항목 ID로 결과를 비교한다. 새 추천 갤러리와 공개 포트폴리오는 같은 공고 경로를 이용한다. 모델 장애 시 기존 지원자 목록과 공개 프로필 검색, 수동 선정 경로를 제공한다.

계약·검수에서 참여자 진행 이력과 확정 계약 버전은 서로 다른 기능이다. 첨부파일 공유와 AI 처리 허용은 각각 설정하며, 다운로드는 현재 소유자·참여 권한과 저장한 SHA-256을 확인한다. 직접 초대의 요구사항은 최초 계약 화면까지 이어진다. 문서 OCR 및 근거 추출은 이 범위 밖이다.

격리 MySQL의 Java core에는 문서·후기 HTTP 시험을 포함한다. 후기 테이블은 이 격리 시험 및 시연 DB에서만 별도 SQL로 적용한다. 실제 Chrome 비교 시나리오에서 공개 공고와 직접 초대의 업로드, 공유, 원본 바이트, 공유 해제를 확인한다.

전체 재현은 저장소 루트에서 `./harness.ps1 run-tests --profile full --browser`를 사용한다. 학교 제출 판정과 산출물 14종은 `specs/submission-readiness.md`를 참조한다.
