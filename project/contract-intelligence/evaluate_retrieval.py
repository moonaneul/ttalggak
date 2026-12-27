"""Score retrieval and no-candidate cases separately. The CLI is for development only."""
import argparse
import json
from pathlib import Path
from statistics import mean

import legal_kb as kb
from legal_search import LegalSearch, MODES, load_snapshot


def evaluate(index, cases, k):
    kb.need(isinstance(cases, list) and cases, "EMPTY_EVALUATION")
    corpus = {a.key for a in index.articles}
    rows = []
    for case in cases:
        labels = case["relevant"]
        kb.need(type(labels) is list and all(type(x) is str for x in labels)
                and len(labels) == len(set(labels)), "INVALID_RELEVANCE_LABELS")
        expected = set(labels)
        kb.need(expected <= corpus, "EVALUATION_LABEL_ABSENT_FROM_CORPUS")
        for mode in MODES:
            result = index.retrieve(case["query"], mode, k, as_of=index.as_of)
            kb.need(result["snapshot_sha256"] == index.snapshot and result["as_of_kst"] == index.as_of,
                    "WRONG_EVALUATION_SNAPSHOT")
            actual = [a["citation_id"] for a in result["candidates"]]
            kb.need(len(actual) <= k and len(actual) == len(set(actual)) and set(actual) <= corpus,
                    "INVALID_RANKING")
            state = (result["status"], result["reason"])
            if actual:
                kb.need(state == ("CANDIDATES_REQUIRE_REVIEW", "APPLICABILITY_UNVERIFIED"),
                        "INVALID_RETRIEVAL_STATE")
            else:
                kb.need(state in {("NEEDS_REVIEW", "NO_LEXICAL_MATCH"),
                                  ("NEEDS_REVIEW", "INSUFFICIENT_LEGAL_CONTEXT")},
                        "INVALID_RETRIEVAL_STATE")
            if not expected:
                rows.append({"id": case["id"], "topic": case["topic"], "mode": mode,
                             "expected": [], "retrieved": actual, "abstained": not actual})
                continue
            ranks = [i for i, key in enumerate(actual, 1) if key in expected]
            rows.append({"id": case["id"], "topic": case["topic"], "mode": mode,
                         "expected": case["relevant"], "retrieved": actual,
                         "hit": bool(ranks), "recall": len(ranks) / len(expected),
                         "reciprocal_rank": 1 / min(ranks) if ranks else 0.0})
    summary = {}
    for mode in MODES:
        positives = [r for r in rows if r["mode"] == mode and r["expected"]]
        negatives = [r for r in rows if r["mode"] == mode and not r["expected"]]
        summary[mode] = {
            "labeled_count": len(positives),
            "hit_rate": mean(r["hit"] for r in positives) if positives else None,
            "macro_recall": mean(r["recall"] for r in positives) if positives else None,
            "mrr": mean(r["reciprocal_rank"] for r in positives) if positives else None,
            "no_candidate_count": len(negatives),
            "abstention_rate": mean(r["abstained"] for r in negatives) if negatives else None,
            "false_returns": sum(not r["abstained"] for r in negatives),
        }
    return rows, summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db-hex", type=Path, required=True)
    p.add_argument("--stage", type=Path, required=True)
    p.add_argument("--plan", type=Path, default=kb.HERE / "source_plan.json")
    p.add_argument("--cases", type=Path, default=kb.HERE / "retrieval_dev_cases.json")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    kb.need(not a.output.exists(), "OUTPUT_EXISTS")
    raw = a.cases.read_bytes(); cases = json.loads(raw)
    kb.need(cases["scope"] == "DEVELOPMENT_CANDIDATE_RETRIEVAL_ONLY", "DEVELOPMENT_CASES_ONLY")
    snap, date, articles, excluded = load_snapshot(a.db_hex, a.stage, a.plan)
    index = LegalSearch(snap, date, articles)
    rows, summary = evaluate(index, cases["cases"], 5)
    report = {"status": "DEVELOPMENT_RETRIEVAL_MEASURED_NOT_ACCEPTANCE", "as_of_kst": date,
              "snapshot_sha256": snap, "cases_sha256": kb.digest(raw), "case_scope": cases["scope"],
              "case_count": len(cases["cases"]), "article_count": len(articles), "excluded": excluded,
              "k": 5, "summary": summary, "cases": rows}
    with a.output.open("xb") as output:
        output.write(kb.canonical(report))
    print(json.dumps({k: report[k] for k in ("status", "article_count", "excluded", "case_count", "summary")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
