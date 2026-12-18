# 딸깍 체험판 열기

## 바로 화면을 보려면

함께 받은 `DDALKKAK_Demo.html`을 내려받아 Chrome에서 열어 주세요. ZIP으로 받았다면 먼저 압축을 풀어 주세요. 설치나 로그인이 필요 없습니다.

1. **AI와 의뢰 시작** → **메뉴·예약 웹사이트** → **방문 2시간 전까지**를 선택합니다.
2. **공고 작성으로 이동** → **공고 미리보기** → **공고 게시**를 누릅니다.
3. 개발자 추천을 확인합니다. 처음부터 보려면 **시연 다시 시작**을 누릅니다.

이 파일은 식당 의뢰 예시로 진행되는 화면 시연용입니다. 직접 쓴 문장으로 AI를 시험하거나 서버에 저장하려면 아래 팀 앱을 실행해 주세요.

## Git 소스로 실행하려면

저장소 루트에서 Node.js 22.12 이상과 pnpm으로 화면을 준비합니다.

```sh
cd project/frontend-vue
pnpm install --frozen-lockfile
pnpm dev --port 5173 --strictPort
```

[식당 시연 열기](http://127.0.0.1:5173/demo/) · 종료는 터미널에서 `Ctrl+C`입니다.

### 실제 팀 앱에서 의뢰를 작성하려면

위 시연 서버를 종료하고 저장소 루트로 돌아옵니다. 기존 개발 환경의 JDK 21, Maven 3.10.2, 로컬 v3 MySQL, [로그인 설정](project/backend-java/SOCIAL_SIGNUP.md)과 본인의 `project/.env`가 필요합니다.

```sh
python3 -B project/scripts/start_team.py --env-file project/.env
```

Windows에서는 `python3` 자리에 `python`을 사용하세요. 터미널에 주소가 나오면 [팀 로그인](http://localhost:5173/team/#/login)을 열어 테스트 계정으로 로그인합니다. 계정이 없다면 [합성 데이터 안내](project/docs/service-design-v3/verification/DEMO_DATA.md)를 확인하세요.

- **실제 AI 상담**은 `project/ai-service/.venv`와 Ollama의 지정 모델을 준비하고 위 명령 끝에 `--local-ai`를 붙여 실행합니다. 모델은 `AI_LOCAL_OLLAMA_MODEL` 설정을 따르며 기본값은 `qwen2.5:3b`입니다. 수빈 노트북에서 검증한 Qwen3와 결과가 다를 수 있습니다.
- **수빈 노트북**에서는 기존 `딸깍_체험판_실행.cmd`를 열고 준비가 끝나면 [체험판 홈](http://127.0.0.1:5227/team/)에 접속합니다. 이 실행기와 체험 DB는 개인 PC 전용입니다. 다른 PC의 Git 폴더에는 들어 있지 않습니다.
