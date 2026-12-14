# 딸깍 공동 개발

공동 통합 기준은 `develop`이다. 하늘은 `feature/haneul-backend`에서 Java를, 수빈은 `feature/subin-ai-vue`에서 Vue와 AI를 개발한다. 기존 `integration/review-20261210`은 이전 통합 기록이다. `master`는 기존 공통 문서와 최종 제출용으로 유지한다.

기능 개발 전과 푸시 전에 상대 브랜치와 develop의 최신 변경을 비교한다. API, DB, 인증이 겹치면 영향과 재검증 결과를 기록한다. 수빈의 전용 Push 도구는 수빈 브랜치에만 사용한다. 하늘은 사용자 승인 범위에서 본인 브랜치로 일반 Push한다. 통합은 양쪽 작업을 확인한 뒤 진행한다. 상대 브랜치에 대신 쓰지 않는다.

- 기존 버전, 상태 전이, API, DB 스키마, 테스트를 먼저 확인하고 재사용한다. 공통 API나 스키마를 변경할 때는 Java, Vue, AI 사용처와 기존 데이터의 호환성을 함께 확인한다.
- 각 작업은 설계, 코드 구현, 팀 연동, 테스트를 구분해 [진행 현황](PROGRESS.md)에 기록한다. 확정 원문이 확인된 사항은 승인 출처를 기록한다.
- 커밋 전 `git diff --check`와 변경 범위에 맞는 테스트를 실행한다. 비밀정보, 실제 문서·결제 증빙, DB 덤프, 로컬 도구 및 빌드 결과물은 커밋 대상에서 제외한다.
- Push는 일반 fast-forward 경로를 사용한다. 원격 작업이 앞서면 이력을 확인하고 충돌의 영향을 검토한다. 강제 Push와 브랜치 삭제는 별도 합의가 필요하다.

## 수빈 작업 환경과 공동 검증 도구

이 저장소는 Java·Vue·AI 공동 개발용이다. 기본 작업 환경은 ChatGPT Work다. Work에서 Drive 공통 8개를 읽고 파일 ID·해시·최신 표식을 대조한 뒤 검증 캐시를 seed한다. 다른 환경에서는 아래 검증 캐시를 사용한다.

1. 로컬 Python으로 python -B harness/main.py sync-context --mode offline 실행. Windows에서는 저장소 루트의 harness.ps1을 사용하면 .harness/local.json의 Python 경로를 찾는다 (PowerShell: .\harness.ps1 sync-context --mode offline). 보고된 documents 경로의 AGENTS.md, PROGRESS.md, PLAN.md와 관련 REQUIREMENTS.md, DESIGN.md, AI.md, SECURITY.md, PROJECT.md를 읽는다. DDALKKAK_DRIVE_ACCESS_TOKEN이 승인되어 설정된 환경에서는 sync-context --mode pull --apply로 새 공유본을 확인할 수 있다. 캐시는 마지막 검증 자료이며 원격 최신 미확인은 명시한다.
2. python -B harness/main.py check-backend-updates 실행. 실제 원격 기본 브랜치의 PROGRESS.md, CHANGELOG.md, REQUIREMENTS.md, DESIGN.md 등과 팀 정책을 Git ref로 읽는다. 보고/코드/실측/통합 SHA를 나누어 기록한다. 관련 변경은 코드 및 계약과 대조한다.
3. python -B harness/main.py start-task --purpose "<작업>" --feature FR-22 (ID는 대상에 맞춤)로 기준 고정. specs 및 harness/main.py trace --id <ID>에서 AC와 후보 코드를 본다.
4. 로컬 .harness/local.json은 harness/config.example.json을 참고하여 설정한다. 환경 검사 및 실제 실행은 harness/README.md에 있다. 도구와 실제 데이터 처리는 기존 승인 범위와 격리 DB를 사용한다. 서비스 AI는 Java가 허용한 근거만 읽으며, 판단과 업무 확정은 Java DB 및 당사자에게 있다.
5. 코드 수정 뒤 필요한 검증을 실행하고 실제 결과를 기록한다. python -B harness/main.py run-tests --profile smoke 또는 contract/java/social/real/vue/security/harness/full을 선택한다. finish-task로 작업 중 변경과 시험 SHA를 재대조한다.
6. 수빈 작업 환경에서 원격 Push는 사용자 승인된 feature/subin-ai-vue만 허용. safe-push 기본은 사전 검사, --apply는 별도 명시 쓰기다. master/main/페어·팀 통합 브랜치는 읽기만 한다. finish-task로 현재 커밋의 시험과 원격 기준을 고정하고 safe-push 미리보기 및 --apply로 진행한다. 직접 git push는 Harness 내부 또는 명시적 예외에만 사용한다. 비밀·비공개 원본·실무 증빙·평가 정답·모델·로컬 설정은 저장소와 외부 모델에 업로드 금지. 코드 외부 에이전트 전송도 해당 승인 범위 안에서만 허용한다.

