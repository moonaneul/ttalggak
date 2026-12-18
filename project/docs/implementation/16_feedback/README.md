# 완료 거래 후기 시연

2026-12-11 하늘이 선택한 R-09 시연 범위다. 의뢰인과 개발자가 모두 제출하면 각자 받은 후기를 본인 공개 프로필에 표시하고 신고 시 숨긴다. 정식 운영 정책과 제출 명세는 아직 확정되지 않았다.

## 실행

기존 합성 MySQL 8.4 DB에 10번 변경까지 적용한 뒤 이 폴더의 [demo.sql](demo.sql)을 한 번 실행한다. 기본 스키마에는 자동 적용하지 않는다. 새로 실행한 `project/scripts/policy_test_stack.py`의 일회용 DB에는 자동 적용된다. Spring은 `db` 프로필을 사용한다. `prod`에서는 후기 API를 등록하지 않는다. Vue에서는 가입 안내 상태가 `DRAFT`인 테스트 환경에만 화면을 표시한다.

1. 합성 계정 두 개로 납품 검수, 외부 지급과 수령 확인, 정산 완료, 프로젝트 완료까지 진행한다. 정산 완료만으로는 작성할 수 없다.
2. 내 작업에서 완료 카드를 열거나 계약 및 검수의 프로젝트 완료 이력으로 이동한다. 보관 중이면 먼저 복구한다.
3. **거래 후기 작성 및 확인**에서 첫 번째 참여자가 작성한 뒤 다른 참여자로 접속한다. 다른 참여자가 작성하기 전에는 상대방의 제출 여부와 후기가 보이지 않는다.
4. 두 번째 참여자도 공개 범위를 확인하고 제출한다. 두 사람은 서로의 후기를 확인할 수 있다. 첫 번째 참여자는 받은 알림의 **거래 후기 확인**으로 이동한다. 보관된 프로젝트는 알림에서 후기를 열람할 수 있다.
5. 공개 프로필이 있는 경우 프로젝트 카드의 **상대방 프로필과 후기**, 공개 모집 지원 상세의 **지원자 프로필과 후기**, 개발자 프로필의 **내 공개 프로필과 후기**에서 확인한다. 프로필 공개, 추천 참여, 계정 활성, 프로필 제한 없음 조건을 적용한다. 프로필을 비공개로 전환하면 다른 회원이 볼 수 없다.
6. **후기 신고**에서 사유와 선택 증빙 링크를 입력하고 **신고하고 숨기기**를 누른다. 이후 조회부터 해당 본문과 태그가 공개 프로필과 받은 후기에서 제외된다. 작성자는 자신이 작성한 원문을 확인할 수 있다. 반대쪽 후기는 그대로 유지된다. 관리자는 신고 목록에서 해당 후기의 내용과 증빙, 안내 및 제한 조치 기록을 확인한다.

## 시연 API

모든 경로는 `/api/v1` 아래에 있다. 로그인 세션 또는 JWT를 사용한다. 모든 POST에 `Idempotency-Key`를 보내고 쿠키 인증이면 CSRF 헤더도 보낸다. 같은 키로 같은 요청을 재전송해도 한 건만 처리한다.

| 요청 | 동작 |
| --- | --- |
| GET /workspaces/{workspaceId}/feedback | 참여자 본인의 mine, 양측 작성 후 received, 받은 후기 숨김 여부 reported |
| POST /workspaces/{workspaceId}/feedback | body, tags, confirmProfileSharing을 검증하고 현재 상태를 반환 |
| POST /workspaces/{workspaceId}/feedback/report | 받은 후기의 신고 사유 reason과 선택 evidenceUrl을 접수하고 현재 상태를 반환 |
| GET /developer-profiles/{memberId}/feedback | 공개 소개 headline, bio와 받은 후기 items, nextCursor 반환. limit 기본 10, 최대 50. cursor는 이전 응답의 nextCursor |
| POST /developer-profiles/{memberId}/feedback/{feedbackId}/report | 해당 공개 후기의 신고 사유 reason과 선택 evidenceUrl을 접수하고 true 반환 |

작성 예시는 다음과 같다.

```json
{"body":"수정한 내용을 알기 쉽게 설명해 주셨어요.","tags":["CLEAR","THOROUGH"],"confirmProfileSharing":true}
```

- 본문은 공백만 입력할 수 없으며 최대 300자다. 대표적인 전화번호, 이메일, URL 형식을 거른다. 모든 개인정보를 자동 식별할 수 없으므로 합성 데이터만 사용한다.
- 태그는 CLEAR, RESPONSIVE, PUNCTUAL, THOROUGH, RESPECTFUL 중 0~3개를 중복 없이 선택한다. 별점은 사용하지 않는다.
- 신고 사유는 PRIVACY, ABUSE, SPAM, OTHER 중 하나다. 신고 즉시 숨김 처리와 관리자 신고 접수가 한 트랜잭션에서 처리된다. 관리자에게는 신고 대상 후기 내용, 작성 회원 번호와 필요한 증빙만 제공한다. 복구와 이의 제기 정책은 별도 확정 범위다.
- 공개 후기 항목은 feedbackId, body, tags만 반환한다. 작성자와 프로젝트 식별자, 계약 금액, 거래 시각은 제외한다. 작성자가 탈퇴하거나 계정이 제한되면 공개 목록에서 제외한다.
- 첫 번째 작성자의 알림은 두 번째 후기 제출과 함께 한 건 저장된다. 알림에는 프로젝트 번호만 담는다.
- 400은 입력 오류, 404는 미완료, 접근 불가 또는 시연 테이블 미설치, 409는 중복 제출 또는 요청 키 충돌 등을 의미한다.

이 기능 도입 전에 이미 숨겨진 후기가 있는 시연 DB는 서버 쓰기 작업을 중지한 상태에서 [backfill_reports.sql](backfill_reports.sql)을 적용한다. 기존 신고와 후기 내용은 유지되며 이미 연결된 신고는 다시 생성하지 않는다.

## 검증

격리된 합성 DB에서 `RUN_FEEDBACK_INTEGRATION=true`로 FeedbackHttpIntegrationTest를 실행한다. 직접 초대 검증은 `RUN_DASHBOARD_INTEGRATION=true`도 설정하고 DashboardHttpIntegrationTest의 directInvitationFeedbackRequiresProjectCompletion을 실행한다. Vue의 `node tests/unified-session.mjs`는 쿠키와 JWT 요청을 확인한다.

운영 전에는 프로필 동의 문구와 버전, 신고 검토 권한 및 악용 방지, 보관과 파기, 정정 기준을 별도로 결정한다.
