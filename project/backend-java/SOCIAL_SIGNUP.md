# 한 계정에서 일반 로그인과 카카오, 네이버 사용하기

신규 회원은 일반 회원가입으로 딸깍 아이디를 만든다. 로그인 후 **회원정보 → 로그인 수단**에서 카카오와 네이버를 하나씩 연결한다. 기존 소셜 전용 회원은 처음 가입한 제공자로 로그인한다. 의뢰와 개발 및 거래 내역은 기존 회원 ID로 유지한다.

1. 일반 회원은 현재 비밀번호를 입력한다. 비밀번호가 없는 기존 회원은 소셜 로그인 후 5분 이내에 시작한다.
2. 제공자 인증을 마치면 회원정보에서 최종 연결 여부를 확인한다. 연결을 시작한 뒤 5분 이내에 같은 세션에서 동의해야 한다. 취소하거나 시간이 지나면 새 연결은 만들어지지 않는다.
3. 로그아웃 후 각각의 제공자로 다시 로그인하고, 동일한 회원 ID와 기존 프로젝트가 조회되는지 확인한다.

이미 다른 회원에게 묶인 계정은 연결을 거부한다. 자동 병합이나 기존 연결 해제는 제공하지 않는다. 별개로 일반 아이디를 여러 개 만드는 동일인의 판별은 현재 수집하는 정보로 지원하지 않는다.

## 개발 환경

1. 대상이 딸깍 v3 개발 DB인지 확인하고 [09_social_signup_delta.sql](../docs/service-design-v3/DB/09_social_signup_delta.sql)과 [10_policy_lifecycle_delta.sql](../docs/service-design-v3/DB/10_policy_lifecycle_delta.sql)의 적용 여부를 확인하고 미적용분만 순서대로 적용한다. 10번 SQL은 반복 실행할 수 없다.
2. 개발자 콘솔에서 실제 브라우저가 접속하는 팀 Vue 출처에 맞춰 아래 콜백을 등록한다. Vite는 `/api`를 로컬 Java로 프록시한다. 운영 환경에서는 같은 출처에 Vue와 API 프록시를 구성하고 HTTPS 콜백을 사용한다.
3. Java 시작 프로세스에 아래 환경 변수를 전달한다. 사용할 제공자만 설정한다.

| 환경 변수 | 값 |
| --- | --- |
| `APP_SOCIAL_ENABLED` | `true` |
| `APP_SOCIAL_KAKAO_CLIENT_ID` | 카카오 앱 REST API 키 |
| `APP_SOCIAL_KAKAO_CLIENT_SECRET` | 카카오 앱에서 활성화한 클라이언트 시크릿 |
| `APP_SOCIAL_KAKAO_REDIRECT_URI` | 예시 `http://localhost:5173/api/v1/social/callback/kakao` |
| `APP_SOCIAL_NAVER_CLIENT_ID` | 네이버 앱 클라이언트 ID |
| `APP_SOCIAL_NAVER_CLIENT_SECRET` | 네이버 앱 클라이언트 시크릿 |
| `APP_SOCIAL_NAVER_REDIRECT_URI` | 예시 `http://localhost:5173/api/v1/social/callback/naver` |


### 팀 화면과 소셜 로그인 실행

저장소 루트에서 로컬 개발 DB 설정 파일을 지정해 실행한다. 앱의 콜백에 기본 포트 `5173`을 등록해 둔다. 다른 포트를 등록했다면 `--port`로 지정한다.

```bash
python3 -B project/scripts/start_team.py --env-file "/path/to/local/project/.env"
```

현재 환경에 없는 앱 ID와 시크릿은 터미널 입력으로 받는다. 입력값은 표시하거나 저장하지 않는다. 준비되면 스크립트가 로그인 주소를 출력한다. 같은 터미널에서 Ctrl+C로 종료할 수 있다.

기존 서버가 같은 포트를 사용 중이면 `--wait-for-current`를 추가한다. 새 Java가 준비되면 기존 서버를 종료해 포트를 넘긴다. DRAFT 가입 안내가 적용된 개발 DB에서 소셜 첫 가입을 검증할 때는 `--social-signup-test`를 추가한다.

## 서버 처리

- 소셜 제공자 인증은 회원 로그인과 분리한다. 회원정보에서 POST `/api/v1/social/links/start` 후 같은 브라우저로 `/api/v1/social/authorization/{provider}?intent=link`에 진입한다. OAuth state와 서버 측 요청에 회원, 인증 버전, 제공자, 만료 시각 및 JWT 세션 ID를 묶는다.
- 콜백은 연결 대기 상태만 만든다. GET `/api/v1/social/links`로 조회한 confirmationId와 명시적 동의를 POST `/api/v1/social/links`에 보내거나 DELETE `/api/v1/social/links/pending`으로 취소한다. 제공자 회원 식별자는 클라이언트 입력을 받지 않는다.
- 09번 SQL의 기본 키와 유일 키가 다른 회원의 연결 재사용과 회원별 동일 제공자 중복 연결을 막는다. 연결 시 기존 회원을 잠그고 계정 상태와 인증 버전을 재확인한다. 회원 생성과 이력 이관은 하지 않는다.
- 기존 세션과 JWT 인증을 지원한다. 소셜 로그인은 회원 세션을 사용하고 일반 로그인은 JWT 지원 여부에 따른다. 비밀값과 실제 계정 정보는 저장소에 넣지 않는다.
- 개발용 개인정보 안내는 `dev-v3`이다. 가입 시 서버에서 최신 버전과 내용을 조회한다.

## 테스트와 검증 범위

기본 설정에서는 미연결 소셜 인증 후에도 회원을 만들 수 없다. POST `/api/v1/social/signup`은 409 SOCIAL_LINK_REQUIRED로 거절한다. 합성 계정 테스트에는 기존의 격리 DB 실행기 `project/scripts/policy_test_stack.py`를 사용한다. 별도 가입 경로의 회귀 검증은 격리 테스트의 `social-signup-test` 프로필과 DRAFT 정책이 모두 있어야 한다. APPROVED에서는 해당 프로필을 켜도 거절한다.

서버 없는 회귀 검증은 Java의 SocialLinkTest, SocialSessionBoundaryTest, SocialOAuthEntryTest 및 frontend-vue에서 `node tests/unified-session.mjs`로 수행한다. 실계정 검증과 운영 DB 변경은 별도다.
