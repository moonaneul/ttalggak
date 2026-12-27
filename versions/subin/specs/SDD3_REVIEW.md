# 딸깍 3차 SDD · 팀 변경과 검증 범위

## 원격 및 통합 기준

| 기준 | 이전 | 이번 조회 |
| --- | --- | --- |
| `master` | `8400a970` | `5484e3218671d8ee5a405a7d575b9dfb9b267ecd` |
| `feature/haneul-java` | `6ac567e5` | `60e7a01d75f849bc53f7f3fe34d41b5ebe77287c` |
| `integration/review-20261210` | `96ae77fe` | `3c292a259a0e80eff3f4dc3e5bfe50537b894e72` |
| `feature/subin-ai-vue` 작업 시작 | `ab4611b8` | `ab4611b8464bbfd97c544c02afa74ed2ec5a0d4a` |

master에 저장된 9개 Markdown의 blob은 `harness/baseline.json`에 있다. `PROGRESS.md`, `DESIGN.md`가 바뀌었으며 `CHANGELOG.md`와 나머지 6개는 이전 blob이다. `PROGRESS.md`에는 팀 개발 MySQL과 브라우저의 직접 초대·프로필·최초 계약·납품과 정산 기록이 있다. 해당 기록은 팀 측 실측으로 인용한다. 3차 Harness는 수빈 검증 대상의 실행을 측정한다.

`60e7a01`의 Java와 서비스 OpenAPI 여섯 파일을 적용했다. 팀 DESIGN의 최초 계약 복원·재제안·같은 해시의 양측 확인·거절과 철회 분리와 일치한다. `latest-initial` 조회는 초안이 없거나 협의가 끝나면 빈 응답을 사용하며 참여 권한을 적용한다. `draftItemId` 응답은 직접 초대 항목 연결용이고 일반 모집 계약에는 null일 수 있다. 기존 제안 거절/철회의 `confirmAgreement=true` 요청은 계속 받는다. 두 결정은 계약 동의가 아니며 요청 지문 계산에서만 기존 저장 형식을 유지해 과거 중복 요청 키와 호환한다. `ACCEPT`의 명시 동의·해시·epoch 및 CSRF 검사와 Java DB의 확정 권한을 보존했다. `project/contracts/v3`의 잠금·DTO·스키마에는 변경이 없다. 서비스 DDL은 기존 64개 테이블이다.

## Vue 통합 판단

팀 ref의 `project/frontend-vue/` 변경 23개를 수빈 기준과 비교했다. 이번 반영은 Java 및 서비스 API에 한정한다.

| 영역 | 팀 `3c292a2` | 수빈 `ab4611b` | 통합 판단 |
| --- | --- | --- | --- |
| `/team/` 셸·라우터 | `TeamShell` + Vue Router hash, `login/signup/mypage/profile/intake/initial-contract/projects`, `currentMember()` guard | `TeamChange` 단일 진입과 프로젝트 상태 | 팀 Router/셸을 후속 Vue 기준 후보로 사용. 팀과 기준 확인 후 수빈 검증 경로 이식 |
| 계정·프로젝트·프로필 | `TeamLogin`, `TeamSignup`, `MyPage`, `TeamProfile`. 세션, 기술 검색, 경험과 공개 설정 | 수빈 `/team/` 변경 시연에서 실제 세션·프로젝트 조회 | 로그인·마이페이지를 새로 만들지 않고 팀 컴포넌트를 재사용 |
| 인증·공용 API | `change-api.ts` 공통 `api/write`, same-origin 쿠키, `/csrf`, idempotency·version. OAuth callback → hash 라우팅 | 같은 Java 경계 및 `change-api.ts`의 CHANGE/guide 실모델 호출 | `change-api.ts`, `TeamChange.vue`, `ReviewPanel.vue`는 직접 덮어쓰면 기능·시험 충돌 가능 |
| 의뢰 초안·직접 초대·최초 계약 | `TeamIntake`·`intake-api.ts`: 초안, 초대·수락, `InitialContract`, `latest-initial`, 제안과 결정 | 수빈 `/team/`에는 전용 의뢰·계약 화면 없음 | CONSULT는 팀 `TeamIntake`에 결합 제안. `/demo/`를 실제 서비스 경로로 전환하지 않음 |
| CHANGE | 요청·분석 및 근거 표시, 완전한 개정 제안/동의 UI는 후속 | 실제 Qwen·Java·DB·Chrome 및 동시성/오류 시험 | 팀에 통합 시 스키마, 권한, 현행 version, 오류·수동 경로 테스트 유지 |
| REVIEW_GUIDE / 납품 | `DeliveryPanel`, `ManualInspection`, `ReviewPanel`: 납품/재납품, 직접 검수, 안내, 이전 납품 표시. 도움 요청 UI 후속 | AI 안내 및 현재 납품 확인, 재납품 안내 회귀 | 팀 수동 검수·정산 화면과 수빈 실제 모델·장애 시험을 기능 단위로 합칠 계획 |
| RECOMMEND/COMPARE | Java 경로는 존재. 공개 모집 대응 UI 및 실모델 미연결 | 추천 독립 검증, COMPARE 규격/목업 | 팀 `/team/` 초안→공고 등록·지원·선정 연결 이후 재사용 |
| 지급·완료 | `SettlementPanel`과 팀 API | 수빈 `/demo/` 시연 | 실제 Java 지급/완료 입력을 팀 Vue 기준으로 검증 |

