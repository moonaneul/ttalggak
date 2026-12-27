# 통합 후보 설치와 데이터 분리

격리 MySQL 8.4 빈 스키마에서 DB/01, 03~10 순으로 실행하고 required_skills.sql을 적용한다. 12개 기술은 코드 중복 시 기존 이름을 보존한다. 02는 별도 회귀 전용이다. 제출 A09도 동일 구조로 사용한다. 신규 서비스는 회원 0명으로 시작한다.

- 시연 전용 demo_optional.sql은 별도 빈 테스트 환경에서 한 번만 실행한다. 100개 합성 프로필과 391개 경험이다. 이 계정에는 로그인 비밀번호가 없다. 신청·계약은 별도 UI 계정에서 수행한다. 포트폴리오 링크는 합성 예시다.
- 기존 A10 fixture_synthetic.sql은 독립된 다른 시점의 예시다. 회원 2명, 개발자 프로필과 경험 0, 공고·지원서·작업공간·계약 각 1, 납품과 검수 각 2, 지급 기록 1, 문서 0이다. 개발용 고정 22인 시험과 섞지 않는다.
- API에 정답을 입력하지 않는다. 검색 규모용 반복 문장은 평가·시연에서 분리한다.

Windows에서는 project/.env.example을 참고해 DB·저장소·임시 내부 토큰을 별도 설정한다. DDALKKAK_HANDOFF_DIR은 운영자가 승인한 공용 임대 디렉터리, SSAFY_AI_RUNTIME_DIR은 검증된 모델 설치 디렉터리다. 소유자가 model.lease 사용 중이 아닌지 확인하고 기존 정책과 잠금을 보존하면서 MODEL_LEASE.json participants에 해당 저장소 루트 하나만 등록해야 한다. scripts/check_runtime.py로 설치와 임대를 먼저 확인한다. 등록되지 않은 복사본을 임의로 실행하지 않는다. 가중치와 실행 바이너리, 실계정 비밀은 배포하지 않는다.

실행은 project에서 scripts/start_local_ai.py --repository <저장소루트> --runtime <설치경로> --backend vulkan --device Vulkan1 옵션을 사용한다. llama.cpp b12925와 Qwen3-4B-Instruct-2507-Q4_K_M.gguf를 검증했다. CPU는 --backend cpu로 분리하며 속도는 미검증이다. Mac은 Windows 잠금 방식과 호환되지 않는다. 별도 승인된 런타임이 없으면 수동 작성 경로로 진행한다. Java db 프로필의 AI_BASE_URL과 FastAPI 포트, Vue의 DL_JAVA_ORIGIN을 맞춘다. API가 세션·참여자·현재 동의와 리비전을 최종 확인한다.
