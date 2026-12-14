# 딸깍 아키텍처 검토 및 지속 검증

검토 기준은 master `94d1f6a`, 페어 Java `8b5bb8d`, 팀 Vue `43c67d8`, 작업 전 SUBIN `319e0ed`다. 팀 PROGRESS·DESIGN은 공개 모집부터 지원·선정·계약 협의까지 연결한 기록을 추가했다. `CHANGELOG.md`, `REQUIREMENTS.md` 포함 나머지 7개는 이전 blob이다. SUBIN은 팀 Java의 당사자 최신 선정요청 조회와 서비스 OpenAPI를 반영했다. 팀 Vue 변경은 해당 ref에서 대조한다. 폐쇄된 계약과 납품/검수 권한 기준은 Java DB에 있다.

```mermaid
flowchart LR
    Vue[Vue /team/] --> Client[공용 API client · session/CSRF]
    Client --> Security[Spring Security]
    Security --> Controller[REST Controller · DTO 검증]
    Controller --> Business[Service · 접근권한 · 상태 · 트랜잭션]
    Business --> Mapper[MyBatis Mapper]
    Mapper --> DB[MySQL · 리비전 · 실행 · 지급]
    Business --> Worker[Java Worker · 요청 정본]
    Worker --> FastAPI[내부 FastAPI v3 · token/hash]
    FastAPI --> Search[근거 검색·검증]
    FastAPI --> Provider[model_gateway · 로컬 HTTP Qwen]
    Provider --> FastAPI
    FastAPI --> Worker
    Worker --> Business
```

## 현재 Work A 통합

팀 Vue `43c67d8`은 기존 발표용 Vue에서 발전한 실제 서비스 코드다. 공통 조상 `735759b`부터의 Vue 변경만 Work A에 반영했다. `/team/`의 Router와 Pinia는 서버 세션·현재 회원·선택 프로젝트의 표시 상태를 유지한다. 공고 수정·취소·비밀번호 변경은 기존 Java API를 사용한다. `/demo/`, `/review/`, `/sample/`은 별도 시연 경로다. 직접 예약·계약·검수 결정을 AI가 맡지 않는다. 아래 검토표의 이전 SHA 비교는 이력이다. 현재 세션과 Work B 경계는 `AI_WORK_HANDOFF.md`를 본다.

## 실제 연결과 유지할 책임

