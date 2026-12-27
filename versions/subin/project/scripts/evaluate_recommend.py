"""Measure FR-28 retrieval and optionally evaluate Qwen behind the v3 FastAPI entry point."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from math import log2
import os
import secrets
from pathlib import Path
from statistics import mean, median, quantiles
import sys
from time import perf_counter

PROJECT = Path(__file__).resolve().parents[1]
SERVICE = PROJECT / "ai-service"
sys.path[:0] = [str(SERVICE), str(PROJECT / "ai-preview")]

from app.main import app
from app.recommend_v3 import bm25_rank, evidence_clauses, recommendation_basis, shortlist
from contracts.v3.adapters.models import RecommendOK, RecommendRequest, VERSION, validate_pair
from fastapi.testclient import TestClient
from intake import FLAGS, recommend as preview_recommend, relevant_terms
from model_lease import take_model_lease
from pipeline import ask_local_json
from run_ai import MODEL_TOKENS, model_server
from semantic_recommendation import semantic_review

DATA = SERVICE / "evaluation"
FIXTURE = PROJECT / "contracts/v3/examples/RECOMMEND_request.json"
K = 3
TOKEN = secrets.token_urlsafe(32)


def source(sid, kind, text):
    return {"source_id": sid, "kind": kind, "role": "CANDIDATE_UNCONFIRMED", "version": 1,
            "text": text, "document_id": None, "start_offset": 0, "end_offset": len(text),
            "content_hash": sha256(text.encode()).hexdigest()}


def wire_for(case):
    wire = json.loads(FIXTURE.read_text(encoding="utf-8"))
    rev = case["revision"]
    snapshot_hash = sha256(json.dumps(case["items"], ensure_ascii=False).encode()).hexdigest()
    wire["request_id"] = case["id"]
    wire["context"].update(posting_revision_id=rev, scope_hash=snapshot_hash)
    sources = [source(f"posting-{rev}-title", "POSTING", case["title"])]
    items = []
    for item in case["items"]:
        sid = f"posting-{rev}-item-{item['id']}"
        sources.append(source(sid, "POSTING", f"[사용 대상: COMMON]\n{item['title']}\n{item['text']}"))
        items.append({**{key: item[key] for key in ("title", "text", "state", "kind")},
                      "item_id": item["id"], "item_key": item["id"], "source_ids": [sid]})
    candidates = []
    for candidate in case["candidates"]:
        # This models the upstream Java snapshot boundary. Excluded rows are never sent.
        if not candidate["eligible"]:
            continue
        member = candidate["id"]
        experiences = []
        if candidate["summary"]:
            sid = f"experience-{member}-v1"
            sources.append(source(sid, "PROFILE", candidate["summary"]))
            experiences.append({"source_id": sid, "experience_id": member, "title": candidate["title"],
                                "implemented_features": [candidate["summary"]]})
        candidates.append({"member_id": member, "profile_revision": 1, "skills": candidate["skills"],
                           "experiences": experiences})
    wire["payload"] = {"posting": {"revision_id": rev, "snapshot_hash": snapshot_hash, "items": items},
                       "candidates": candidates}
    wire["sources"] = sources
    return RecommendRequest.model_validate(wire)


def preview_payload(case):
    items = [item for item in case["items"] if item["state"] == "KNOWN"]
    return {
        "posting": {"title": case["title"] + " " + " ".join(item["title"] for item in items),
                    "description": " ".join(item["text"] for item in items),
                    "owner_profile_id": "excluded-owner", "required_skills": []},
        "candidates": [
            {"id": candidate["id"], "already_applied": False, "verified_skills": candidate["skills"],
             "portfolio_items": [{"id": candidate["id"], "text": candidate["summary"]}],
             **{flag: candidate["eligible"] for flag in FLAGS}}
            for candidate in case["candidates"]
        ],
    }


def retrieval(case, wire):
    old_payload = preview_payload(case)
    baseline = preview_recommend(old_payload)
    evidence = recommendation_basis(wire)
    items = [item for item in wire.payload.posting.items if item.state == "KNOWN"]
    scores = {}
    for item in items:
        ranks = bm25_rank(relevant_terms(f"{item.title} {item.text}"), [" ".join(evidence_clauses(row.text)) for row in evidence])
        best_per_member = {}
        for row, score in zip(evidence, ranks):
            best_per_member[row.member_id] = max(best_per_member.get(row.member_id, 0), score)
        for member, score in best_per_member.items():
            if score > 0:
                scores[member] = scores.get(member, 0) + score
    pairs, limited = shortlist(wire, evidence)
    return {
        "preview_keyword": [row["profile_id"] for row in baseline["candidates"]],
        "bm25": sorted(scores, key=lambda member: (-scores[member], member)),
        "model_shortlist": list(dict.fromkeys(pair.evidence.member_id for pair in pairs)),
        "search_limited": limited,
    }


def live_result(client, wire):
    body = wire.model_dump_json().encode()
    started = perf_counter()
    reply = client.post("/internal/v3/analyses", content=body, headers={
        "X-Internal-Token": TOKEN, "X-Request-SHA256": sha256(body).hexdigest(),
    })
    elapsed = round((perf_counter() - started) * 1000)
    result = reply.json()
    row = {"http_status": reply.status_code, "latency_ms": elapsed, "response": result,
           "ranking": [], "own_source_links": [0, 0], "source_quotes": [0, 0],
           "confirmation_questions": [0, 0], "out_of_scope_candidates": 0}
    if reply.status_code != 200:
        return row
    actual = RecommendOK.model_validate(result)
    validate_pair(wire, actual)
    owned = {c.member_id: {e.source_id for e in c.experiences} for c in wire.payload.candidates}
    sources = {s.source_id: s.text or "" for s in wire.sources}
    row["ranking"] = [c.member_id for c in actual.result.candidates]
    row["out_of_scope_candidates"] = sum(member not in owned for member in row["ranking"])
    for candidate in actual.result.candidates:
        for sid in candidate.source_ids:
            row["own_source_links"][1] += 1
            row["own_source_links"][0] += sid in owned[candidate.member_id]
        for reason in candidate.reasons:
            if "«" in reason and reason.endswith("»"):
                quote = reason.rsplit("«", 1)[1][:-1]
                row["source_quotes"][1] += 1
                row["source_quotes"][0] += any(quote in sources[sid] for sid in candidate.source_ids)
        if candidate.unverified_item_ids:
            row["confirmation_questions"][1] += 1
            row["confirmation_questions"][0] += any(r.startswith("확인 필요") for r in candidate.reasons)
    return row


def average(values):
    return round(mean(values), 4) if values else None


def score(rows, field):
    positions, recalls, hit, reciprocal, gains = [], [], [], [], []
    returned = 0
    incorrect = 0
    for row in rows:
        grades = row["grades"]
        ranking = row[field][:K]
        good = {member for member, grade in grades.items() if grade > 0}
        positive = sum(member in good for member in ranking)
        returned += len(ranking)
        incorrect += len(ranking) - positive
        positions.append(positive / K)
        if not good:
            continue
        recalls.append(positive / len(good))
        hit.append(bool(positive))
        ranks = [i for i, member in enumerate(ranking, 1) if member in good]
        reciprocal.append(1 / ranks[0] if ranks else 0)
        dcg = sum((2 ** grades.get(member, 0) - 1) / log2(i + 2)
                  for i, member in enumerate(ranking))
        ideal = sum((2 ** grade - 1) / log2(i + 2)
                    for i, grade in enumerate(sorted(grades.values(), reverse=True)[:K]))
        gains.append(dcg / ideal)
    return {
        "cases": len(rows), "eligible_positive_cases": len(recalls),
        "precision_at_k_all_cases": average(positions),
        "recall_at_k_positive_cases": average(recalls),
        "hit_at_k_positive_cases": average(hit),
        "mrr_at_k_positive_cases": average(reciprocal),
        "ndcg_at_k_positive_cases": average(gains),
        "retrieved_candidates_at_k": returned, "irrelevant_candidates_at_k": incorrect,
    }


def run_live(rows, cases, wires, workspace, device):
    if not os.getenv("SSAFY_AI_RUNTIME_DIR"):
        raise RuntimeError("Set SSAFY_AI_RUNTIME_DIR to the approved local installation")
    os.environ["AI_SERVICE_TOKEN"] = TOKEN
    with take_model_lease(workspace, checkout=PROJECT.parent) as lease:
        server = {}
        with model_server("vulkan", "balanced", device, context_size=8192, slots=1,
                          on_ready=lambda proc: server.update(model_pid=proc.pid)) as (port, _):
            os.environ.update(AI_LOCAL_MODEL_PORT=str(port), AI_LOCAL_MODEL_TOKEN=MODEL_TOKENS[port])
            started = perf_counter()
            ask_local_json({"warm_up": True}, {"type": "object", "properties": {"ready": {"type": "boolean"}},
                           "required": ["ready"]}, "Return ready as true.", port, max_tokens=35, timeout=80)
            warmup = round((perf_counter() - started) * 1000)
            with TestClient(app) as client:
                for row, wire, case in zip(rows, wires, cases):
                    result = live_result(client, wire)
                    row["live"] = result
                    row["qwen_hybrid"] = result["ranking"]
                    old = preview_payload(case)
                    review = semantic_review(old, preview_recommend(old), port)
                    row["preview_semantic_status"] = review["semantic_status"]
                    row["preview_optional_semantic"] = [c["profile_id"] for c in review["candidates"]]
                    print(f"{row['id']}: {result['http_status']} {result['latency_ms']}ms", flush=True)
        times = [row["live"]["latency_ms"] for row in rows]
        return {**lease, **server, "model_port": port, "fastapi_transport": "ASGI TestClient",
                "warmup_ms": warmup, "median_ms": median(times),
                "p95_ms": round(quantiles(times, n=20, method="inclusive")[-1]) if len(times) > 1 else times[0]}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA / "recommend-validation.jsonl")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--workspace", type=Path, default=Path("C:/ssafy_workspace/ttalggak"))
    parser.add_argument("--device", default="Vulkan1")
    args = parser.parse_args()
    cases = [json.loads(line) for line in args.data.read_text(encoding="utf-8").splitlines() if line]
    if not cases:
        parser.error('The evaluation set is empty')
    wires = [wire_for(case) for case in cases]
    rows = [{"id": case["id"], "grades": case["grades"], **retrieval(case, wire)}
            for case, wire in zip(cases, wires)]
    live = None
    approaches = ["preview_keyword", "bm25"]
    if args.live:
        live = run_live(rows, cases, wires, args.workspace, args.device)
        approaches.extend(("preview_optional_semantic", "qwen_hybrid"))
        live["successful_envelopes"] = sum(row["live"]["http_status"] == 200 for row in rows)
        for name in ("own_source_links", "source_quotes", "confirmation_questions"):
            live[name] = {key: sum(row["live"][name][i] for row in rows)
                          for i, key in enumerate(("passed", "denominator"))}
        live["out_of_scope_candidates"] = sum(row["live"]["out_of_scope_candidates"] for row in rows)
    known = [row for row in rows if any(row["grades"].values())]
    positives = sum(sum(grade > 0 for grade in row["grades"].values()) for row in known)
    staged = sum(sum(row["grades"].get(member, 0) > 0 for member in row["model_shortlist"]) for row in known)
    report = {
        "contract": VERSION, "dataset": args.data.name,
        "label_status": "PROVISIONAL_SYNTHETIC_NOT_HUMAN_REVIEWED",
        "k": K, "measures": {field: score(rows, field) for field in approaches},
        "shortlist_relevant_candidates": {"passed": staged, "denominator": positives},
        "live": live, "cases": rows,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(json.dumps({key: value for key, value in report.items() if key != "cases"}, indent=2))


if __name__ == "__main__":
    main()
