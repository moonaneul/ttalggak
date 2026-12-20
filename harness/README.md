# 딸깍 개발 Harness

Python 3.13 표준 라이브러리 기반 진입점이다. Windows PowerShell에서 저장소 루트로 이동한 뒤 기존 venv Python을 사용한다. .\harness.ps1 check-environment처럼 wrapper를 호출해 설정된 Python으로 실행할 수도 있다. 로컬 환경 경로는 .harness/local.json 또는 DDALKKAK_<이름> 환경 변수에서 읽는다. 설정에 비밀번호나 API 키를 기록하지 않는다.

## 공동 브랜치 비교

`python3 -B harness/main.py check-backend-updates`는 원격을 확인한 뒤 변경 파일과 커밋을 보고한다. `peer_branch`의 기본값 `auto`는 수빈 작업 브랜치에서 하늘의 `feature/haneul-backend`를, 하늘 작업 브랜치와 develop에서는 수빈의 `feature/subin-ai-vue`를 확인한다. 기존 로컬 설정이 삭제된 브랜치를 가리킨다면 값을 `auto`로 바꾼다. 공동 브랜치와 현재 작업에 모두 반영된 공통 커밋을 기준으로 비교한다. 오프라인 결과는 원격 최신 확인이 아니다. 아래 safe-push 절차는 수빈 전용이다.

## 작업 순서

- python -B harness/main.py check-environment
- python -B harness/main.py sync-context --mode offline
- python -B harness/main.py check-backend-updates --record
- python -B harness/main.py start-task --purpose "변경 분석" --feature FR-22
- python -B harness/main.py trace --id FR-22
- python -B harness/main.py run-tests --profile smoke
- python -B harness/main.py restore
- python -B harness/main.py finish-task --require smoke --completed "실제 시험 확인" --next-command "다음 명령"
- python -B harness/main.py safe-push --expected <검토한 HEAD> (미리보기)
- 승인된 명시적 쓰기: 위 명령에 --apply. 해당 HEAD에서 검증한 finish 기록과 원격 최신 일치가 필수다.

공동 이력에 전송 제한 PDF가 있어 SUBIN으로 가져올 수 있는 트리를 별도로 만들었으면 `finish-task --require full --reviewed-source <통합본 SHA> --excluded-document <PDF 경로>`로 대조한다. 통합본은 최신 develop과 페어 커밋을 조상으로 가져야 하고, 전송 후보와의 Git 트리 차이는 지정한 PDF 한 건의 삭제만 허용된다. 실제 푸시 직전에 최신 원격 기준과 같은 대조를 다시 실행한다. SUBIN fast-forward, 전송 이력 검사, 현재 HEAD 시험 및 개발 검사는 동일하게 적용한다.

변경 감지는 Git fetch 및 ref 읽기만 수행하며 checkout, merge, rebase, reset을 하지 않는다. default branch 및 peer branch를 독립 확인하고 문서 blob/내용 변화, code diff, 신규 브랜치 후보, 계약 파일 위험을 .harness/backend-report.json에 기록한다. D 분류는 자동 확정 판단 대신 팀 리뷰 후보이다. baseline.json의 last_integrated_peer_sha는 담당자가 실제 통합 검증 후 변경한다. 작업 중 발견한 신규 ref 변경은 다시 검토한다. --offline에서는 캐시를 읽고 원격 미검증으로 처리하며 Push가 차단된다.

## 실행 및 검증

run-tests는 smoke(정적 요구 추적, v3, FastAPI), contract(정적+Java/Python 왕복), java(기본, 13개 클래스 CORE 및 기존 모의 연동), social(09 delta 적용한 격리 DB의 합성 소셜 가입), ai, security, vue, real, harness, full을 지원한다. 새 OAuth2-client Maven 의존성이 캐시에 없으면 최초 social 시험에서 기존 Maven 설정으로 받아 온다. 실제 제공자 자격 증명은 격리 검증 환경에서 제외한다. 결과 로그와 JSON은 .harness/test-runs에 저장하고 커밋하지 않는다. 실행 시각·HEAD·작업 트리 상태·결과를 기록한다. full --browser는 실제 CHANGE/REVIEW_GUIDE/장애 브라우저 결과를 확인한다. Surefire 메서드별 java-*-cases.json 및 acceptance-evidence.json은 중복 없이 기본 Skip·별도 프로필 재실행·남은 Skip·AC 증거를 기록한다. core는 전용 연결과 합성 DB에서만 실행한다.