`/demo/`는 레스토랑 합성 시연, `/review/`는 디자인 검토, `/sample/`은 가상 납품 사이트다. 팀 `tests/team-account.mjs`, `tests/change-live.mjs`의 변경을 수빈 브라우저 회귀와 대조해 다음 이식 범위를 정한다. Vue 일괄 병합과 기존 경로 전환은 팀 협의 전 보류한다.

## 명세, 정책, 소셜 인증

- `sdd3-review-index.json`의 API 28개 중 과거 경로/별도 구현 11개와 현행 Java 엔드포인트 미확인 17개를 확인했다. 후자는 기반 기능의 존재와 구분한다. 원래 경로 예를 유지하고, 런타임 대응 경로가 그 기능 전체를 대신하는지 표시했다. 런타임 소셜 경로 3개는 E로 별도 보관한다. D 검토에서 옛 거절·철회 지문과 신규 정규화 간 차이를 발견해 호환성을 보완했다. 이 D는 기존 28개 경로 후보와 별개다.
- Java↔AI `java-ai-handoff-v3.0.0` 규격·잠금은 존재하고 CHANGE·REVIEW_GUIDE가 구현되어 있다. 저장소와 팀 기록의 `peer_acknowledged=false`를 유지한다. 공식 확인 및 팀 운영 적용 증거가 없다. v3 표식의 과거 `status` 문자열과 현재 실제 모델 시험은 개별 근거로 판단한다.
- R-10은 OAuth2 카카오·네이버 설정, 로그인·가입 세션, DB의 `member_social_accounts`, nullable `password_hash`, `dev-v2` 동의까지 코드가 있다. 소셜 JSON API `/social/status`, `/social/signup`, `/social/cancel`과 Spring OAuth2 route는 런타임에 있다. 팀 Vue에 가입·콜백 연결이 있다. 실제 공급자 OAuth·운영 배포와 OpenAPI 승인 반영은 미검증이다. 내부 회원 ID로 업무 접근권을 결정한다.
- 정책 48개의 번호별 승인 원본은 0/48 확보. GitLab master의 `PROGRESS.md`·`CHANGELOG.md`·`REQUIREMENTS.md`·`PLAN.md`, 팀 ref 파일 목록, Work/지정 저장소 및 로컬 v5/v19/v3 ZIP 엔트리, Drive 이름 검색을 조사했다. 팀 기록에는 `ttalkkak-v2.4.1-main-docs.zip` v1 메타데이터 및 전송 실패만 있다. 패키지 원문 또는 승인 번호와 예외 근거가 필요하다. R-*는 변경 추적이며 정책 번호는 아니다. R-08 거래 기한/중간 점검/연락 두절/중도 종료와 R-09 후기 공개·신고는 미확정이다. R-05 동의, R-06 납품 접근, R-07 외부 지급, R-10 개인정보·소셜은 검토된 범위에서 코드/시험을 연결한다.

## Java와 인수 증거

`run-tests --profile full --browser`는 Surefire의 현재 XML에서 테스트별 실행·건너뜀을 기록한다. 기본의 `RUN_*` 미설정, 별도 격리 실행, 실제 모델 선택을 증거별로 대조한다. `MySqlFixtureIntegrationTest`는 22명·10공간·12확정본으로 고정된 원본 seed 및 `8.4.13.1` 환경을 요구한다. 새 Windows 격리 회귀는 01+03~09와 `fixture_synthetic.sql`을 사용하며 별도 고정 시드 시험을 혼합하지 않는다. 테스트 경로는 `acceptance-evidence.json`과 프로필별 `java-*-cases.json`을 확인한다. 테스트 이름만 비슷한 후보는 AC 실행 근거에서 제외했다. Windows 합성, Chrome, 독립 모듈, 실제 Qwen 범위를 구분한다.

## CONSULT 준비

1. 팀 Vue `TeamIntake`에서 기존 `draftId`/`rowVersion`을 사용한다. 별도의 공개 모집 화면 통합은 팀 결정으로 남겨 둔다.
2. `ConsultationController`의 정책 조회, `POST/GET /drafts/{draftId}/consultations`, `GET /ai-runs/{id}`, `DELETE /ai-runs/{id}/consent`, `POST /drafts/{id}/consultation-answers`, `POST /drafts/{id}/consultation-results/apply`를 사용한다. Java가 현재 초안·과거 답변·자료 범위·동의의 근거를 선택하고 `consultation_turns`와 `ai_runs`를 저장한다.
3. 요청·응답 v3 DTO와 `app/change_v3.py`의 수신 분기를 대조한다. 현재 CONSULT 실모델 라우팅은 미구성이다. 기존 독립 `ai-preview/intake.py`를 참고하되 동의 취소·편집 중 응답·잘못된 근거·제외 조건·기존 답변 재등장·사용자 선택 반영을 Java/Qwen/Chrome으로 실행한다. 실제 게시 명령은 사용자 행위로 유지한다.
4. 동일 기준에서 `RECOMMEND`의 공개/허용 후보·시점과 `COMPARE`의 실제 제출 제안·타 지원자 정보 격리를 다음 순서로 검증한다.
