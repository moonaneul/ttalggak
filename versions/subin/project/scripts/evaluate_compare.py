"""Evaluate the v3 COMPARE route on local synthetic submitted proposals."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from statistics import median, quantiles
import sys
from time import perf_counter

PROJECT = Path(__file__).resolve().parents[1]
SERVICE = PROJECT / "ai-service"
sys.path[:0] = [str(SERVICE), str(PROJECT / "ai-preview")]

from app.main import app
from contracts.v3.adapters.models import CompareOK, CompareRequest, Failure, VERSION, validate_pair
from fastapi.testclient import TestClient
from pipeline import ask_local_json
from run_ai import MODEL_TOKENS, model_server

DATA = SERVICE / "evaluation"
FIXTURE = PROJECT / "contracts/v3/examples/COMPARE_request.json"


def digest(data):
    return sha256(data.encode()).hexdigest()


def source(source_id, kind, text, version):
    return {"source_id": source_id, "kind": kind, "role": "CANDIDATE_UNCONFIRMED",
            "version": version, "text": text, "content_hash": digest(text), "document_id": None,
            "start_offset": 0, "end_offset": len(text)}


def wire_for(case):
    """Mirror the Java snapshot shape without copying evaluation labels into the wire."""
    req = json.loads(FIXTURE.read_text(encoding="utf-8"))
    req["request_id"] = case["id"]
    posting, application = case["posting"], case["application"]
    revision = case.get("revision", 1)
    req["context"].update(posting_revision_id=posting, application_revision_id=application,
                          scope_hash=digest(f"{posting}:{application}:{revision}"))
    items, answers, sources = [], [], []
    for index, row in enumerate(case["rows"], 1):
        item_id = str(index)
        posting_id = f"posting-{posting}-item-{item_id}"
        title, requirement = row["title"], row["requirement"]
        items.append({"item_id": item_id, "item_key": item_id, "title": title, "text": requirement,
                      "kind": row.get("kind", "FEATURE"), "state": row.get("posting_state", "KNOWN"),
                      "source_ids": [posting_id]})
        sources.append(source(posting_id, "POSTING", f"[사용 대상: COMMON]\n{title}\n{requirement}", 1))
        state, answer = row.get("state"), row.get("answer")
        if state is not None:
            answers.append({"item_id": item_id, "state": state, "text": answer})
            text = (f"[미답변: {state}]" if answer is None else f"[지원서 답변: {state}]\n{answer}")
            sources.append(source(f"application-{application}-item-{item_id}", "APPLICATION", text, revision))
    if "terms" in case:
        text = json.dumps(case["terms"], ensure_ascii=False)
        sources.append(source(f"application-{application}-terms", "APPLICATION", text, revision))
    req["payload"]["posting"].update(revision_id=posting, snapshot_hash=digest(posting), items=items)
    req["payload"].update(application_revision_id=application, answers=answers)
    req["sources"] = sources
    return req


def score(case, request, response, elapsed):
    findings = response.get("result", {}).get("findings", []) if response["status"] == "OK" else []
    by_item = {row["item_id"]: row for row in findings}
    texts = {source["source_id"]: source["text"] for source in request["sources"]}
    checks = []
    for index, label in enumerate(case["rows"], 1):
        item_id = str(index)
        row = by_item.get(item_id, {})
        actual, expected = row.get("status"), label["expected"]
        refs = row.get("source_ids", [])
        quote = re.search(r"«([^»]+)»", row.get("explanation", ""), re.S)
        posting = f"posting-{case['posting']}-item-{index}"
        application = f"application-{case['application']}-item-{index}"
        terms = f"application-{case['application']}-terms"
        explanation = row.get("explanation", "")
        actual_terms = set(re.findall(r"(?:제출 (?:견적 [\d,]+원|기간 \d+일)|착수 가능일 \d{4}-\d{2}-\d{2})", explanation))
        expected_terms = set(label.get("expected_terms", []))
        checks.append({"item_id": item_id, "scope": label.get("scope", "ordinary"),
                       "expected": expected, "actual": actual, "correct": actual == expected,
                       "source_scope": bool(row) and posting in refs and set(refs) <= {posting, application, terms},
                       "quote_matches": None if quote is None else application in refs and quote[1] in texts[application],
                       "question_present": bool(row.get("question")), "terms_match": bool(row) and actual_terms == expected_terms})
    return {"id": case["id"], "elapsed_ms": elapsed, "checks": checks, "request": request, "response": response}


def evaluate(client, cases):
    results = []
    for case in cases:
        request = wire_for(case)
        raw = json.dumps(request, ensure_ascii=False).encode()
        headers = {"X-Internal-Token": os.environ["AI_SERVICE_TOKEN"], "X-Request-SHA256": sha256(raw).hexdigest()}
        start = perf_counter()
        response = client.post("/internal/v3/analyses", content=raw, headers=headers)
        elapsed = round(1000 * (perf_counter() - start))
        body = response.json()
        validate_pair(CompareRequest.model_validate(request),
                      (CompareOK if response.status_code == 200 else Failure).model_validate(body))
        results.append(score(case, request, body, elapsed))
        print(f"{case['id']}: {response.status_code}, {elapsed} ms", flush=True)
    return results


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("development", "holdout"), required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--device", default="Vulkan1")
    args = parser.parse_args()
    if not os.getenv("SSAFY_AI_RUNTIME_DIR"):
        parser.error("Set SSAFY_AI_RUNTIME_DIR to the existing local llama.cpp runtime.")
    data = DATA / f"compare-{args.split}.jsonl"
    cases = [json.loads(line) for line in data.read_text(encoding="utf-8").splitlines() if line.strip()]
    os.environ["AI_SERVICE_TOKEN"] = "local-synthetic-compare-evaluation"
    with model_server("vulkan", "balanced", args.device, context_size=8192, slots=1) as (port, _):
        start = perf_counter()
        warmup_schema = {"type": "object", "properties": {"ready": {"type": "boolean"}},
                         "required": ["ready"], "additionalProperties": False}
        ask_local_json({"warm_up": True}, warmup_schema, "Return ready as true.", port, max_tokens=40, timeout=80)
        warm_up_ms = round(1000 * (perf_counter() - start))
        os.environ.update(AI_LOCAL_MODEL_PORT=str(port), AI_LOCAL_MODEL_TOKEN=MODEL_TOKENS[port])
        with TestClient(app) as client:
            rows = evaluate(client, cases)
    checks = [item for row in rows for item in row["checks"]]
    by_status = {
        status: {"correct": sum(item["correct"] for item in checks if item["expected"] == status),
                 "total": sum(item["expected"] == status for item in checks)}
        for status in ("INCLUDED", "EXCLUDED", "NEEDS_CONFIRMATION", "CONFLICT")
    }
    times = [row["elapsed_ms"] for row in rows]
    report = {
        "dataset": data.name, "model": "Qwen3-4B-Instruct-2507 Q4_K_M", "contract": VERSION,
        "label_status": "PROVISIONAL_SYNTHETIC_NOT_HUMAN_REVIEWED",
        "warm_up_ms": warm_up_ms,
        "timeout_seconds": int(os.getenv("AI_LOCAL_MODEL_TIMEOUT_SECONDS", "22")),
        "results": dict(Counter(row["response"]["status"] for row in rows)),
        "latency_ms": {"median": median(times), "p95": round(quantiles(times, n=20, method="inclusive")[-1]),
                       "max": max(times)},
        "by_expected_status": by_status,
        "cases": rows,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"results": report["results"], "latency_ms": report["latency_ms"], "by_status": by_status}))


if __name__ == "__main__":
    main()
