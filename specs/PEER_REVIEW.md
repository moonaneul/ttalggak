# 2026-12-10 팀 설계 검토의 연결

- 기본 브랜치 master 22267ba0c59a3f3f8f26c52a117f33b9ebbf05f2의 PROGRESS.md, CHANGELOG.md, REQUIREMENTS.md, DESIGN.md, AI.md, SECURITY.md, PLAN.md, AGENTS.md, README.md를 읽었다.
- 최신 Java 브랜치는 feature/haneul-java 5d71b7cf3129ea0c6fbe8e58ae4c20a4fec47245. a61712ed 이후 project/ 변경은 검증용 scripts/check_ai_contract_v3.py의 정확한 Jackson 바이너리 경로 선택뿐이다. 수빈의 실제 Worker 오류 처리, Vue·FastAPI, DDL/계약 파일을 보존한다.
- integration/review-20261210 39c0c71에는 동일 체크 수정과 문서 안내가 있다. 새로운 업무 코드가 없어 별도 병합하지 않는다. 공유 문서의 이전 루프백 테스트 실패는 페어 환경의 증거이며 우리 환경의 재시험과 구분한다.
- R-01 단일 계정·프로젝트별 역할 → FR-01, FR-08, FR-23, NFR-01. R-02 통합 마이페이지 → FR-08, FR-21. R-03 모집·추천·직접 초대 → FR-04~08, FR-25, FR-28. R-04 질문 선택 반영 → FR-09, FR-24, FR-29. R-05 계약 동의 및 이력 → FR-10, FR-11, FR-13, NFR-02. R-06 납품·검수 → FR-14, FR-16~19, FR-30, FR-34. R-07 지급·완료 → FR-20, FR-35. R-08 거래별 기한 → FR-09, FR-17~20, FR-35, NFR-10(추가 설계). R-09 후기는 미확정 신규 후보.
- v2.4.1 계약 36개/회원 12개 정책 번호별 승인 원문은 팀 기록에서 확보되지 않았다. 승인 대화의 존재와 원문·예외·적용 조건 검증을 구분한다. 새로운 업무 제한, 법 적용 분기, 후기·태그·배지·공개·신고는 팀 확정 후 진행한다.
- CHANGE 및 REVIEW_GUIDE를 발표 필수 실모델 경로로 유지한다. CONSULT는 DraftController·ConsultationController의 현재 초안, 포함/제외, consultation_turns 및 ai_runs, 명시 반영 경로가 있고 독립 AI intake가 있으므로 다음 실제 연결 우선 후보. RECOMMEND는 공개 프로필/경험 및 기준 버전·제외된 후보, COMPARE는 실제 제출 및 타 개발자의 자료 격리와 명시 반영을 먼저 확인한다. EXTRACT는 v3 후속 역할이며 근거 위치와 사람 확인 경로를 확보한다.

## 작업 종료 중 새 master 변경

2026-12-10 16:17:09 KST의 d52a0930c40eebf1ec0df5492c1fa0a46bc6df1d는 DESIGN.md와 REQUIREMENTS.md만 수정했다. R-10 카카오·네이버 첫 가입/재로그인, 제공자 식별자 고유성, 닉네임·필수 동의, 기존 로그인과 프로젝트 권한 유지, 실패·취소는 설계안/구현 검증 대기다. FR-01, FR-23, NFR-01, NFR-02, NFR-03 연관 후보로 두며 기존 52개 승인 추적 ID를 임의 추가하지 않는다. Java 활성 브랜치 SHA 및 프로젝트 코드는 동일하다. 현행 Spring 세션/CSRF와 AI 현재 권한에 영향이 생길 수 있어 미래 구현 시 검토한다. 이번 작업의 Harness·기존 CHANGE/REVIEW_GUIDE와 규격을 수정할 필요는 없으며 새 가입 기능은 구현 승인을 기다린다. finish-task가 원격 변경으로 Push를 차단한 뒤 해당 문서 diff를 확인했다.

## 2026-12-11 아침의 실제 페어 변경

- master 8400a97051c336b5c13be6a7b0f06599890ac244, feature/haneul-java 6ac567e5d1cae76b863afb0f96484d2302e36323. PROGRESS/ DESIGN 변경과 실제 Java·SQL을 대조했다. team integration/review-20261210 96ae77fee703b2350bca29d1a65eb94f58e25a21의 별도 Vue 변경은 이번에 병합하지 않는다.
- R-10 연관 FR-01/23, NFR-01/02/03: OAuth2 Client, SocialSignupController/Service, MemberSession, dev-v2 동의, 기존 비밀번호 로그인, 09 SQL의 member_social_accounts 및 nullable password_hash. 세 신규 runtime route와 64개 실제 DDL 테이블을 추적하되 기존 OpenAPI·v3 lock 및 명세 ID는 변경하지 않는다. 실제 공급자 인증은 미검증이다. 합성 소셜 가입 3/3 PASS.
- 납품 초안(연관 FR-16~19/NFR-01)은 개발자만 읽고 의뢰인은 제출 후 읽는다. 새 권한 테스트를 보존했다. 기존 CSRF/잘못된 revision 보호 시험에서 의뢰인이 DRAFT를 읽을 수 있다고 기대하던 충돌을 확인해 개발자 DRAFT 유지, 의뢰인 404 모두를 검증하도록 정정한다. 업무 코드의 접근 통제는 완화하지 않는다.
- Java·DDL만 검토된 범위에서 58cc74b로 반영했고 기존 Worker 502/504 처리와 Chrome/실모델 시험, FastAPI·Vue·공유 계약은 유지했다. 09 인증 테스트 DB를 전용 이름으로 고정하는 fb75f75로 수정했다. 실제 초기 재검증 결과 및 제한은 specs/verification-20261211.json에 보존하며 최종 결과는 공통 PROGRESS로 갱신한다.
- 독립 CLI는 재시도했으나 Codex 로컬 런타임 provisioning 실패, Claude 잔액 부족이다. 외부 서비스 LLM·OAuth 인증은 실행하지 않았다. CONSULT 실제 연결에 들어가기 전에 팀 통합 UI 브랜치와 수빈 Vue의 공통 API·상태 경계 및 병합 기준을 협의한다.
