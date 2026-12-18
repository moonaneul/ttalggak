"""Run PROGRESS-independent synthetic CONSULT evaluation against the approved local Qwen."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median, quantiles
import sys
from time import perf_counter
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
SERVICE = PROJECT / "ai-service"
sys.path[:0] = [str(SERVICE), str(PROJECT / "ai-preview")]

from app import change_v3
from app.main import app
from contracts.v3.adapters.models import ConsultOK, ConsultRequest, Failure, VERSION, validate_pair
from fastapi.testclient import TestClient
from intake import consult as preview_consult
from pipeline import ask_local_json
from run_ai import MODEL_TOKENS, model_server

DATA = SERVICE / "evaluation" / "consult-development.jsonl"
FIXTURE = PROJECT / "contracts/v3/examples/CONSULT_request.json"
LABEL_STATUS = "PROVISIONAL_SYNTHETIC_NOT_HUMAN_REVIEWED"
EXPECTED_CASES = {"excluded": "exclude", "retained": "retain", "must_ask": "ask", "no_repeat": "noAsk",
                  "no_unrelated": "avoid", "no_uncertain_confirmation": "avoidFirm"}


def source(sid, text, version):
    return {"source_id": sid, "version": version, "kind": "DRAFT", "role": "CANDIDATE_UNCONFIRMED",
            "text": text, "content_hash": sha256(text.encode()).hexdigest(), "document_id": None,
            "start_offset": 0, "end_offset": len(text)}


def request_for(case, index):
    req = json.loads(FIXTURE.read_text(encoding="utf-8"))
    draft = str(400 + index)
    version = 1 + len(case.get("answers", []))
    prefix = "draft-" + draft + "-"
    req.update(request_id=case["id"])
    req["context"].update(draft_id=draft, draft_version=version)
    req["payload"]["brief"] = case["brief"]
    req["sources"] = [source(prefix + "brief", case["brief"], version)]
    for key, field, label in [("budget", "budget", "예산"), ("deadline", "deadline", "희망 완료일")]:
        req["sources"].append(source(prefix + key, f"{label}: {case.get(field, '협의')}", version))
    for qid, question, answer in case.get("answers", []):
        req["payload"]["answers"].append({"question_id": qid, "answer_text": answer})
        sid = "answer-" + sha256(f"41:{qid}".encode()).hexdigest()
        req["sources"].append(source(sid, f"[사장님 상담 답변 / 원 상담 41 / 질문 {qid}]\n{question}\n답변: {answer}", version))
    for key, title in case.get("knownExcluded", []):
        req["payload"]["known_items"].append({
            "item_id": "saved-" + key, "item_key": key, "title": title, "text": "현재 초안에서 제외",
            "kind": "FEATURE", "state": "EXCLUDED", "source_ids": [],
        })
    if "foreign" in case:
        req["sources"].append(source("draft-999-brief", case["foreign"], version))
    return req


def evaluate_cases(client, cases, *, diagnostics=False):
    rows = []
    for index, case in enumerate(cases, 1):
        raw = json.dumps(request_for(case, index), ensure_ascii=False).encode()
        start = perf_counter()
        headers = {
            "X-Internal-Token": os.environ["AI_SERVICE_TOKEN"], "X-Request-SHA256": sha256(raw).hexdigest(),
        }
        if diagnostics:
            original = change_v3.ask_local_json

            def capture(*args, **kwargs):
                output = original(*args, **kwargs)
                print(json.dumps({"synthetic_case": case["id"], "raw_model_output": output}, ensure_ascii=False))
                return output

            with patch.object(change_v3, "ask_local_json", capture):
                response = client.post("/internal/v3/analyses", content=raw, headers=headers)
        else:
            response = client.post("/internal/v3/analyses", content=raw, headers=headers)
        elapsed = round((perf_counter() - start) * 1000)
        ok = response.status_code == 200
        wire = ConsultRequest.model_validate_json(raw)
        result = (ConsultOK if ok else Failure).model_validate(response.json())
        validate_pair(wire, result)
        items = result.result.suggested_items if ok else []
        questions = result.result.questions if ok else []
        included = " ".join(i.text for i in items if i.state != "EXCLUDED")
        firm = " ".join(i.text for i in items if i.state == "KNOWN")
        denied = " ".join(i.text for i in items if i.state == "EXCLUDED")
        if ok:
            denied += " " + " ".join(title for key, title in case.get("knownExcluded", [])
                                     if key in result.result.excluded_item_keys)
        asked = " ".join(q.question for q in questions)
        checks = {"schema_and_pair": [True], "completed_analysis": [ok]}
        texts = {"excluded": denied, "retained": included, "must_ask": asked, "no_repeat": asked,
                 "no_unrelated": included + " " + asked, "no_uncertain_confirmation": firm}
        for metric, input_key in EXPECTED_CASES.items():
            terms = case.get(input_key, [])
            if terms:
                checks[metric] = [ok and ((term in texts[metric]) != metric.startswith("no_")) for term in terms]
        if "askAny" in case:
            checks["must_ask"] = [ok and any(term in asked for term in case["askAny"])]
        if case.get("noFeatures"):
            checks["no_unrelated"] = [ok and not any(item.kind == "FEATURE" for item in items)]
        checks["grounded_returned_item"] = ([bool(item.source_ids) and any(
            s.source_id in item.source_ids and s.text is not None and item.text in s.text
            for s in wire.sources) for item in items])
        rows.append({"id": case["id"], "status": response.status_code, "elapsed_ms": elapsed,
                     "questions_to_review": [q.question for q in questions], "checks": checks, "response": response.json()})
        print(f"{case['id']}: {response.status_code}, {elapsed} ms", flush=True)
    return rows


def preview_comparison(cases, rows, port):
    results = []
    for case, row in zip(cases, rows):
        if "baseline" not in case:
            continue
        start = perf_counter()
        baseline = preview_consult({"text": case["brief"], "suggest_from_text": True, **case["baseline"]}, port=port)
        elapsed = round((perf_counter() - start) * 1000)
        results.append({"id": case["id"], "preview_ms": elapsed, "v3_ms": row["elapsed_ms"],
                        "preview": baseline, "v3_questions": row["questions_to_review"]})
    return results


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--device", default="Vulkan1")
    parser.add_argument("--skip-preview", action="store_true")
    parser.add_argument("--warm-up", action="store_true", help="Warm up Qwen once before timed cases")
    parser.add_argument("--diagnostics", action="store_true", help="Show intermediate output for synthetic cases")
    parser.add_argument("--data", type=Path, default=DATA, help="A local synthetic JSONL evaluation set")
    parser.add_argument("--case", action="append", help="Only run the specified synthetic case IDs")
    args = parser.parse_args()
    if not os.getenv("SSAFY_AI_RUNTIME_DIR"):
        parser.error("Point SSAFY_AI_RUNTIME_DIR at the approved llama.cpp runtime before running.")
    cases = [json.loads(line) for line in args.data.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.case:
        cases = [case for case in cases if case["id"] in args.case]
    if not cases:
        parser.error("No matching cases")
    os.environ["AI_SERVICE_TOKEN"] = "local-synthetic-consult-evaluation"
    warm_up_ms = None
    with model_server("vulkan", "balanced", args.device, context_size=8192, slots=1) as (port, _):
        if args.warm_up:
            started = perf_counter()
            schema = {"type": "object", "properties": {"ready": {"type": "boolean"}},
                      "required": ["ready"], "additionalProperties": False}
            ask_local_json({"warm_up": True}, schema, "Return ready as true.", port, max_tokens=40, timeout=80)
            warm_up_ms = round((perf_counter() - started) * 1000)
            print(f"Local warm-up: {warm_up_ms} ms", flush=True)
        os.environ.update(AI_LOCAL_MODEL_PORT=str(port), AI_LOCAL_MODEL_TOKEN=MODEL_TOKENS[port])
        with TestClient(app) as client:
            rows = evaluate_cases(client, cases, diagnostics=args.diagnostics)
        comparison = [] if args.skip_preview else preview_comparison(cases, rows, port)
    metrics = {}
    for name in sorted({name for row in rows for name in row["checks"]}):
        values = [value for row in rows for value in row["checks"].get(name, [])]
        metrics[name] = {"passed": sum(values), "denominator": len(values)}
    times = [row["elapsed_ms"] for row in rows]
    report = {"label_status": LABEL_STATUS, "dataset": args.data.name,
              "model_timeout_seconds": int(os.getenv("AI_LOCAL_MODEL_TIMEOUT_SECONDS", "22")),
              "contract_version": VERSION, "case_count": len(rows), "warm_up_ms": warm_up_ms,
              "wall_latency_ms": {"median": median(times),
                                  "p95": round(quantiles(times, n=20, method="inclusive")[-1]) if len(times) > 1 else times[0]},
              "metrics": metrics, "cases": rows, "preview_comparison": comparison}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps(report["metrics"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
