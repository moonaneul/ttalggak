# Java·Vue·AI 연결 점검

기준은 GitLab Java 브랜치의 `a61712ed`입니다. API 사용처는 같은 저장소의 Java 소스와 `project/contracts/v3/`에 있습니다.

| 흐름 | 팀 Java 구현 또는 규격 | 연결 조건 |
| --- | --- | --- |
| Vue 인증·프로젝트 목록 | `GET /api/v1/csrf`, 인증 API와 `GET /api/v1/members/me/workspaces`, `GET /api/v1/members/me/tasks` | Vue API 클라이언트에서 기존 세션 쿠키·CSRF 헤더 사용. 개발 포트 `5173` 또는 백엔드에 등록한 명시적 출처 사용. |
| 변경 비교 FR-22 | `POST /api/v1/workspaces/{workspaceId}/work-requests`, `POST /api/v1/work-requests/{requestId}/analyses`, `GET /api/v1/ai-runs/{aiRunId}` | 실제 식별자와 `expectedVersion`, `expectedEpoch`, `baseRevisionId`, AI 이용 동의를 요청에 사용. `202 Accepted` 이후 결과 조회. |
| 납품과 검수 | 납품 등록·검수 결과·수정·항목 도움 API 및 `POST /api/v1/inspections/{inspectionId}/guides` | Vue 메모리의 납품/검수 상태를 Java·DB 응답에 매핑. 사용자 실행에 따라 상태가 바뀜. |
| Java → AI | `AiConsultHttpClient`가 `/internal/v3/analyses`를 사용. `X-Internal-Token`, `X-Request-SHA256`, v3 요청·응답 모델과 예제 존재. | 팀 FastAPI 앱은 아직 v2 준비용. v3 핸들러에서 권한이 적용된 `sources`를 AI 작업 입력에 매핑하고 `context_echo`, `used_source_ids`와 허용 enum을 팀 규격으로 반환해야 함. |

첫 연결 대상으로 `CHANGE` 한 건을 권장합니다. v3 어댑터는 인증과 정확한 요청 바이트의 SHA-256을 검증하고, v3의 동의·프로젝트·기준 리비전·근거 ID를 보존합니다. 모델 후보 결과만 반환하며 작업 비용은 Java 흐름에서 양측이 협의합니다. 현재 브랜치의 Java `ChangeHttpIntegrationTest`는 모의 AI를 사용합니다. 실모델을 붙인 뒤 같은 버전의 정상 응답과 요청 지연 중 버전 변경, AI 이용 철회, 타임아웃, 허용되지 않은 근거를 확인해야 합니다.
