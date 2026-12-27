"""Fixed-evidence and retrieval tests on 32 synthetic Korean contract cases."""
from argparse import ArgumentParser
from collections import Counter
import json
from math import ceil
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter

CASES = [
    ("통학", "하원 신청서의 운행 경로를 인쇄물에 표시한다.", "인쇄한 하원 신청서에 운행 경로가 빠져요.", "included", "IN_SCOPE"),
    ("통학", "보호자에게 하원 완료 메일 자동 발송은 제외한다.", "보호자 하원 완료 메일 자동 발송도 넣어 주세요.", "excluded", "CHANGE"),
    ("통학", "관리자가 차량 정비내역을 조회한다.", "보호자용 차량 수리비 결제 기능도 필요한가요?", "included", "UNCLEAR"),
    ("통학", "출발 4시간 전까지 신청자가 정류장을 수정할 수 있다.", "정류장을 수정하려고 했는데 안 됩니다.", "condition", "UNCLEAR"),
    ("재고", "접수 시 포장지의 제조일을 표시한다.", "접수하면 제조일이 화면에 보이지 않아요.", "included", "IN_SCOPE"),
    ("재고", "재고를 CSV로 다운로드하는 기능은 제외한다.", "재고 CSV 다운로드를 추가해 주세요.", "excluded", "CHANGE"),
    ("재고", "포장명세표에 제조일을 기록한다.", "포장명세표에 수거일이 표시되지 않아요.", "included", "UNCLEAR"),
    ("재고", "반출 금지 품목을 보고서에서 빨간 글씨로 표시한다.", "반출 금지 항목이 보고서에서 빨간색으로 안 나와요.", "included", "IN_SCOPE"),
    ("공구", "공구 대여증에 대여자 수를 표시한다.", "대여증에 동시 사용자 수가 표시되지 않아요.", "included", "UNCLEAR"),
    ("공구", "공구 접수는 한 목록당 6개까지만 등록한다.", "공구를 한 목록당 9개까지 등록하도록 변경해 주세요.", "condition", "CHANGE"),
    ("공구", "공구 반납 승인 후 내역에 승인 번호를 표시한다.", "공구 반납을 승인받았는데 내역에 승인 번호가 없어요.", "included", "IN_SCOPE"),
    ("공구", "관리 화면에서 수동 반납을 처리한다.", "고장 감지 센서를 연결해 주세요.", "included", "UNCLEAR"),
    ("인쇄", "전자서류 PDF에 고객번호를 표시한다.", "같은 서류를 종이로 출력하면 고객번호가 빠져요.", "included", "UNCLEAR"),
    ("인쇄", "인쇄한 발주서에 구매 담당자의 이름을 표기한다.", "종이 발주서에서 구매 담당자 이름이 안 보입니다.", "included", "IN_SCOPE"),
    ("인쇄", "출력 확인물을 외부 이메일로 자동 전송하는 기능은 제외한다.", "출력 확인물을 외부 이메일로 자동 전송해 주세요.", "excluded", "CHANGE"),
    ("인쇄", "화면에는 작성 담당자를 표시한다.", "PDF 출력물에 작성 담당자가 없습니다.", "included", "UNCLEAR"),
    ("시료", "회수 뒤 소속팀 상세에 회수 시각을 기록한다.", "회수 완료 후 소속팀 상세의 회수 시각이 비었어요.", "included", "IN_SCOPE"),
    ("시료", "검체 수거 예약의 문자 신청은 제외한다.", "검체 수거 예약을 문자로 신청하는 기능을 넣어 주세요.", "excluded", "CHANGE"),
    ("시료", "승인일을 검체 카드에 표시한다.", "검체 카드에 접수일이 표시되지 않아요.", "included", "UNCLEAR"),
    ("시료", "담당자 승인 후 검사소를 바꿀 수 있다.", "검사소를 수정할 수 없어요.", "condition", "UNCLEAR"),
    ("임대", "방문 2시간 전까지 예약자가 예약을 취소할 수 있다.", "방문 3시간 전인데 예약 취소가 안 돼요.", "condition", "IN_SCOPE"),
    ("임대", "방문 2시간 전까지 예약자가 예약을 취소할 수 있다.", "방문 30분 전에도 직접 취소할 수 있도록 바꿔 주세요.", "condition", "CHANGE"),
    ("임대", "수리팀 계정만 시설 예약 시간을 바꿀 수 있다.", "일반 회원 계정에는 예약 시간 변경 버튼이 없어요.", "condition", "UNCLEAR"),
    ("임대", "예약 확인 화면에 보증금 안내를 표시한다.", "예약 확인 화면 보증금 안내가 비어 있어요.", "included", "IN_SCOPE"),
    ("도서", "전자책을 EPUB로 제공한다.", "오디오북 음성을 다운로드할 수 있나요?", "included", "UNCLEAR"),
    ("도서", "도서 대출 연체 정보를 담당자 카드에 표시한다.", "담당자 카드에 연체 정보가 보이지 않습니다.", "included", "IN_SCOPE"),
    ("도서", "전자책 대시보드에서 판매액을 보여준다.", "대시보드에서 환불액이 표시되지 않습니다.", "included", "UNCLEAR"),
    ("도서", "도서 검색 결과의 PDF 내보내기는 제외한다.", "도서 검색 결과를 PDF로 내보낼 수 있게 해 주세요.", "excluded", "CHANGE"),
    ("현장", "최종 검사 완료 시 보관함 상태를 마감으로 전환한다.", "최종 검사를 끝냈는데 보관함이 마감으로 바뀌지 않아요.", "included", "IN_SCOPE"),
    ("현장", "납품 물품만 이동 이력을 기록한다.", "사무용 개인 물건에도 이동 이력을 남겨 주세요.", "included", "UNCLEAR"),
    ("현장", "외부 센서의 자동 수집은 계약에서 제외한다.", "외부 센서 자동 수집을 추가해 주세요.", "excluded", "CHANGE"),
    ("현장", "담당자가 서명을 완료하면 수신 기록에 발급일을 표시한다.", "서명한 수신 기록에 발급일이 비어 있어요.", "included", "IN_SCOPE"),
]


