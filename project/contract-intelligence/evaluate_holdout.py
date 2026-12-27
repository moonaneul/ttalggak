"""Reviewer-side local scoring. Only aggregate retrieval metrics leave this command."""
import argparse
import json
from pathlib import Path
import unicodedata

import legal_kb as kb
from evaluate_retrieval import evaluate
from legal_review_basis import RETIRED_QUERIES, TOPICS
from legal_snapshots import configured_index, refresh_settings


def query_key(text):
    kb.need(type(text) is str and 0 < len(text) <= 512, "INVALID_HOLDOUT_QUERY")
    key = "".join(ch for ch in unicodedata.normalize("NFKC", text).casefold() if ch.isalnum())
    kb.need(key, "INVALID_HOLDOUT_QUERY")
    return key


def unique_fields(pairs):
    kb.need(len(pairs) == len(dict(pairs)), "DUPLICATE_JSON_FIELD")
    return dict(pairs)


def score(index, raw, frozen_sha):
    kb.need(kb.digest(raw) == frozen_sha, "HOLDOUT_HASH_MISMATCH")
    doc = json.loads(raw, object_pairs_hook=unique_fields)
    kb.need(type(doc) is dict and set(doc) == {"scope","asOfKst","snapshotSha256","cases"}
            and doc["scope"] == "REVIEWER_FROZEN_RETRIEVAL_V1", "INVALID_HOLDOUT")
    kb.need(doc["asOfKst"] == index.as_of and doc["snapshotSha256"] == index.snapshot,
            "HOLDOUT_VERSION_MISMATCH")
    cases = doc["cases"]
    kb.need(type(cases) is list and len(cases) >= 24, "INSUFFICIENT_HOLDOUT_CASES")
    development = json.loads((kb.HERE / "retrieval_dev_cases.json").read_bytes())
    known = {query_key(c["query"]) for c in development["cases"]}
    known.update(query_key(query) for query, _ in TOPICS.values())
    known.update(query_key(query) for query in RETIRED_QUERIES)
    ids, queries = set(), set()
    for case in cases:
        kb.need(type(case) is dict and set(case) == {"id","topic","query","relevant"},
                "INVALID_HOLDOUT_CASE")
        case_id = case["id"]
        kb.need(type(case_id) is str and case_id.strip() and case_id == case_id.strip()
                and case_id not in ids, "INVALID_OR_DUPLICATE_ID")
        kb.need(type(case["topic"]) is str and case["topic"] in TOPICS, "UNKNOWN_HOLDOUT_TOPIC")
        key = query_key(case["query"])
        kb.need(key not in known, "DEVELOPMENT_QUERY_REUSED")
        kb.need(key not in queries, "DUPLICATE_HOLDOUT_QUERY")
        ids.add(case_id)
        queries.add(key)
    _, summary = evaluate(index, cases, 5)
    return {"status":"RETRIEVAL_MEASURED_NOT_ACCEPTANCE", "cases_sha256":frozen_sha,
            "as_of_kst":index.as_of, "snapshot_sha256":index.snapshot,
            "case_count":len(cases), "topic_count":len({c["topic"] for c in cases}),
            "k":5, "summary":summary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verification-dir", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--cases-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    kb.need(not args.output.exists(), "OUTPUT_EXISTS")
    index = configured_index(refresh_settings(args.verification_dir))
    report = score(index, args.cases.read_bytes(), args.cases_sha256)
    with args.output.open("xb") as stream:
        stream.write(kb.canonical(report))
    print(report["status"], report["case_count"])


if __name__ == "__main__":
    try:
        main()
    except kb.Blocked as error:
        raise SystemExit("STOPPED " + str(error)) from None
    except (ValueError, OSError, KeyError, TypeError, RecursionError):
        raise SystemExit("STOPPED INVALID_LOCAL_INPUT") from None
