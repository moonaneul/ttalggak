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

## 검토 번들 복원과 통합 검증 | 2026-12-10

검토 문서 `de86d22`와 수빈 작업 `735759b`를 `integration/review-20261210`에서 병합했다. Java 기준 `a61712e`는 수빈 브랜치의 조상 커밋이다. 통합 커밋의 두 부모를 통해 문서와 양측 구현 이력을 조회할 수 있다.

| 검증 | 통합본 결과 |
| --- | --- |
| Java 21과 Maven 오프라인 테스트 | 296건 중 8건 통과, 288건 조건부 건너뜀, 실패 0건 |
| Java와 Python의 v3 규격 검사 | 5개 작업의 Java DTO 요청·응답 왕복 검사 및 Python 8건 통과. Maven 캐시의 소스 JAR를 컴파일에 포함하던 자동 탐색 문제를 수정했다. |
| FastAPI 테스트 | 34건 중 32건 통과. 2건은 모의 HTTP 서버의 루프백 소켓을 열 때 환경이 차단했다. |
| Vue 빌드와 종단 간 검증 | pnpm과 의존성을 받을 npm 레지스트리에 접근할 수 없어 빌드를 보류했다. 격리 MySQL, `/team/` 브라우저, 실제 모델 검증은 루프백 실행이 허용되는 환경에서 진행한다. |
| 개인 브랜치와 GitLab | 본 클론의 `.git`에 쓰기 권한이 없어 별도 작업 사본에 검토·Java 브랜치를 복원했다. GitLab 주소의 DNS 조회가 실패해 원격 반영을 보류했다. |

다음 인수 검증은 `/team/`에서 로그인과 프로젝트 조회 후, 합성 데이터로 `CHANGE`와 `REVIEW_GUIDE`를 각각 접수해 현행 계약 및 대상 납품본의 근거를 확인하는 것이다. 계약 36개와 회원 12개의 원문 추적도 계속 대기 중이다.
