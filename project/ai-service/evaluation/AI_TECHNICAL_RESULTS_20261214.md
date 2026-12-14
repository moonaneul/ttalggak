# 딸깍 AI 기술 평가와 재현 방법

## 시스템 경계

Java는 DB에서 사용자·프로젝트·동의 및 업무 상태를 확인하고, 현재 업무 리비전과 요청에 허용된 근거를 v3 JSON으로 묶는다. FastAPI의 `POST /internal/v3/analyses`는 작업 유형별 모듈에서 제안과 근거를 생성한다. 허용 ID, 리비전과 원문 인용을 검사해 결과를 반환하고, Java가 응답 타입·스코프·문서 버전을 다시 검사한다. 사용자가 계약 변경, 개발자 선택, 검수 결과를 확정한다. 이번 패키지의 공유 기술 계약은 `java-ai-handoff-v3.0.0`이다.

| 기능 | 사용자 문제와 Java 입력 | FastAPI 분석과 검증 | 확인 결과와 한계 |
| --- | --- | --- | --- |
| CONSULT | 여러 차례의 의뢰 상담을 거치며 최신 응답, 초안 버전, 확정·제외 기능, 예산·완료일을 같이 유지해야 한다. Java가 초안과 답변을 현재 버전으로 한정해 보낸다. | 원문 해시·오프셋 및 질문별 최신 답변을 확인한다. Qwen이 영향받는 기능·조건과 확인 질문을 제안한다. 정형 출력에서 현재 스냅샷의 근거 참조와 항목 ID를 제한하고 서버가 원문·확정 조건을 다시 확인한다. | 같은 스키마 예열로 짧은 요청을 반복 시험했다. 무거운 상담의 22초 초과는 일부 실행에 남았고, Mac 긴 입력의 실제 전송 자료는 확보하지 못했다. |
| RECOMMEND | 공고와 관련 있는 개발자를 찾되 비슷한 기술을 사용했다는 이유로 직접 경험이라고 오해할 수 있다. Java가 공개·AI 추천 동의를 충족하는 후보 및 경험 자료를 전달한다. | 한국어를 정규화해 BM25로 검색한 뒤 Qwen이 요구사항별 관련성과 근거를 분류한다. 이번 변경은 직접 근거가 있는 후보를 기준으로, 같은 구현 대상을 설명하는 문구가 연속된 경험 한 건을 제한적으로 보충한다. 원문, 후보 ID와 근거 소유 관계를 검증하며 확인되지 않은 기능은 별도로 기록한다. | 이전 홀드아웃과 새 합성 홀드아웃에서 무관 후보 0건을 유지했다. 새 홀드아웃은 8건이며 운영 추천 정확도를 추정할 수 없다. |
| COMPARE | 제안마다 기능·시점·권한·조건이 달라서 단순 유사도로는 차이를 설명하기 어렵다. Java가 현재 공고와 제출 제안서 리비전 및 허용 출처를 결정한다. | 후보별 근거를 분리해 명시 제외, 미기재, 조건 충돌을 판별한다. 계약의 기존 허용 상태를 사용하고, 원문과 제안 리비전을 검사한다. | 이번에는 기존 경계를 유지하며 회귀했다. 이전 개발셋에서 프린터 표현 사례 1건이 기대 라벨과 달랐다. |
| CHANGE | 계약에 이미 포함된 기능의 오류 수정과 계약 범위 변경을 구분한다. Java가 현재 확정 계약 조항과 요청, 조항별 근거를 묶어 보낸다. | 매체·수량·조건·전제를 구분해 판정한다. 단일 확정 화면 조항의 직접 일치만 근거로 확정 범위의 수정 후보를 만들고, 복합 조건·부분 일치·전제 누락은 확인 대상으로 보낸다. 다른 경우 기존 근거 검색과 모델 판정을 사용한다. | Mac Ollama 기록에서는 메뉴·가격 표시 사례가 UNCLEAR와 빈 근거를 반환했다. 재구성 JSON에서는 Windows Qwen3 두 모델이 범위 내 수정과 동일 출처를 반환했다. Mac 원본 JSON과 정확한 생성 옵션은 확보하지 못했다. |
| REVIEW_GUIDE | 비전공 의뢰인이 현재 납품본과 합의한 기준을 보고 직접 검수할 수 있어야 한다. Java가 확정 계약, 납품 리비전 및 차수를 보낸다. | 허용된 근거로 사용자의 실제 화면 조작과 기대 결과를 만든다. 코드·설정의 존재만으로 정상 구동을 판정할 수 없다. 자동화 시험은 NOT_EXECUTED와 NOT_DECIDED가 유지되는지 검사한다. | 기존 8개 합성 사례를 다시 검증했다. 역할·시간·수량 확인과 증빙 제출을 포함한 시험지를 보완했다. 비전공 참가자 시험은 미실행이다. |

