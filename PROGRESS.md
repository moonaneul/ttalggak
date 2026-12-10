# 진행 현황 | 2026-12-10

| 영역 | 설계 | 구현 | 팀 통합 및 테스트 |
| --- | --- | --- | --- |
| 회원, 프로필, 내 작업 | 제출 설계와 최근 방향 대조, 12개 승인 원문 추적 대기 | Java 컨트롤러와 프로젝트별 접근 정책 확인 | 기본 Java 테스트 실행. 격리 DB 통합 테스트는 환경 제약으로 대기 |
| 공고, 지원, 초대, 최초 계약 | 제출 설계와 코드 경로 추적 | 기존 Java 기능 이력이 개인 후보 브랜치에 포함 | 기존 테스트 존재. 재실행 시 외부 사용자와 프로젝트 권한을 확인 |
| 변경, 검수, 정산 | 버전과 검수·지급 흐름 추적 | Java에 현재 계약 비교, 검수, 수령 확인·완료 처리 구현 | 페어 브랜치의 변경·검수 실연동 기록 확인. 이 작업에서 UI·실모델 재실행은 대기 |
| 후기, 거래 운영, 개인정보 | 제안, 승인 원문 확인 또는 운영 합의 대기 | 이번 변경에서 추가 구현 없음 | 미실행 |

## 저장소 기준과 누락 점검

| 참조 | 끝 커밋 또는 역할 |
| --- | --- |
| 수집 당시 원격 기본 브랜치 `master` | `90de42c`, 제출 PDF와 README |
| 최초 Java 기반 커밋 | `d72ad54`, 별도 브랜치 이름 없이 후속 기능에 상속 |
| `feature/java-04b-ai-matching-applications` | `a85fabd` |
| `feature/java-05a-proposal-review-clarifications` | `7866a43` |
| `feature/java-05b-selected-conditions-contract-draft` | `647a5a1` |
| `feature/java-06-agreement-consent-confirmation` | `f1e139e` |
| `feature/java-07-change-request-agreement` | `e3bd1e0` |
| `feature/java-08-delivery-review` | `6dae49c` |
| `feature/java-09-settlement-completion` | `395688c` |
| `feature/java-10-backend-integration` | `7d9b936`, 같은 제목의 `12ec8e7`도 부모 커밋으로 포함 |
| `feature/java-11-recruitment-lifecycle` | `395b8bb` |
| `feature/java-12-direct-draft-invitation` | `3e1f523` |
| `feature/java-13-direct-project-integration` | `1c72cbd` |
| `feature/java-14-project-dashboard`, 개인 후보 `feature/haneul-java` | `a61712e`, 위 기능 11개 모두 도달 가능 |
| 수빈 `feature/subin-ai-vue` | `735759b`, Java 기준 `a61712e` 이후 Vue·AI 연동 |

지정 클론과 문서 폴더 안의 이전 작업 사본 브랜치를 대조했다. 비교한 로컬 Java, Python AI 서비스, 계약 규격 파일에 개인 후보 브랜치와 다른 바이트가 없었다. 문서 폴더에 추가로 있는 패키징·자료 생성 도구는 별도 로컬 자산으로 범위를 검토했다. 지정 클론의 요구사항·화면 PDF 두 건은 Git의 기존 NFD 경로와 동일한 내용의 NFC 경로가 미추적으로 표시된 상태다.

## 검증과 제약

