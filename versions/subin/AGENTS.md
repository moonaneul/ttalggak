# 딸깍 공동 개발

## 사용자 인수 기준과 회귀 방지 · 2026-12-18

2026-12-18 사용자 승인에 따라 팀 프로젝트의 확정 근거 문서와 검수 증빙은 해당 거래 당사자에게만 기존 권한 범위에서 제공한다. 일반 공유 해제나 회원 탈퇴로 삭제하지 않는다. 탈퇴한 계정은 접속할 수 없다. 확정 전 공유 회수와 확정이 동시에 일어난 경우에도 회수한 자료를 되살리지 않는다. 과거 거래의 공유 권한으로 다른 거래의 확정 자료를 볼 수 없어야 한다. 외부 링크는 기록을 보존하며 연결 대상의 존속을 보장하지 않는다. AI 활용 동의는 별도로 확인한다. 상용 환경의 보존 기간과 삭제 절차는 별도 검토 대상이다.

이 절차는 공통 개발 검사에 추가한다. 개발용 테스트와 제품 인수 판정을 분리한다. 실패한 조건을 구현 완료로 게시하지 않는다.

1. 수정 전 요구사항 ID, 원문, 역할, 시작 자료, 사용자 행동, 화면·응답·재조회·상대 화면에서 유지할 사실과 즉시 거절할 반례를 기록한다. 실패한 입력과 최초 결과를 보존하고 수정 뒤 같은 조건으로 다시 실행한다. 기존 테스트가 잘못된 동작을 정답으로 두었다면 근거·권한 검사와 의미 검사를 분리해 양쪽을 남긴다.
2. 승인된 52개 요구, 104개 수용 조건의 ID와 원문을 기준으로 삼는다. 모의 HTTP, 컴포넌트, Java·MySQL, 실모델, 실제 Chrome, 별도 기기, 실제 사용자와 운영 증거를 구분한다. 한 조건의 모든 필수 단계와 거부·경계 사례가 확인돼야 충족이다. 실행 실패·불충분·차단·미실행도 분모에 포함한다. 신수빈의 2026-12-20 결정에 따라 수용 조건과 새 독립 상담 실모델 시험이 각각 95% 이상이어야 한다. 수용 조건 104개 중 99개, 독립 상담 40건이면 38건 이상이다. 두 비율을 합산하거나 반올림하지 않는다. 새 시험에서는 여러 역할과 후속 답변, 조건을 한 가지씩 뒤집은 사례를 평가 전에 고정한다. 추론을 거친 결과가 원문 근거·행위자·조건·동작·결과·완결된 문장·질문까지 모두 충족한 경우만 실모델 분자에 포함한다. 규칙만 사용한 응답, 부분 충족, 오류와 미실행은 전체 분모에 둔다. 수정에 쓴 입력은 회귀용으로만 남기고 새 시험으로 다시 평가한다. 자동 검사와 독립 AI 판독은 실제 사용자 평가와 구분한다. 이 비율은 이번 개선 목표이며 보안·의도 반전·무단 확정·손실이나 필수 제출 조건을 면제하지 않는다.
3. 초보 의뢰인, 세부 규칙을 제시하는 운영자, 비회원, 지원 개발자, 경쟁자, 제약이 있는 당사자와 관리자를 구분한다. 기능마다 관련 역할로 같은 뜻의 다른 표현, 한 조건만 바꾼 반대 사례, 모호·복합·부정·정정·장문을 시험한다. 개발용과 독립 검사용 입력을 실행 전에 분리한다. 독립 입력을 보고 수정하면 그 입력은 회귀용으로 전환하고 새 표현을 봉인한다. 특정 업종·검사 문장·번호로 결과를 꾸며내지 않는다. 가상 역할 시험을 실제 사용자 조사로 표현하지 않는다.
4. 상담의 원문 인용, 기능명, 행위자·입력·동작·결과를 담은 본문, 근거를 따로 확인한다. 구어체 부탁을 두 칸에 복사하거나 필수·제외·미정·기한·비용을 뒤집거나 다시 묻지 않는다. 짧은 명사형 이름은 허용한다. 질문은 완결된 한국어와 이해 가능한 다음 행동을 확인한다. 물음표만 붙인 조각, 닫히지 않은 인용, 빈 답변란을 거절한다. 복구가 불확실하면 명시적으로 다시 묻거나 수동 입력을 안내한다.
5. 파일명, 요청 접수 또는 HTTP 성공만으로 완료 처리하지 않는다. 실제 처리 종료, 다시 읽은 저장값과 변경 권한을 확인한다. 오류 코드는 API에서, 이해할 수 있는 안내와 복구 행동은 실제 화면에서 따로 검증한다. 화면은 좁은 폭과 데스크톱 양쪽에서 확인하고 숨겨진 상세와 실제 잘림을 구분한다. 차단되면 실패와 원인을 보존하고 후속 단계만 독립 진단한다.
6. 동일 코드·모델·시험 입력·분류 근거·관찰 자료와 시각을 묶어 남긴다. 누락되거나 이전 버전인 자료, 주장만 있는 통과, 같은 근거의 부당한 중복은 인수하지 않는다. 전체 회귀와 별도의 인수 검사, 제출 요건을 각각 확인한다. 목표 미달과 남은 선행 조건은 조건별로 공개한다. 시연 DB, 인증 정보, 사용자 입력 원문은 공유 기록에 넣지 않는다.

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
