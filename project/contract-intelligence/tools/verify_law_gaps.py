"""Targeted follow-up to the successful 25-call probe; no repeated bulk lookup.

Verifies the software-contract and privacy implementing provisions absent from
the first selection, then checks software-specific precedent search results.
It preserves hierarchical article XML as evidence, not a production corpus.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET

import verify_law_api as base


DIR = base.Path(__file__).resolve().parent
INITIAL = DIR / "law_api_evidence.json"
base.OUT = DIR / "law_gap_evidence.json"
base.MAX_CALLS = 12


def article(p, row, number):
    root = p.get(f"focused article {row['name']} {number}", "lawService.do",
                 target="eflaw", type="XML", MST=row["mst"], efYd=row["effective"],
                 JO=f"{number:04d}00")
    meta = root.find("기본정보")
    base.need(meta is not None and base.numeric_equal(base.value(meta, "법령ID"), row["law_id"]), "LAW_ID_MISMATCH")
    base.need(base.value(meta, "시행일자") == row["effective"], "ARTICLE_EFFECTIVE_DATE_MISMATCH")
    base.need(base.normalized(base.value(meta, "법령명_한글")) == base.normalized(row["name"]), "LAW_NAME_MISMATCH")
    nodes = [n for n in root.findall(".//조문단위")
             if base.numeric_equal(base.value(n, "조문번호"), str(number))
             and base.value(n, "조문가지번호") in ("", "0", "00")
             and base.value(n, "조문제목") and base.value(n, "조문내용")]
    base.need(len(nodes) == 1, "EXACT_ARTICLE_BODY_MISSING_OR_AMBIGUOUS")
    p.ok()
    node = nodes[0]
    result = {**row, "number": number, "title": base.value(node, "조문제목"),
              "article_effective": base.value(node, "조문시행일자"),
              "article_xml": ET.tostring(node, encoding="unicode"),
              "raw_response_sha256": p.calls[-1]["response_sha256"],
              "source_without_oc": p.calls[-1]["source_without_oc"]}
    print(f"[PASS] {row['name']} article {number}: {result['title']}", flush=True)
    return result


def search_cases(p, phrase, seen):
    root = p.get("domain precedent search: " + phrase, "lawSearch.do", target="prec",
                 type="XML", query=phrase, search="2", display="5", org="400201", sort="ddes")
    base.need(root.tag == "PrecSearch" and base.value(root, "totalCnt").isdigit(), "INVALID_PRECEDENT_LIST_SCHEMA")
    total = int(base.value(root, "totalCnt"))
    result = {"query": phrase, "total": total, "sampled_cases": [], "review_required": True}
    rows = [{"id": base.value(n, "판례일련번호"), "case_no": base.value(n, "사건번호"),
             "title": base.value(n, "사건명"), "date": base.value(n, "선고일자"),
             "court": base.value(n, "법원명")} for n in root.findall("prec")]
    if total:
        base.need(any(x["id"].isdigit() and x["case_no"] for x in rows), "INVALID_NONEMPTY_PRECEDENT_LIST")
    p.ok()
    result["list_metadata"] = rows
    # A valid zero-result response is a search coverage gap, not an auth failure.
    # No alternate API, unbounded crawling, or speculative relevance assignment.
    for row in [x for x in rows if x["id"].isdigit() and x["case_no"] and x["id"] not in seen][:1]:
        seen.add(row["id"])
        detail = p.get("domain precedent body " + row["id"], "lawService.do", target="prec", type="XML", ID=row["id"])
        base.need(base.numeric_equal(base.value(detail, "판례정보일련번호"), row["id"]), "PRECEDENT_ID_MISMATCH")
        base.need(base.value(detail, "사건번호") == row["case_no"], "PRECEDENT_CASE_NO_MISMATCH")
        body = base.value(detail, "판례내용")
        base.need(bool(body), "MISSING_DOMAIN_PRECEDENT_BODY")
        p.ok()
        # Only public metadata, length and term evidence is retained. The case's
        # relevance and interpretation need a separate human/legal review.
        result["sampled_cases"].append({**row, "body_chars": len(body),
            "phrase_present": base.normalized(phrase) in base.normalized(body),
            "software_terms_present": [term for term in ("소프트웨어", "프로그램", "개발", "도급", "검수", "대금") if term in body],
            "source_without_oc": p.calls[-1]["source_without_oc"],
            "response_sha256": p.calls[-1]["response_sha256"]})
    print(f"[PASS] precedent search '{phrase}': {total} result(s); relevance review required", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirmed-approval", action="store_true")
    args = parser.parse_args()
    secret = os.getenv("LAW_API_OC", "").strip()
    if not secret or not args.confirmed_approval:
        print("BLOCKED_API: existing approved services and LAW_API_OC required. No request sent.")
        return 2
    try:
        initial = json.loads(INITIAL.read_text(encoding="utf-8"))
        base.need(initial["status"] == "API_PROBE_PASS_COVERAGE_REVIEW_REQUIRED", "INITIAL_EVIDENCE_NOT_PASS")
        base.need(initial["baseline_sha"] == base.SHA, "BASELINE_MISMATCH")
        base.need(len(initial["actual_api_calls"]) == 25 and all(x.get("schema_verified") for x in initial["actual_api_calls"]), "INITIAL_SCHEMA_CHECK_NOT_PASS")
    except (OSError, ValueError, KeyError, base.Blocked) as exc:
        print("BLOCKED_API: initial verified evidence is missing or invalid; no request sent.")
        return 2
    p = base.Probe(secret)
    p.report["initial_evidence_sha256"] = base.hashlib.sha256(INITIAL.read_bytes()).hexdigest()
    p.report["focused_articles"] = []
    p.report["domain_precedent_searches"] = []
    try:
        sw = initial["laws"]["소프트웨어 진흥법"]
        for number in (38, 39):
            p.report["focused_articles"].append(article(p, sw, number))
        decree = p.list_law("소프트웨어 진흥법 시행령")
        p.report["focused_articles"].append(article(p, decree, 30))
        privacy = p.list_law("개인정보 보호법 시행령")
        for number in (28, 30):
            p.report["focused_articles"].append(article(p, privacy, number))
        seen = set()
        for phrase in ("소프트웨어 개발", "프로그램 개발"):
            p.report["domain_precedent_searches"].append(search_cases(p, phrase, seen))
        p.report["status"] = "TARGETED_PROBE_PASS_COVERAGE_REVIEW_REQUIRED"
    except base.Blocked as exc:
        p.report.update(status="BLOCKED_API", failed_stage=p.stage, safe_error_code=str(exc))
        print(f"BLOCKED_API at {p.stage}: {exc}", flush=True)
    except Exception as exc:
        p.report.update(status="BLOCKED_API", failed_stage=p.stage, safe_error_code=type(exc).__name__)
        print(f"BLOCKED_API at {p.stage}: {type(exc).__name__}", flush=True)
    try:
        p.save()
    except OSError:
        print("Evidence write failed; do not rerun calls until output path is resolved.")
        return 3
    print(f"Status: {p.report['status']}; attempted calls: {len(p.calls)}; saved: {base.OUT}")
    return 0 if p.report["status"].startswith("TARGETED_PROBE_PASS") else 1


if __name__ == "__main__":
    sys.exit(main())
