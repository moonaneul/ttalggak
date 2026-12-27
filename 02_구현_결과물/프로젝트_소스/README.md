# 딸깍 실행 안내

팀 시연 저장소의 demo/peer-ai-20261222 커밋 7eed9b5b9df050094528a4b9bc967b638eec8a2d의 소스에 일반 보완 작업 시작과 검수 미완료 사유 안내를 반영했다. project 아래의 frontend-vue가 화면, backend-java가 업무 API, ai-service와 contract-intelligence가 AI 처리, contracts가 연동 규격이다.

1. JDK 21, Maven 또는 포함된 Maven Wrapper, MySQL 8.4, Node.js 24, pnpm, uv와 Python 3.13.18을 준비한다.
2. 새 격리 MySQL DB를 만들고 02_구현_결과물/DB/schema.sql, 02_구현_결과물/활용_데이터셋/required_skills.sql 순으로 적용한다. 후기 시연용 테이블은 DB/feedback_demo.sql을 확인한다. 합성 검증 픽스처는 별도 시험 DB용이다.
3. project/.env.example을 로컬 .env로 복사하고 DB_HOST, DB_PORT, DB_USERNAME, DB_PASSWORD, V3_DB_NAME을 설정한다. DB 사용자는 해당 시연 DB 전용 일반 계정을 쓴다. 모델 파일 및 제공자 키는 각 실행 환경에서 준비한다.
4. project 디렉터리에서 의존성을 설치한다.

```sh
uv sync --directory ai-service --frozen
pnpm --dir frontend-vue install --frozen-lockfile
```

5. 팀 시연 모델 Qwen3-4B-Instruct-2507 Q4_K_M과 llama.cpp b12925의 llama-server 경로를 지정한다. 아래 명령의 두 경로는 실제 설치 위치로 바꾼다.

```sh
ai-service/.venv/bin/python -B scripts/start_peer_demo.py --env-file .env --model /path/to/model.gguf --llama-server /path/to/llama-server
```

Windows에서는 ai-service/.venv/Scripts/python.exe와 llama-server.exe 경로를 쓴다. 실행기가 출력한 로컬 주소의 /team/#/에서 역할별 화면을 연다. 의뢰인과 개발자 계정을 서로 다른 브라우저 프로필로 열면 양측의 합의를 확인할 수 있다.

계약서 법령 검토는 별도 검증된 법령 인덱스와 팀 검증 자료가 있어야 켤 수 있다. 위 기본 명령은 일반 AI를 실행한다. 소셜 로그인도 제공자별 로컬 앱 설정이 필요하다.

## 예제 데이터 생성

격리된 시연 DB로 앱을 실행한 뒤 프로젝트 디렉터리에서 다음 명령을 사용한다. 주소는 실행기가 출력한 로컬 주소로 바꾼다. 같은 DB에서 같은 배치 이름으로 다시 실행하면 이전 적재 기록을 사용한다.

```sh
ai-service/.venv/bin/python scripts/seed_demo.py --base-url http://127.0.0.1:8080 --batch submission-demo --apply
```

## 계약서 법령 검토 시연

검증된 2026년 12월 23일 법령 자료의 원본 폴더 구조를 유지하고, 기본 실행 명령 끝에 다음 두 옵션을 붙인다. 첫 경로는 `verification.json`과 `snapshot-db.hex`가 있는 외부 검증 폴더다. 상위 폴더에는 `source_plan.json`과 `bodies/`가 있어야 한다. 모델 가중치와 법령 DB 내보내기는 별도로 준비한다.

```text
--legal-dir /path/to/law-refresh/verification-folder --demo-law-date 2026-12-23
```

첫 계약 초안을 저장한 뒤 계약서 AI에서 검토 자료를 준비하고 지급 조건 검토를 실행한다. 화면의 법령 기준일과 인용 조문을 확인한다. 이 시연에는 기준일 이후 개정 사항이 반영되지 않는다.
