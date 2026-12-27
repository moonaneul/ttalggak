# 딸깍 식당 체험판 열기

수빈 브랜치의 ZIP으로 **화면 시연**을 실행합니다. 로그인 없이 예시 데이터로 상담부터 개발자 추천까지 볼 수 있습니다. 직접 입력한 문장의 AI 분석과 DB 저장은 아래의 팀 앱에서 진행하세요.

## 처음 한 번만 설치하고 빌드하기

1. GitLab [수빈 브랜치](https://lab.ssafy.com/melody0404/ttalggak_Final_PJT_Planning/-/tree/feature/subin-ai-vue)에서 **Code → Download source code → zip**을 선택하고 압축을 풉니다.
2. 이 문서와 `project` 폴더가 나란히 보이는 위치에서 터미널을 엽니다. Windows에서는 해당 폴더의 빈 곳을 우클릭하고 **터미널에서 열기**를 선택합니다.
3. 아래 명령을 한 줄씩 실행합니다. 명령을 찾을 수 없으면 Node.js 22.12 이상과 pnpm을 설치하고 터미널을 다시 여세요. Windows에서 Node.js 24.24.0과 pnpm 10.28.2로 확인했습니다.

```sh
node -v
pnpm -v
```

처음 패키지를 내려받을 때 인터넷이 필요합니다. 각 명령이 끝난 뒤 다음 줄을 실행하세요. 빌드는 시연 화면을 미리 준비해 둡니다.

```sh
cd project/frontend-vue
pnpm install --frozen-lockfile --store-dir=.pnpm-store --node-linker=hoisted
pnpm build
```

## 체험판 실행하기

**첫 실행과 재실행 모두** `project/frontend-vue` 폴더에서 다음 한 줄을 실행합니다.

```sh
node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 5173 --strictPort
```

터미널에 `Local` 주소가 나타나면 창을 열어 둔 채 Chrome에서 [식당 시연 열기](http://127.0.0.1:5173/demo/)를 누르세요. 주소 끝에 `/demo/`가 있어야 합니다.

1. **AI와 의뢰 시작 → 메뉴·예약 웹사이트 → 방문 2시간 전까지**를 선택합니다.
2. **공고 작성으로 이동 → 공고 미리보기**에서 ‘방문 2시간 전까지 직접 취소’를 확인하고 **공고 게시**를 누릅니다.
3. **개발자 추천**에 예약메이커와 웹공방이 보이면 성공입니다. 화면 하단의 **시연 다시 시작**을 누르고 확인하면 홈으로 돌아갑니다.

## 종료와 다음 실행

- 서버를 끄려면 실행 중인 터미널에서 `Ctrl+C`를 누릅니다. 브라우저 탭만 닫았다면 같은 주소를 다시 열면 됩니다.
- 같은 폴더에서 다시 시연할 때는 **실행 명령 한 줄**만 입력합니다.
- 새 ZIP을 받으면 새 폴더에 풀고 설치와 빌드부터 다시 합니다. 같은 폴더에서 화면 코드를 수정했다면 서버를 종료하고 `pnpm build` 후 다시 실행합니다.

## 실행이 막힐 때

- **포트 5173 사용 중**이면 실행 명령의 `5173`을 `5174`로 바꾸고 [5174에서 시연 열기](http://127.0.0.1:5174/demo/)를 누릅니다.
- **EPERM 또는 symlink** 오류가 뜨면 새 폴더에 ZIP을 다시 풀고 설치 명령의 옵션을 모두 포함하세요.
- **dist 폴더가 없거나 예전 화면이 보이면** 터미널에서 `Ctrl+C`로 종료한 뒤 `project/frontend-vue`에서 `pnpm build`가 성공했는지 확인하고 다시 실행하세요.
- **빈 화면**이 이어지면 터미널의 오류와 주소의 포트, `/demo/`를 확인하세요. `dist` 안의 HTML을 직접 더블클릭하면 필요한 파일을 읽지 못할 수 있습니다.

## 팀 앱과 실제 AI 상담

소스 ZIP에는 별도 배포용 `DDALKKAK_Demo.html`, 수빈 노트북 전용 `딸깍_체험판_실행.cmd`, 개인 `project/.env`, 체험 DB와 AI 모델 파일이 들어 있지 않습니다. 별도로 받은 `DDALKKAK_Demo.html`은 Chrome에서 바로 열 수 있습니다.

팀 앱은 시연 서버를 종료한 뒤 사용합니다. Python, JDK 21, Maven 3.10.2, 로컬 v3 MySQL, [로그인 설정](project/backend-java/SOCIAL_SIGNUP.md)과 본인의 `project/.env`를 준비하세요. 저장소 최상위 폴더에서 다음 명령을 실행합니다.

```sh
python -B project/scripts/start_team.py --env-file project/.env
```

Windows 외 환경에서는 필요에 따라 `python`을 `python3`으로 바꾸세요. 준비가 끝나면 [팀 로그인](http://localhost:5173/team/#/login)에서 테스트 계정으로 로그인합니다. 계정이 없다면 [합성 데이터 안내](project/docs/service-design-v3/verification/DEMO_DATA.md)를 확인하세요.

실제 AI 상담은 `project/ai-service/.venv`와 Ollama 모델을 준비하고 위 명령 끝에 `--local-ai`를 붙입니다. `AI_LOCAL_OLLAMA_MODEL`의 기본값은 `qwen2.5:3b`이며 수빈 노트북에서 검증한 Qwen3와 결과가 다를 수 있습니다. 위의 빠른 실행 검증 범위는 Windows Chrome의 식당 화면 시연입니다.