start-all은 개발 시연 서버를 영구적으로 띄우는 기능이 아닌 소유한 임시 MySQL, FastAPI, 로컬 Qwen, Java 통합 시험을 실행하고 종료하는 안전한 smoke 진입점이다. --browser를 지정하고 Chrome/Playwright를 설정하면 실제 /team/ 및 Vue 테스트를 실행할 수 있다. 기존 DB 및 프로세스를 종료하지 않는다. 실제 사용자는 project/scripts/start_local_ai.py --repository <repo> --runtime <runtime>와 Spring db 프로필 및 Vite /team/을 사용하되 허용된 전용 DB만 사용한다. 상세는 project/INTEGRATION.md.

팀 Java 21, Maven 3.10.2와 기존 Maven cache, Python venv, MySQL 8.4.13, Node/pnpm, Qwen GGUF/llama.cpp 경로를 local.json에 지정한다. Node/pnpm은 런타임 갱신 시 고정 경로가 바뀔 수 있으므로 현재 PATH에서 확인되면 null로 둔다. 예제는 null이며 값은 외부 전송하지 않는다. Chrome/Playwright는 선택이다.

공유 계약의 SHA-256은 바이트 기준이다. Windows의 core.autocrlf 설정과 무관하게 .gitattributes가 project/contracts의 체크아웃 줄바꿈을 LF로 보존한다. 이전 CRLF 복제본은 변경 중 소스를 보존한 뒤 새 checkout에서 다시 검증한다. 계약 원본이나 잠금 해시를 임의 변경하지 않는다.

## Architecture 및 SSAFY 공식 명세

- `run-tests --profile architecture`는 Java·Vue·FastAPI 의존성을 검사한다. `architecture.json`에 SHA, 검사 범위, 위치와 위험도, 기존·신규·해결 기록을 남긴다. 승인된 기존 경계는 `specs/architecture-baseline.json`으로 관리한다. critical 및 신규 boundary가 개발을 차단한다.
- `run-tests --profile compliance`는 공식 ID와 내부 FR/NFR/AC, 코드, 시험, 기술 및 제출물 매핑의 일관성을 검사한다. `run-tests --profile compliance --mode submission`은 준비되지 않은 필수 기능·기술·산출물이 있으면 실패 상태를 반환한다. `compliance.json`에 세부 조건과 증거를 남긴다. 현재 clean HEAD의 검증 기록만 F1310 실측 판정에 재사용한다.
- `full --browser`에는 두 개발 검사가 포함된다. `finish-task`와 `safe-push --apply`는 두 개발 기준을 현재 HEAD에서 확인한다. 제약과 사람 검토 범위는 `specs/ARCHITECTURE.md`에 있다.

팀 합성 OAuth 브라우저는 `vue --browser` 및 `full --browser`에서 실행한다. 실제 회원/공고 브라우저 시험은 Chrome을 선택한 core Java 실행에서 격리 MySQL과 Spring을 사용한다. 실제 모델 시험기는 `handoff_dir` 설정으로 조회한 공통 `model.lease`를 잡고 종료한다. `DDALKKAK_HANDOFF_DIR`를 함께 지정하면 같은 절대 경로여야 한다. `MODEL_LEASE.json`이 활성화되기 전에는 실제 모델 프로필이 실행을 멈춘다. 분리 작업 방법과 현재 검증 범위는 `specs/AI_WORK_HANDOFF.md`에 있다.

공유 상태는 `python -B harness/work_state.py record --task-id <ID> --feature <FR> --status ACTIVE`로 작성한다. 현재 checkout에 일치하는 인수인계 소유자만 자기 상태 파일을 원자적으로 갱신한다. `resources`는 공유 모델 잠금의 현재 소유를 조회하며 Work A만 공통 조회 스냅샷을 쓴다. 상태 기록은 코드 개발 허가나 전제 조건이 아니다.

