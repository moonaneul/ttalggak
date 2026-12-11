# 딸깍 Vue 3 시연

Node와 pnpm이 설치된 환경에서 이 폴더 기준으로 실행합니다.

```text
pnpm install --frozen-lockfile
pnpm dev
```

서버가 안내하는 주소의 `/demo/`에서 가상 데이터로 의뢰인과 개발자의 전체 업무 흐름을 확인할 수 있습니다. `/sample/`은 가상 납품 화면입니다. 확정 계약과 납품 버전, 검수 근거, 도움 요청, 수정 및 재검수 기록은 브라우저 탭에서 재현합니다.

`/team/`은 실제 Spring API를 사용합니다. 로그인, 프로젝트 목록, 계약 변경 비교, 납품본의 검수 가이드를 확인할 수 있습니다. Vite는 `/api` 요청을 `http://127.0.0.1:8080`으로 전달합니다. Spring 포트가 다르면 `DL_JAVA_ORIGIN`을 해당 루프백 주소로 지정합니다. Spring, MySQL, FastAPI 및 모델의 연동 절차는 [Java·Vue·AI 연결 점검](../INTEGRATION.md)을 참고합니다.

`pnpm build`와 `pnpm exec vue-tsc --noEmit`으로 빌드와 타입을 검사합니다. 브라우저 회귀는 `node tests/restaurant-demo.mjs`를 실행합니다. 테스트 환경에서는 Playwright 모듈을 설치하거나 `DL_PLAYWRIGHT`에 기존 설치 경로를 지정합니다. Playwright 기본 Chromium 대신 Chrome을 사용할 경우 `DL_CHROME`에 실행 파일 경로를 지정합니다.

시연 화면은 프로젝트의 가상 이미지와 데이터를 사용합니다. 서드파티 라이브러리의 고지는 `public/licenses/`에 있습니다.

## 통합 화면

`/team/#/login`에서 로그인 후 내 작업, 마이페이지, 의뢰와 초대, 공개 모집, 내 공고, 알림, 회원정보, 계약 및 검수를 이용합니다. 기존 `/team/#/projects` 주소도 유지합니다. 로그인 수단 연결은 [연결 절차](../backend-java/SOCIAL_SIGNUP.md)를 따릅니다. `node tests/unified-session.mjs`로 쿠키와 JWT 요청을 확인합니다.