7. 구조와 공식 의무는 `specs/ARCHITECTURE.md`, `specs/architecture-rules.json`, `specs/ssafy-compliance.json`에서 확인한다. 대상 공식 ID와 프로젝트 FR/NFR·AC를 같이 추적하고 신규 코드의 계층, 허용 의존성과 재사용할 공통 경계를 정한다. Java Controller → Service → Mapper, Vue UI → API client, AI 업무 → model_gateway 및 Java DB의 권한을 유지한다.
8. 완료 조건에 관련 기능·기술 계약·보안·구조·공식 명세 영향과 필요한 브라우저 증거를 포함한다. `run-tests --profile architecture`, `run-tests --profile compliance`, `finish-task --require <profile>`로 현재 커밋을 검증한다. 제출 판정은 `run-tests --profile compliance --mode submission`을 사용한다. 기존 구조 예외는 승인된 이유를 기록하고 critical은 예외로 처리하지 않는다. `specs/AI_WORK_HANDOFF.md`에 Work A/B 작업 폴더·DB·포트·GPU·Drive·Push 소유 범위를 유지한다.

Work A는 발표용 Vue를 기반으로 페어가 실제 API를 연결한 최신 팀 Vue를 인수한다. 역할, 권한, 상태, 기존 CHANGE·REVIEW_GUIDE를 보존하고 기존 공용 세션/API를 재사용한다. Work B는 별도 clone에서 CONSULT의 Python·시험을 맡는다. 두 Work의 기준, 잠금, 전달 규칙은 `specs/AI_WORK_HANDOFF.md`에 있다. Work A만 공통 Drive 및 SUBIN을 갱신한다. 공통 Drive의 기존 Markdown은 승인된 8개만 갱신한다. 이번 CONSULT 인수의 WORK_HANDOFF 폴더에는 사용자 승인에 따라 `WORK_A_STATUS.md`, `BASELINE.md`, `INTEGRATION_STATUS.md`를 기존 ID로 관리한다. Work B 문서와 소스·bundle·모델·민감 로그는 이 공유 범위에서 제외한다.

Work A와 B는 각자 승인된 업무를 독립적으로 수행한다. Work B의 FastAPI·AI Preview·프롬프트·검색·합성 평가·시험·로컬 커밋에 Work A 승인을 받는 절차는 없다. 파일 상태의 부재나 지연은 상대 개발의 근거로 해석하지 않는다. Java·Vue·공식 명세·공통 문서·SUBIN은 Work A가 맡고, AI 변경을 서비스에 넘기는 시점에만 기준 SHA, 공유 계약 및 증거를 조율한다. GPU 임대는 실행 권한이며 코드 개발 권한과 별도다. `harness/work_state.py`는 checkout 소유자 기준으로 자기 상태 파일만 기록한다.

공유 상태와 모델 잠금은 `DDALKKAK_HANDOFF_DIR` 또는 로컬 `.harness/local.json`의 `handoff_dir`에서 조회한다. 두 설정을 함께 쓰면 같은 절대 경로를 지정한다. 현재 공유 폴더는 프로젝트 작업공간의 `work-ab-shared/handoff`다. Work A와 두 Work B 평가 checkout의 전환 검증이 완료되어 `MODEL_LEASE.json`이 활성화될 때까지 실제 모델 실행은 대기한다.

공통 규칙 정본은 Google Drive AGENTS.md와 팀 기본 브랜치의 실제 설계다. 이 파일은 절차 진입점이고 공통 문서 복사본은 .harness/context에 유지한다. 스크립트 및 후크는 로컬 방어 수단이며 팀 원격 보호 정책을 대체하지 않는다. 독립 Codex CLI·Claude Code·BAZE·Drive OAuth는 사용자 결정으로 보류되어 있다. 기존 도구와 진입점을 보존한다.