## Drive 캐시

기존 파일 ID 8개가 context.py에 고정돼 있으며 Work의 승인된 읽기 검증 결과로 최초 캐시를 seed한다. 독립 실행: 필요한 경우 승인된 Drive OAuth 액세스 토큰을 환경 변수 DDALKKAK_DRIVE_ACCESS_TOKEN으로 설정하고 sync-context --mode check, pull --apply, push --local <공통 문서 폴더> --apply를 사용한다. 토큰이 없으면 offline만 이용한다. 새 OAuth 가입·권한 설정은 별도다. 변경 시 원격 re-read, 같은 ID, MD5, marker, 양방향 충돌, 조건부 쓰기 ETag 확인을 적용한다. ETag가 없으면 write는 중단된다. 실제 독립 API 인증/쓰기 검증은 실행 결과에 따른다. 캐시는 generation과 pointer를 사용해 이전 검증본을 유지한다.

git hook은 install-hook으로 기존 active hook 및 hooksPath의 존재를 먼저 확인하고 로컬에 설치한다. safe-push는 명시 Git ref 및 승인 URL만 허용하고 fast-forward와 새 커밋 전체의 Blob을 검사한다. 일반 pre-push 훅은 Git의 --force 플래그 자체를 볼 수 없으나 비 fast-forward를 거절한다. GitLab 보호정책을 자동 변경하지 않는다.

## 에이전트 생명주기

Codex의 AGENTS.md 자동 검색 및 Claude의 CLAUDE.md 가져오기를 사용한다. 공식 가이드에서 SessionStart/PreCompact/Stop 지원을 확인했다. hooks.example.json과 agent_hook.py는 프로젝트 루트에서 실행하는 선택형 템플릿이다. 실제 Python 경로와 작업 디렉터리를 확인하여 Codex 프로젝트 hooks.json 또는 Claude 프로젝트 settings.json의 hooks 항목에 병합하고 에이전트의 신뢰 검토를 거쳐야 한다. 기존 설정이나 신뢰 상태는 변경하지 않는다. 스크립트는 입력 이벤트의 대화·원본 로그를 저장하지 않고 현재 SHA, 선택 기능, 작업 상태만 체크포인트로 기록한다. 일반 CLI의 start-task/restore/finish-task를 언제나 사용할 수 있다.

- Codex https://developers.openai.com/docs/hooks
- Claude https://code.claude.com/docs/en/hooks

## 명세와 상태

specs/reference-index.json은 원본 v19 ZIP의 화면/UC 식별자와 해시만 포함한다. specs/trace.json은 기존 v19 요구 JSON과 v3 추적표에서 생성한 검증용 스냅샷이며 trace 명령은 현재 코드·DDL·API로 재계산한다. 정적 후보와 실제 AC 검증은 구분한다. 최신 팀 원문 R-*·정책 48개는 specs/PEER_REVIEW.md에서 별도로 관리한다. 일시적인 세션 상태, 보고서, 환경 설정 및 공통 Drive 사본은 .harness에 보관하고 조회 명령으로 복원한다.

## 현재 커밋의 기술 산출물 검증

기존 설치 안내의 Python 환경에서 저장소 루트를 기준으로 실행한다.

1. 깨끗한 작업 트리에서 `python -B harness/main.py run-tests --profile full --browser`로 전체 검사를 마친다.
2. 전 그룹 통과 후 `python -B harness/release_proof.py`를 실행한다. A07 Spring Boot와 A08 Vue는 추적된 소스 전체, A09는 빈 MySQL용 01 및 03~10, A10은 검토된 합성 SQL과 설명만 내보낸다. 02는 이전 버전 업그레이드용이므로 신규 설치에 넣지 않는다.
3. `python -B harness/main.py run-tests --profile compliance --mode submission`으로 독립 검사한다. `.harness/deliverables/<HEAD>/<전체 실행 ID>/`의 검증 기록과 네 파일을 원래 소스에서 다시 계산해 대조한다. 같은 커밋 안에 미래의 자기 커밋 번호를 적지 않는다.
4. 파일을 수정하거나 다른 전체 회차를 시작한 뒤에는 해당 회차를 다시 확인한다. 이전 자료가 달라졌을 때 덮어쓰지 않는다. 소스 변경 시 새 커밋에서 전체 검사를 다시 진행한다.