- Java 21, Maven 오프라인 테스트 `a61712e`. 290건 중 8건 통과, 282건 조건부 건너뜀, 실패 0건.
- FastAPI 계약 테스트는 하늘 브랜치에서 11건 통과했다. 수빈 브랜치는 34건 중 32건 통과했다. 나머지 두 건은 모의 HTTP 서버를 열 때 루프백 바인딩이 차단되어 실패했다.
- 격리 MySQL 테스트 실행을 시도했다. 실행 환경이 루프백 바인딩을 거부해 DB 시작 전 중단되었으며 사용자 DB는 사용하지 않았다.
- 지정 클론 경로에는 현재 쓰기 권한이 없어 작업 사본에서 진행했다. 원격 조회 시 `lab.ssafy.com` DNS 해석에 실패해 원격 최신 SHA와 기본 브랜치 반영은 확인할 수 없었다.
- `ttalkkak-v2.4.1-main-docs.zip` v1의 파일 메타데이터는 확인했다. ZIP 내용 전달이 실패했고 결정 대화는 48개 원문을 포함하지 않았다. 승인 원문과 번호별 추적이 확보되면 검토본을 최종화한다.

## 원격 브랜치와 통합 검증 | 2026-12-10

| 브랜치 | 기준과 용도 |
| --- | --- |
| `master` | 공통 설계와 운영 문서를 갱신하는 기본 브랜치 |
| `feature/haneul-java` | Java 담당 작업 브랜치. `a61712e`에서 시작하며 기존 `feature/java-*` 11개 브랜치의 끝 커밋을 모두 포함한다. |
| `feature/subin-ai-vue` | 수빈의 Vue·AI 담당 브랜치. 수집본 `735759b`는 Java 기준 `a61712e`를 포함한다. |
| `integration/review-20261210` | 통합 검증 커밋 `39c0c71`을 GitLab에 올리고 같은 SHA가 조회되는 것을 확인했다. 검증 재현 시 이 브랜치를 참조한다. |

통합본에서 Java 테스트 8건이 통과했고 288건은 실행 조건에 따라 건너뛰었다. Java·Python의 v3 계약은 5개 작업의 요청·응답 왕복과 Python 테스트 8건을 통과했다. FastAPI 테스트 32건은 통과했고 나머지 2건은 테스트 서버의 루프백 연결을 열 권한이 없어 중단됐다. Vue 빌드, 격리 MySQL, 실제 모델을 연결한 화면 검증은 대기 중이다.

## 이번 검토에서 정리한 내용

- GitLab에서 공통 문서 `e3f0d53`이 `master`, Java 기준 `a61712e`가 `feature/haneul-java`에 올라간 것을 확인했다.
- 검증 브랜치에서 발견한 v3 규격 검사 오류 수정을 Java 작업 브랜치에 옮겼다. 소스 JAR가 섞인 Maven 캐시에서도 Java DTO 요청·응답 5종과 Python 테스트 8건이 통과했다. Vue 실행 안내는 [AI 연동 기준](AI.md#vue에서-팀-연동-확인)에 정리했다.
- [이번 시연 기준](DESIGN.md#이번-시연에-적용할-기준)과 [하늘 작업 순서](PLAN.md#하늘-작업-순서)를 갱신했다. v2.4.1 ZIP은 전송에 필요한 주소 확인 단계에서 실패했다. 번호별 원문 대조와 공개 운영 결정은 대기 중이다.

## 카카오와 네이버 첫 가입

- Java 브랜치에 OAuth 인증과 비밀번호 없는 첫 가입을 추가했다. 첫 가입 시 현재 약관 동의를 저장하고, 기존 소셜 회원은 동일한 딸깍 세션으로 로그인한다.
- 팀 통합 브랜치의 `/team/`에 활성 제공자 버튼, 최초 가입 화면, 닉네임과 동의 입력을 추가했다. Vue 빌드와 타입 검사가 통과했다.
- Java 가입 테스트에서 회원·소셜 식별자·동의 연결, 미동의 거절, 중복 가입 거절을 확인했다. 로컬 HTTP 검사에서 두 제공자 인증 주소, 잘못된 상태값 거절, CSRF 검사, 소셜 인증 없이 가입할 수 없는 상태를 확인했다.
- 실제 계정으로 가입과 재로그인을 확인하려면 [개발 환경 설정](project/backend-java/SOCIAL_SIGNUP.md)에 따라 v3 테스트 DB에 마이그레이션을 적용하고 제공자 앱과 콜백을 등록한다.
