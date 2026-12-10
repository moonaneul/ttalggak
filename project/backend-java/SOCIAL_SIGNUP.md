# 카카오와 네이버 첫 가입

팀 Vue의 `/team/`에서 로그인과 회원가입 방법을 선택한다. 이미 가입한 소셜 계정은 해당 제공자 로그인 버튼으로 마이페이지에 들어간다. 미가입 소셜 계정은 로그인 화면에서 회원가입 안내를 받는다. 소셜 회원가입 버튼으로 시작한 첫 이용자는 인증 후 별도 화면에서 닉네임을 정하고 딸깍 이용약관과 개인정보처리방침에 각각 동의한다. 일반 회원가입은 별도 아이디·비밀번호 가입 화면으로 이동한다.

## 개발 환경

1. 대상이 딸깍 v3 개발 DB인지 확인하고 [09_social_signup_delta.sql](../docs/service-design-v3/DB/09_social_signup_delta.sql)을 적용한다.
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

시크릿은 서버 환경에서 관리한다. 제공자 액세스 토큰은 해당 인증 요청에서 회원 식별자를 조회할 때 사용한다. 가입 API는 세션에 담긴 인증 결과와 현재 약관 버전을 검증한다.

## 인수 확인

- 미가입 계정으로 카카오 또는 네이버 로그인을 누르면 회원가입 안내가 표시되고 닉네임 입력 화면은 열리지 않는다.
- 소셜 회원가입 인증 후 가입 화면에서 동의를 취소하거나 가입을 중단해도 딸깍 회원이 생기지 않는다.
- 가입 후 로그아웃하고 같은 소셜 계정으로 다시 로그인하면 같은 회원 ID가 조회된다.
- 동일 소셜 계정의 중복 가입과 동일 닉네임의 중복 사용이 거절된다.
- 기존 아이디·비밀번호 로그인과 프로젝트별 권한이 계속 작동한다.

기존 딸깍 계정에 소셜 로그인을 추가하는 화면과 실제 제공자 계정을 사용한 인수 결과는 후속 작업으로 관리한다.