| 구간 | 실제 위치와 적용 | 유지·검증 |
| --- | --- | --- |
| Java 환경과 계층 | `project/backend-java/pom.xml` 및 업무 패키지 `auth`, `profile`, `draft`, `posting`, `consultation`, `matching`, `review`, `agreement`, `workspace`. 정산은 `agreement/Settlement*`. Spring Boot, Tomcat, MyBatis annotation SQL, 생성자 DI, Bean Validation과 Record DTO. | `BootstrapSecurity`의 세션/CSRF, `ApiExceptionHandler` 오류 응답, `IdempotentCommands` 요청 키와 atomic write 보존. JWT는 PDF p.3의 선택 기술. |
| Java 계층 수정 | `DatabaseEnvironmentController`의 직접 JDBC가 발견됐다. `DatabaseHealthService`는 버전 판정과 오류 상태, `DatabaseProbeMapper`는 읽기 SQL, Controller는 `/api/v1/health` 응답을 담당한다. | 버전 업데이트, fallback, 장애를 JUnit에서 확인. `MySqlFixtureIntegrationTest`의 별도 고정 원본 데이터/버전 시험은 기존 조건 그대로 둔다. |
| Java 도메인 | `PostingController`→`PostingService`→`PostingMapper`. `ContractDraftController`→`ContractDraftService`→`ReviewAccess` 및 `ContractDraftMapper`. `ChangeWorker`·`ReviewGuideWorker`→AI client→검증→조건부 저장. | 최신 선정 요청의 신청인/공고주/타인 HTTP 시험. 서버가 JSON과 권한, 계약·검수 최신 기준을 재검사. |
| Vue 레이아웃·상태 | Vite 다중 엔트리. SUBIN `/team/`은 `TeamChange`와 `ReviewPanel`, 팀 `43c67d8`은 Vue Router hash/TeamShell, 세션 전환, TeamIntake·Recruitment·InitialContract. `change-api.ts`는 same-origin fetch, `/csrf` 및 쓰기 키. | 팀·SUBIN Pinia의 의존성·등록·store 선언 모두 미확인. 학교 구조 항목으로 남긴다. 팀 셸의 세션/사용자와 공유 프로젝트 선택을 store 후보로 하고 지역 입력은 SFC에 둔다. |
| 도메인·검수 DB | `01_schema_mysql84.sql` + `03~09`의 64개 테이블. 계약/납품 버전, 검수 차수, `workspace_members`, `ai_runs`, 지급/수령의 키·소유 관계·제약을 유지. | 유일성·FK·immutability trigger, SELECT/JOIN/동시성 시험. 이전 ERD는 62개다. 조회 실행 계획 및 운영 데이터 성능은 별도 실측. |
| FastAPI·모델 | `app/main.py`/`change_v3.py`는 내부 HTTP와 Pydantic v3, `model_gateway.py`는 공용 local HTTP provider, `review_v3.py`는 검수 근거. 검색/문서 조건의 승인된 일부 도우미는 `ai-preview`에서 재사용 중. | 시연 의존과 재사용 모듈 이동 후보를 기준선에 개별 기록. 업무 DB 드라이버·SQL 쓰기와 /team/ mock import는 차단. 모델 실패 시 수동 Java 흐름 유지. |
| 실행·테스트 | Java 21, Maven 3.10.2, Python 3.13, Vue 3/TypeScript/Node/pnpm, MySQL 8.4, Chrome, 로컬 Qwen. JUnit, pytest, vue-tsc/Vite, Playwright. | 외부 OAuth는 서버 코드 및 합성 시험까지만 확인. 실제 코드와 다른 IDE 사용·운영 배포·보안 완전성은 별도 검증. |

### 기술·학습 적용

- Java Record·Generic `ApiResponse<T>`로 경계 형식을 통일하고, Collection과 조건 비교를 계약 요구·근거 ID 검증에 사용한다. `IdempotentCommands`의 해시/재실행과 Worker의 버전·동의 경쟁 시험으로 트랜잭션과 동시성을 검증한다. Java 예외 변환은 HTTP 상태를 일정하게 유지한다. I/O는 대규모 도메인 원문보다 서비스 HTTP·JSON 경계와 검증 도구에 적용돼 있다.
- Spring IoC/DI, MVC·REST, 보안 필터, `@Transactional`과 HTTP·DB 시험을 사용한다. 트랜잭션 AOP의 런타임 동작을 테스트로 확인한다. 상속·인터페이스·SOLID를 판정하는 정적 점수는 부여하지 않는다. 서비스/DTO 방향, 생성자 주입, 예외 책임과 큰 파일을 코드 리뷰 대상으로 둔다.
- Vue SFC, Props/Emit, `ref/computed`, TypeScript DTO와 공용 API 모듈이 실제 경계다. 팀 Router 기준을 확인한 뒤 Pinia를 결합할 범위를 정한다. `Axios`는 현재 fetch로 대체된다. 비밀 토큰을 store와 브라우저 영속 저장소에 넣지 않는다.
- MySQL은 FK·유일키·버전·상태 이력과 트랜잭션으로 중복·정합성을 제한한다. InnoDB/MVCC는 저장 엔진 기능이며 업무 수준의 일관성은 실측한 잠금/트랜잭션과 상태 가드로 판단한다.
- AI는 검색과 구조화 JSON 검증이 있는 실제 Qwen API를 사용한다. Spring AI, JWT, 임베딩 및 Redis는 현재 경계에 추가할 필요성이 확인되지 않았다. 룩업·정규화·후보 비교에 현재 검색과 검증을 재사용한다. `CONSULT`, `RECOMMEND`, `COMPARE`의 모의·독립 검증과 실제 CHANGE/REVIEW_GUIDE를 구분한다.

