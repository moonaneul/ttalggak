# 딸깍 로컬 서비스 API 차이 두 건

`service.patch.json`은 팀의 서비스 OpenAPI 3.1.1 문서를 읽은 후 메모리에서 두 항목을 추가하는 RFC 6902 패치다. 팀 명세의 승인 상태와 Java–AI v3 계약을 그대로 유지한다.

- 일반 회원의 `GET /api/v1/developer-profile-versions?ids=17,23`은 양의 회원 번호 1~6개를 쉼표로 받는다. 로그인한 일반 회원은 조회할 수 있고 관리자는 거절된다. 활성 일반 회원 중 프로필 공개와 추천에 동의했고 제한이 없는 대상의 `memberId` 문자열과 `rowVersion` 정수만 반환한다. 결과가 비면 기존 공개 정보를 재사용하지 않는다.
- `DeliveryCorrectionView.correctionId`는 재납품 수정 기록의 양의 정수 식별자를 문자열로 표현한다. 현재 Java는 이 값을 반환하며 Vue는 실제 수정 기록과 검수 근거를 연결한다. 이전 응답도 읽을 수 있도록 선택 속성으로 두고, 값이 없을 때 다른 식별자로 대체하지 않는다.

## 검사 방법

통합 저장소 루트에서 다음 명령을 실행한다. 패키지를 별도 폴더에 보관 중이면 스크립트 경로를 바꾸고 `--project`로 통합본의 `project` 폴더를 지정한다.

```powershell
python -B -X utf8 project/scripts/check_local_api.py --project project
```

표준 라이브러리로 패치 경로, Java·MyBatis 공개 조건, 응답 타입, Vue 호출과 근거 연결, 합성 입력 및 응답 27건을 확인한다. `openapi-spec-validator`가 설치된 환경에서 `--full-schema` 옵션을 추가하면 합친 명세 전체를 검사한다. HTTP 실행 검증은 별도 Java 통합 시험에서 진행한다.

원본의 동일 경로에 항목이 이미 있으면 검사를 중단한다. 팀이 명세를 갱신했을 때 패치를 다시 대조한다. 기존 `check_design_v3.py`는 계속 팀 명세 원본을 읽는다.
