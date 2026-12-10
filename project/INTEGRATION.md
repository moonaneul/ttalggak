# Java·Vue·AI 연결 점검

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