로컬 기술 자료를 확인한 결과는 실제 외부 계정 연동, 개인정보 보관·파기 기준, 다른 문서의 검토, 팀과 학교의 승인을 대신하지 않는다. 실행 도중의 개발 검사와 종료 후 별도 제출 검사도 별개다.


## 사용자 인수 검사

전체 기술 검사 뒤 같은 커밋에서 다음 명령을 실행한다. 역할별 평가는 별도 검토자가 조건별 기대·거절 사례를 실제 관찰과 대조해 기록한다. 이 명령은 문장 의미의 자동 판정이나 서비스 공개 승인을 수행하지 않는다.

```powershell
.\harness.ps1 review-acceptance --manifest <로컬_검토_묶음>/manifest.json
```

- 묶음 루트의 manifest.json은 head, full, independent, conditions를 담는다. 파일 참조는 묶음 내부의 상대 경로 file과 SHA-256인 sha256을 묶는다. full은 해당 커밋의 전체 기술 검사 summary.json을 가리킨다.
- conditions의 키는 specs/trace.json의 수용 조건 104개다. 각 행은 source에 승인 원문, role에 검증 역할, positive와 negative에 확인할 동작과 거부 사례, observed에 관찰과 검토 근거, proof에 실제 자료 참조 목록, status에 PASS·FAIL·PARTIAL·BLOCKED·NOT_RUN 중 하나, remaining에 남은 조건을 쓴다. 조건을 나누어 분모를 바꾸지 않는다.
- independent가 가리키는 JSON에는 해당 head, type 값 synthetic-held-out, 검증 전 고정한 plan과 실행한 output에 대한 파일 참조, 사례 ID별 reviews를 둔다. plan은 합성 사례 ID별 레코드이며 독립군에만 role이 있다. output은 id, http, pair, mode, inference_build와 result를 포함하는 JSONL이다. reviews는 각 독립 입력에 status와 observed를 기록한다. 원본 응답과 기술 기록, 개인정보·비밀값은 분리 관리한다. 비공개 자료와 평가 정답은 저장소에 올리지 않는다.
- 수용 조건은 104개 중 99개 이상일 때 target_reached가 참이다. 별도 독립 상담은 역할 10개에 4건씩, 최초 요청 27건과 후속 답변 13건으로 구성한다. 실모델 추론을 거쳐 독립 판독에서 완전 충족한 사례가 40건 중 38건 이상이어야 independent_target_reached가 참이다. 두 비율은 합산하거나 반올림하지 않는다. 두 목표를 함께 확인할 때는 both_targets_reached를 본다.
- 새 검증에 앞서 입력과 평가 기준을 고정하고 파일 지문을 보존한다. 각 입력의 input에는 실제 전달한 CONSULT 요청을 둔다. 출력에는 요청 객체를 전송 순서대로 공백 없이 직렬화한 UTF-8의 request_sha256, 과제 task, 모델 build, 처리 시간 ms, 응답의 response_id와 echo를 남긴다. 22초 초과, 다른 요청의 응답, 중복 사례, 잘못된 모델 표기는 통과 근거로 사용할 수 없다. 판독자는 주체·입력·행동·결과·조건·근거·완결된 문장과 질문을 직접 대조한다. 수정 과정에서 확인한 문제는 회귀용으로만 보존한다.
- 기술 검사가 실패하거나 명시적 인수 실패 또는 독립 상담의 미해결 판정이 하나라도 있으면 gate_pass는 거짓이다. all_conditions_passed는 104개 모두가 충족될 때만 참이다. 미확인은 unverified에 그대로 남는다. finish-task의 사용자 인수 상태와 학교 제출 판정은 별도로 확인한다.
- 회귀군과 독립군을 합친 고정 목록의 ID는 출력과 정확히 일치해야 한다. 응답 실패도 출력에 남긴다. 독립군 실패 사례가 있으면 관련 조건을 부분 확인으로 표시해도 검사 종료 코드는 실패다.
