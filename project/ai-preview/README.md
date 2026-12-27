# 딸깍 독립 AI 프리뷰

포함 범위는 한국어 근거 검색, 계약 변경 검토, 상담, 추천, 검수 안내, 문서 처리 코드와 합성 테스트입니다. 테스트 정답은 `data/evaluation/`에 있으며 검색에는 `data/corpus/`의 합성 근거만 사용합니다. 처리 결과는 사용자 검토 초안입니다.

Python 3.11 이상에서 `python -B verify_followup.py`와 `python -B run_ai.py guard`로 모델 없이 규칙, 근거, HTTP 프리뷰 경계를 검증할 수 있습니다. Windows의 기존 로컬 Qwen 환경을 사용할 경우 `SSAFY_AI_RUNTIME_DIR`에 런타임 폴더를 지정합니다. `python -B run_ai.py serve --backend cpu --model-profile balanced`로 로컬 전용 프리뷰를 실행할 수 있습니다. 런타임이 없다면 `install_runtime.py`와 `install_runtime.py --balanced`의 다운로드 정보를 검토한 뒤 별도 설치합니다. PDF·OCR 도구와 해당 모델 파일은 이 저장소에 포함되지 않습니다.

이 프리뷰는 `/preview/v1/drafts`의 작업별 입력을 받습니다. 팀 Java가 보내는 `/internal/v3/analyses` 요청은 `project/contracts/v3/`에 있습니다. 팀 `ai-service`가 v3 요청을 받고 프리뷰 처리 결과를 팀 응답 규격에 맞게 변환하는 작업이 필요합니다. AI 서비스는 계약, 권한, 확정 상태를 직접 변경하지 않습니다.