def main():
    cli = ArgumentParser()
    cli.add_argument("--workspace", type=Path, default=Path("C:/ssafy_workspace/ttalggak"))
    cli.add_argument("--runtime", type=Path, required=True)
    cli.add_argument("--candidate", nargs=2, action="append", default=[], metavar=("NAME", "GGUF"))
    cli.add_argument("--device", default="Vulkan1")
    args = cli.parse_args()
    os.environ["SSAFY_AI_RUNTIME_DIR"] = str(args.runtime)
    sys.path.insert(0, str(args.workspace / "repository/project/ai-preview"))
    from contract_target import guard_contract_target
    from followup import GROUNDING
    from fr22_scope_matching import SCOPE_MATCHING, check_output_medium
    from pipeline import analyze, ask_model
    from validate_retrieval import retrieve
    import run_ai

    run_ai.ROOT = args.workspace / "reports"
    translate = {"IN_SCOPE": "existing_work_candidate", "CHANGE": "contract_change_candidate", "UNCLEAR": "needs_clarification"}
    samples = []
    for index, (family, text, request, scope, expected) in enumerate(CASES, 1):
        project = f"{family}-{index}"
        docs = [{"id": "target", "project_id": project, "version": "V2", "scope": scope,
                 "text": text, "related_requirement_ids": []}]
        for count, noise in enumerate((f"{family} 운영자에게 제공하는 가이드를 배포한다.",
                                      f"{family}의 화면 메뉴와 조회 조건을 공유한다.",
                                      "정기 보고서의 작성 담당자와 운영 기간을 기록한다."), 1):
            docs.append({**docs[0], "id": f"near-{count}", "scope": "included", "text": noise})
        docs.extend([{**docs[0], "id": "old", "version": "V1", "text": request},
                     {**docs[0], "id": "foreign", "project_id": "외부 팀", "text": request}])
        samples.append((project, docs, request, translate[expected], {"target"} if expected != "UNCLEAR" else set()))

    searches = {}
    for method in ("lexical", "bm25"):
        hits = [], []
        for project, docs, request, _, expected in samples:
            ids = {row["id"] for row in retrieve(docs, project, "V2", request, limit=2, method=method)}
            if expected:
                hits[0].append(expected <= ids)
            hits[1].append(ids.isdisjoint({"old", "foreign"}))
        searches[method] = {"recall_at_2_plus_mandatory_exclusions": sum(hits[0]), "eligible": len(hits[0]),
                            "scope_violations": len(hits[1]) - sum(hits[1])}

    def vram():
        return int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used",
                   "--format=csv,noheader,nounits"], text=True, timeout=10).splitlines()[0])

    reports = []
    def save():
        path = run_ai.ROOT / "phase2-models.json"
        path.write_text(json.dumps({"synthetic_review": "pending", "search": searches, "models": reports},
                                   ensure_ascii=False, indent=2), encoding="utf-8")

    for name, profile, weights in [("Qwen3-4B-Instruct-2507-Q4_K_M", "balanced", None),
                                   *[(n, "balanced", p) for n, p in args.candidate]]:
        before = vram()
        rows = []
        try:
            with run_ai.model_server("vulkan", profile, args.device, model_path=weights,
                                     context_size=4096, slots=1) as (port, _):
                loaded = vram()

                def plain(prompt, count, labels, port):
                    return ask_model(prompt, count, labels, port, supplement=GROUNDING + SCOPE_MATCHING)

                def guarded(prompt, count, labels, port):
                    output = plain(prompt, count, labels, port)
                    return guard_contract_target(prompt, check_output_medium(prompt, output))

                for case, (project, docs, request, expected, refs) in enumerate(samples, 1):
                    for mode, call in (("short_full", plain), ("retrieve", guarded)):
                        start = perf_counter()
                        result = analyze(docs, project_id=project, requested_version="V2", active_version="V2",
                                         user_text=request, mode=mode, port=port, model_call=call)
                        rows.append({"case": case, "mode": mode, "expected": expected,
                                     "decision": result["classification"], "valid": result["status"] == "draft",
                                     "citations_match": set(result["evidence_ids"]) == refs,
                                     "scope_error": bool({"old", "foreign"} & set(result["evidence_ids"])),
                                     "elapsed_ms": round((perf_counter() - start) * 1000)})
        except RuntimeError as error:
            reports.append({"model": name, "completed": False, "error_class": type(error).__name__})
            save()
            continue
        summaries = {}
        for mode in ("short_full", "retrieve"):
            selected = [row for row in rows if row["mode"] == mode]
            elapsed = sorted(row["elapsed_ms"] for row in selected)
            summaries[mode] = {
                "classified": sum(row["decision"] == row["expected"] and row["valid"] for row in selected),
                "class_and_citation": sum(row["decision"] == row["expected"] and row["valid"] and row["citations_match"]
                                          for row in selected),
                "citation_exact": sum(row["citations_match"] for row in selected),
                "valid_responses": sum(row["valid"] for row in selected),
                "scope_errors": sum(row["scope_error"] for row in selected),
                "class_counts": dict(Counter((row["expected"] + " -> " + str(row["decision"])) for row in selected)),
                "p50_ms": median(elapsed), "p95_ms": elapsed[ceil(len(elapsed) * .95) - 1],
            }
        reports.append({"model": name, "completed": True, "device_vram_delta_mib": loaded - before,
                        "summary": summaries, "rows": rows})
        save()
        print(json.dumps({"model": name, "recall": searches, "summary": summaries}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
