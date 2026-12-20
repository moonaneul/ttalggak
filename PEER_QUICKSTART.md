# 딸깍 체험판 열기

수빈 브랜치의 ZIP만 받았다면 아래 순서로 **식당 화면 시연**을 실행하세요. 예시 데이터로 진행하므로 로그인과 DB가 필요 없습니다. 직접 입력한 문장을 AI가 분석하거나 서버에 저장하는 방법은 아래의 팀 앱 안내를 참고하세요.

## 1. ZIP을 풀고 준비 확인

[수빈 브랜치](https://lab.ssafy.com/melody0404/ttalggak_Final_PJT_Planning/-/tree/feature/subin-ai-vue)에서 **Code → Download source code → zip**을 선택합니다. 압축을 풀고 `project` 폴더와 이 문서가 나란히 보이는 위치에서 터미널을 엽니다.

```sh
node -v
pnpm -v
```

Node.js 22.12 이상과 pnpm이 필요합니다. 명령을 찾지 못한다면 해당 도구를 설치하고 터미널을 다시 여세요. Windows Chrome에서 Node.js 24.24.0과 pnpm 10.28.2로 확인했습니다. 첫 설치에는 인터넷 연결이 필요합니다.

## 2. 설치와 실행

한 줄씩 실행하세요. 패키지 설치가 완료된 뒤 마지막 줄을 실행합니다.

```sh
cd project/frontend-vue
pnpm install --frozen-lockfile --store-dir=.pnpm-store --node-linker=hoisted
pnpm dev --port 5173 --strictPort
```

터미널을 열어 두고 Chrome에서 [식당 시연 열기](http://127.0.0.1:5173/demo/)를 누릅니다. 주소 끝의 `/demo/`까지 입력해야 합니다.

1. **AI와 의뢰 시작 → 메뉴·예약 웹사이트 → 방문 2시간 전까지**를 선택합니다.
2. **공고 작성으로 이동 → 공고 미리보기**에서 취소 조건을 확인하고 **공고 게시**를 누릅니다.
3. **개발자 추천**에 후보 2명이 나오면 성공입니다. 화면 하단의 **시연 다시 시작**을 누르고 확인하면 홈으로 돌아갑니다.

서버를 종료할 때는 터미널에서 `Ctrl+C`를 누릅니다. 다음에는 같은 `project/frontend-vue` 폴더에서 실행 명령만 입력하세요.

## 3. 실행이 막힐 때

- **EPERM 또는 symlink** 오류가 나면 새 폴더에 ZIP을 다시 풀고 위 설치 명령의 옵션을 모두 포함하세요.
- **pnpm 11**에서 실행할 때 재설치와 함께 오류가 반복되면 설치 완료 후 아래 명령으로 실행하세요.
- **5173 포트를 사용 중**이면 실행 명령과 접속 주소에서 모두 5173을 5174로 바꾸세요. [5174에서 열기](http://127.0.0.1:5174/demo/)
- **빈 화면**이 이어지면 터미널에 오류가 없는지 확인하고 위 시연 주소를 다시 열어 보세요. 첫 접속은 시간이 걸릴 수 있습니다.

```sh
node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort
```

별도로 `DDALKKAK_Demo.html`을 받았다면 설치 없이 Chrome에서 열고 위의 시연 순서만 따라가면 됩니다. 이 파일은 GitLab 소스 ZIP에 포함되지 않습니다.

### 실제 팀 앱에서 의뢰를 작성하려면

위 시연 서버를 종료하고 저장소 루트로 돌아옵니다. 기존 개발 환경의 JDK 21, Maven 3.10.2, 로컬 v3 MySQL, [로그인 설정](project/backend-java/SOCIAL_SIGNUP.md)과 본인의 `project/.env`가 필요합니다.

```sh
python3 -B project/scripts/start_team.py --env-file project/.env
```

Windows에서는 `python3` 자리에 `python`을 사용하세요. 터미널에 주소가 나오면 [팀 로그인](http://localhost:5173/team/#/login)을 열어 테스트 계정으로 로그인합니다. 계정이 없다면 [합성 데이터 안내](project/docs/service-design-v3/verification/DEMO_DATA.md)를 확인하세요.

- **실제 AI 상담**은 `project/ai-service/.venv`와 Ollama의 지정 모델을 준비하고 위 명령 끝에 `--local-ai`를 붙여 실행합니다. 모델은 `AI_LOCAL_OLLAMA_MODEL` 설정을 따르며 기본값은 `qwen2.5:3b`입니다. 수빈 노트북에서 검증한 Qwen3와 결과가 다를 수 있습니다.
- **수빈 노트북**에서는 기존 `딸깍_체험판_실행.cmd`를 열고 준비가 끝나면 [체험판 홈](http://127.0.0.1:5227/team/)에 접속합니다. 이 실행기와 체험 DB는 개인 PC 전용입니다. 다른 PC의 Git 폴더에는 들어 있지 않습니다.