### 자료 및 외부 호출

공개 조달/나라장터 API는 자료 수집 이력이다. 서비스 실행은 FastAPI와 로컬 Qwen을 호출한다. 운영 외부 LLM 및 실제 카카오/네이버 계정은 별도 승인 및 시험 대상으로 남긴다. PDF p.6·8~9의 F1310은 특정 외부 벤더를 지정하지 않는다. p.3 서버 외부 API 구조에 대한 서비스 인수는 별도 확인한다. 날씨와 게시판/댓글은 선택 예시다.

데이터는 `fixture_synthetic.sql`의 합성 초기화, `ai-preview/data/corpus`의 근거와 `ai-preview/data/evaluation`의 평가/정답으로 분리한다. 최종 패키지는 합성 생성과 재현 경로를 설명한 승인 표본만 후보로 삼는다. 공개 원문·AI Hub·페어 자료·실제 개인정보·평가 정답은 출처, 권리, 용도를 확인한 뒤 제출 가능 여부를 판단한다. 합성 평가는 운영 정확도로 일반화하지 않는다. 공식 PDF 원본은 로컬 승인 경로에서 읽고 파일 지문·페이지·자체 요약만 관리한다.

## Fitness와 제출 준비도 실행

```powershell
.\harness.ps1 run-tests --profile architecture
.\harness.ps1 run-tests --profile compliance
.\harness.ps1 run-tests --profile compliance --mode submission
.\harness.ps1 run-tests --profile full --browser
```

`architecture-rules.json`은 12개 규칙의 실제 검사 또는 사람 확인 범위를 정의한다. `architecture-baseline.json`의 기존 발견은 이유와 위치로 고정한다. critical은 항상 차단, 신규 boundary는 차단, 파일 크기는 검토 후보로 관리한다. `finish-task`는 선택한 현재 SHA 시험과 두 검사의 개발 기준을 대조하고, `safe-push --apply`가 현재 HEAD의 두 검사를 다시 확인한다. 20개 그룹의 full에는 기존 18개와 Architecture·Compliance 개발 검사가 포함된다.

`ssafy-compliance.json`은 공식 F1301~F1310, NF1301~NF1304, 실제 기술과 p.10~11 제출 산출물 14개를 내부 FR/AC·코드·API·DDL·시험으로 연결한다. 현재 HEAD의 실제 모델·Chrome 증거가 있을 때 F1310을 PASS로 보고한다. 개발 모드는 매핑 일관성과 경계를 검사한다. 제출 모드는 공식 필수 기능, 기술 및 제출물의 미완료 항목을 세어 미완료 상태를 반환한다. 제출 ZIP 생성과 학교 제출은 최종 승인 후 별도다.

### 기존 기술 부채 처리

- `SocialSignupService`가 Controller의 가입 record를 참조한다. 계약값·테스트를 유지하고 별도 DTO로 옮길지 Java 담당과 합의한다.
- auth↔workspace, matching↔review는 기존 양방향 참조다. 권한 공유 및 지원/협의 상태를 인터페이스/조회 값으로 나눌 수 있는지를 먼저 검토한다.
- `ai-preview`의 공용 검색/근거 함수 import 6건은 실제 기능이 사용한다. 같은 테스트로 보호하며 공용 모듈 위치를 점진적으로 정한다. 배포에서 합성 화면 상태를 사용하거나 AI에 업무 상태 확정을 위임할 수 없다.
- `EnvironmentController`의 HTTP는 `dev` 프로필의 고정 loopback 진단이다. 사용자가 준 URL을 실행하지 않는 기존 JUnit을 유지하며 transport 이동은 별도 기술 부채다.
- 긴 Java 클래스/줄 11개는 API 동작과 저장 규칙을 바꾸지 않는 단위로 추후 분리 후보로 관리한다. 소스 탐지는 분기 복잡도, 실제 JVM reflection, SQL 쿼리 플랜, 모든 JS alias를 증명하지 않는다.
