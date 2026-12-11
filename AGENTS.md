# 딸깍 개발 에이전트 진입점

이 저장소는 Java·Vue·AI 공동 개발용이다. 기본 작업 환경은 ChatGPT Work다. Work에서 Drive 공통 8개를 읽고 파일 ID·해시·최신 표식을 대조한 뒤 검증 캐시를 seed한다. 다른 환경에서는 아래 검증 캐시를 사용한다.

1. 로컬 Python으로 python -B harness/main.py sync-context --mode offline 실행. Windows에서는 저장소 루트의 harness.ps1을 사용하면 .harness/local.json의 Python 경로를 찾는다 (PowerShell: .\harness.ps1 sync-context --mode offline). 보고된 documents 경로의 AGENTS.md, PROGRESS.md, PLAN.md와 관련 REQUIREMENTS.md, DESIGN.md, AI.md, SECURITY.md, PROJECT.md를 읽는다. DDALKKAK_DRIVE_ACCESS_TOKEN이 승인되어 설정된 환경에서는 sync-context --mode pull --apply로 새 공유본을 확인할 수 있다. 캐시는 마지막 검증 자료이며 원격 최신 미확인은 명시한다.
2. python -B harness/main.py check-backend-updates 실행. 실제 원격 기본 브랜치의 PROGRESS.md, CHANGELOG.md, REQUIREMENTS.md, DESIGN.md 등과 팀 정책을 Git ref로 읽는다. 보고/코드/실측/통합 SHA를 나누어 기록한다. 관련 변경은 코드 및 계약과 대조한다.
3. python -B harness/main.py start-task --purpose "<작업>" --feature FR-22 (ID는 대상에 맞춤)로 기준 고정. specs 및 harness/main.py trace --id <ID>에서 AC와 후보 코드를 본다.
4. 로컬 .harness/local.json은 harness/config.example.json을 참고하여 설정한다. 환경 검사 및 실제 실행은 harness/README.md에 있다. 도구와 실제 데이터 처리는 기존 승인 범위와 격리 DB를 사용한다. 서비스 AI는 Java가 허용한 근거만 읽으며, 판단과 업무 확정은 Java DB 및 당사자에게 있다.
5. 코드 수정 뒤 필요한 검증을 실행하고 실제 결과를 기록한다. python -B harness/main.py run-tests --profile smoke 또는 contract/java/social/real/vue/security/harness/full을 선택한다. finish-task로 작업 중 변경과 시험 SHA를 재대조한다.
6. 원격 Push는 사용자 승인된 feature/subin-ai-vue만 허용. safe-push 기본은 사전 검사, --apply는 별도 명시 쓰기다. master/main/페어·팀 통합 브랜치는 읽기만 한다. finish-task로 현재 커밋의 시험과 원격 기준을 고정하고 safe-push 미리보기 및 --apply로 진행한다. 직접 git push는 Harness 내부 또는 명시적 예외에만 사용한다. 비밀·비공개 원본·실무 증빙·평가 정답·모델·로컬 설정은 저장소와 외부 모델에 업로드 금지. 코드 외부 에이전트 전송도 해당 승인 범위 안에서만 허용한다.

7. 구조와 공식 의무는 `specs/ARCHITECTURE.md`, `specs/architecture-rules.json`, `specs/ssafy-compliance.json`에서 확인한다. 대상 공식 ID와 프로젝트 FR/NFR·AC를 같이 추적하고 신규 코드의 계층, 허용 의존성과 재사용할 공통 경계를 정한다. Java Controller → Service → Mapper, Vue UI → API client, AI 업무 → model_gateway 및 Java DB의 권한을 유지한다.
8. 완료 조건에 관련 기능·기술 계약·보안·구조·공식 명세 영향과 필요한 브라우저 증거를 포함한다. `run-tests --profile architecture`, `run-tests --profile compliance`, `finish-task --require <profile>`로 현재 커밋을 검증한다. 제출 판정은 `run-tests --profile compliance --mode submission`을 사용한다. 기존 구조 예외는 승인된 이유를 기록하고 critical은 예외로 처리하지 않는다. `specs/AI_WORK_HANDOFF.md`에 Work A/B 작업 폴더·DB·포트·GPU·Drive·Push 소유 범위를 유지한다.

공통 규칙 정본은 Google Drive AGENTS.md와 팀 기본 브랜치의 실제 설계다. 이 파일은 절차 진입점이고 공통 문서 복사본은 .harness/context에 유지한다. 스크립트 및 후크는 로컬 방어 수단이며 팀 원격 보호 정책을 대체하지 않는다. 독립 Codex CLI·Claude Code·BAZE·Drive OAuth는 사용자 결정으로 보류되어 있다. 기존 도구와 진입점을 보존한다.