후보 경험과 제안서는 허용된 요청 내부에서만 사용한다. 실제 문서의 접근과 모델 전송 여부는 Java에서 결정한다. 등록된 로컬 Qwen GGUF를 llama.cpp Vulkan에서 호출했다. 분석 결과에는 검색 결과, 원문 검증, 상태 매핑, 실패 응답을 각각 기록했다. 이번 시험은 임베딩·벡터 검색·파인튜닝·운영 사용자 평가를 포함하지 않는다.

## 재현

이미 등록된 Work A/B 실행 환경에서 공용 `MODEL_LEASE.json`의 활성 상태 및 동일한 `handoff_dir`를 확인한다. 아래 명령은 승인된 Work B 작업 디렉터리에서 실행한다. 긴 상담의 실험을 재현할 때는 `06c59ca`를 사용한다. 이 변경은 배포용 적용 순서에서 제외했다. Python 환경·실행 파일·GGUF 경로는 기존 `.harness/local.json`과 공용 경로를 사용한다. 다른 Work의 임대가 잡혀 있으면 현재 실행을 끝내거나 임대를 획득하도록 기다린다.

```powershell
$cfg = Get-Content -Raw -Encoding UTF8 .harness/local.json | ConvertFrom-Json
$env:DDALKKAK_HANDOFF_DIR = $cfg.handoff_dir
$env:SSAFY_AI_RUNTIME_DIR = $cfg.runtime
$env:AI_LOCAL_MODEL_TIMEOUT_SECONDS = '22'
$env:PYTHONPATH = (Resolve-Path project/scripts).Path

& $cfg.python -B project/scripts/evaluate_cross_model.py --prepare --full `
    --recommend project/ai-service/evaluation/recommend-cross-holdout.jsonl `
    --report five-routes.json
& $cfg.python -B project/scripts/evaluate_cross_model.py --prepare `
    --of-interest long-known-five --of-interest long-conflict --of-interest long-ambiguous `
    --report consult-long.json
& $cfg.python -B project/scripts/measure_consult_stability.py --out . `
    --mode cold --mode schema --repeat 2 --first-only
& $cfg.python -B project/scripts/evaluate_cross_model.py --generic-warm --baseline-display `
    --of-interest peer-semantic-replay --of-interest partial `
    --of-interest conditional --report change-4b.json
```

CHANGE 동일 입력 비교는 실제 사례 목록의 case ID로 `--of-interest`를 조정한다. `--baseline-display`는 이번에 추가된 표시 조항 규칙 없이 모델의 분류와 원문 참조를 기록한다. 로컬 Qwen3 1.7B 재현에는 기존 파일을 `--model-file <로컬 GGUF>`로 지정한다. Mac qwen2.5:3b 재현에는 승인된 원본 v3 요청, Ollama·모델 체크섬 또는 태그의 정확한 해석, 생성 옵션과 원본 응답이 필요하다.

RECOMMEND의 기존 42건 실험은 후보 원문, 검색 결과, 모델 판정을 고정하고 좁은 근거 보강 기준의 A/B를 계산했다. `project/scripts/evaluate_recommend_density.py --help`로 기존 평가 3종과 새 홀드아웃 입력 옵션을 확인한다. 과거 결과를 재계산할 때는 `f3ee221` 스냅샷의 추천 모듈과 당시의 입력을 사용한다. 새 코드의 실제 결과는 `evaluate_cross_model.py --recommend <JSONL>`로 별도 재실행한다. 정답 표식은 추론 payload와 검색 corpus에 들어가지 않는다. Precision@3은 케이스당 3개 자리 기준이며 추천을 반환하지 않은 자리는 정답으로 더하지 않는다. Recall@3은 평가셋에서 관련으로 표시된 후보 전체를 분모로 쓴다.

`verified-metrics.json`은 합성 라벨 기준 의미 품질 및 구간별 응답 시간을, `java-validation.json`은 Java 검증기로 실제 FastAPI 응답을 파싱한 결과를 기록한다. HTTP 504를 Java가 계약에 맞게 파싱한 경우는 Java 검증기 수용으로만 센다. 집계의 상위 P95는 작은 표본에서 선형 보간한 값으로, 운영 타임아웃 확률을 추정하는 자료로 사용하지 않는다. 실제 사용자 평가는 별도 시험지의 관찰표에 기록한다.

