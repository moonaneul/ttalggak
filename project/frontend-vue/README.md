# 딸깍 Vue 3 시연

Node와 pnpm이 설치된 환경에서 이 폴더 기준으로 실행합니다.

```text
pnpm install --frozen-lockfile
pnpm dev
```

서버가 안내하는 주소의 `/demo/`에서 의뢰인과 개발자의 전체 업무 흐름을 확인할 수 있습니다. `/sample/`은 가상 납품 화면입니다. 확정 계약과 납품 버전, 검수 근거, 도움 요청, 수정 및 재검수 기록은 브라우저 탭에서 재현합니다. 실제 Spring API 호출과 운영 SMS는 별도입니다.

`pnpm build`와 `pnpm exec vue-tsc --noEmit`으로 빌드와 타입을 검사합니다. 브라우저 회귀는 `node tests/restaurant-demo.mjs`를 실행합니다. 테스트 환경에서는 Playwright 모듈을 설치하거나 `DL_PLAYWRIGHT`에 기존 설치 경로를 지정합니다. Playwright 기본 Chromium 대신 Chrome을 사용할 경우 `DL_CHROME`에 실행 파일 경로를 지정합니다.

시연 화면은 프로젝트의 가상 이미지와 데이터를 사용합니다. 서드파티 라이브러리의 고지는 `public/licenses/`에 있습니다.
