"""Offline verification for unchanged MOLEG snapshots. Does not activate a service pin."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
import time

import clause_review
from evaluate_retrieval import evaluate
from isolated_payment_db import fresh_mysql, legal_mysql
import legal_kb as kb
from legal_review_basis import TOPICS, topic_candidates
from legal_search import LegalSearch, load_snapshot, snapshot_digest, snapshot_query
from payment_timing import timing_fragment
import refresh_laws as refresh


def verify_sources(folder):
    old = refresh.baseline()
    report = json.loads((folder / "report.json").read_bytes())
    plan, digest, rows = kb.validate_batch(folder / "bodies", folder / "source_plan.json")
    snapshot = snapshot_digest(plan, digest, rows)
    day = plan["as_of_kst"]
    kb.need(report["status"] == "SOURCES_MATCH_DB_CHECK_REQUIRED" and report["stage"] == "VALIDATE"
            and report["activated"] is False and report["baseline"] == refresh.BASELINE
            and report["candidateSnapshot"] == snapshot and report["asOfKst"] == day
            and plan.get("source_evidence_kind") == "CANONICAL_CURRENT_ROW_V1", "UNVERIFIED_REFRESH")
    kb.need(report["listAttempts"] == report["bodyAttempts"] == len(rows) == len(old)
            == len(report["lists"]) == len(plan["source_evidence_sha256"])
            and [r["law_id"] for r, *_ in rows] == list(old), "INCOMPLETE_REFRESH")
    comparisons = []
    timestamps = [report["started"]]
    for (row, rec, raw, version, parts, _), entry, sha in zip(rows, report["lists"], plan["source_evidence_sha256"]):
        kb.need(entry["row"] == row and entry["rowSha256"] == sha == kb.content_hash(row), "LIST_ROW_CHANGED")
        timestamps.append(entry["utc"])
        comparisons.append(refresh.compare(old[row["law_id"]], (row, rec, version, parts), raw))
    timestamps.extend(rec["fetched_at_utc"] for _, rec, *_ in rows)
    timestamps.append(report["finished"])
    dates = [datetime.fromisoformat(t) for t in timestamps]
    kb.need(all(d.tzinfo and d.astimezone(kb.KST).date().isoformat() == day for d in dates)
            and dates == sorted(dates), "WRONG_COLLECTION_DATE")
    kb.need(report["fragments"] == sum(len(r[4]) for r in rows)
            and kb.canonical(report["comparison"]) == kb.canonical(comparisons)
            and all(c["state"] in refresh.EQUIVALENT and not any(c[k] for k in ("added", "removed", "modified"))
                    for c in comparisons), "REVIEW_CHANGES_FIRST")
    return snapshot, day


TABLES = ("document", "version", "source_observation", "fragment", "snapshot", "snapshot_version", "import_batch")


def counts(sql):
    query = "USE ddalkkak_legal; SELECT " + ",".join("(SELECT COUNT(*) FROM legal_" + t + ")" for t in TABLES)
    return tuple(map(int, sql(query.encode()).split()))


def database(folder, out, snapshot, *, baseline_stage=None):
    env = {k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","TEMP","TMP","PATH","COMSPEC"}}
    base = baseline_stage or refresh.DATA / "initial-20261221", kb.HERE / "source_plan.json"
    new = folder / "bodies", folder / "source_plan.json"
    old_hashes = {r["raw_sha256"] for r in json.loads((base[0]/"batch.json").read_bytes())["versions"]}
    new_hashes = {r["raw_sha256"] for r in json.loads((new[0]/"batch.json").read_bytes())["versions"]}
    with tempfile.TemporaryDirectory(prefix="law-mysql-", dir=os.getenv("CONTRACT_VERIFY_TMP") or refresh.DATA) as tmp:
        run = Path(tmp)
        first, second = run / "baseline.sql", run / "refresh.sql"
        kb.export_sql(*base, first)
        kb.export_sql(*new, second)
        with fresh_mysql(run, env) as (sql, _):
            sql((kb.HERE / "schema.sql").read_bytes())
            sql(first.read_bytes())
            kb.need(counts(sql) == (12,14,14,14225,1,12,1), "BASE_DB_COUNTS")
            for _ in range(2):
                sql(second.read_bytes())
                actual = counts(sql)
                kb.need(actual == (12,14,len(old_hashes | new_hashes),14225,2,24,2), "REFRESH_DB_COUNTS")
            kb.need(sql(b"USE ddalkkak_legal; SELECT COUNT(*) FROM legal_source_observation "
                        b"WHERE SHA2(raw_xml,256) <> raw_sha256;") == "0", "DB_RAW_HASH_MISMATCH")
            exports = []
            for pin, inputs, dest in ((refresh.BASELINE, base, out / "baseline.hex"),
                                      (snapshot, new, out / "snapshot-db.hex")):
                dest.write_bytes(sql(snapshot_query(pin).encode()).encode("ascii") + b"\n")
                loaded, day, articles, excluded = load_snapshot(dest, *inputs)
                kb.need(loaded == pin, "WRONG_DB_SNAPSHOT")
                exports.append((loaded, day, articles, excluded))
            print("ISOLATED_DB_REIMPORT_VERIFIED", actual, flush=True)
        # Windows may hold handles briefly after the server has stopped.
        time.sleep(2)
    return dict(zip(TABLES, actual)), exports


def citations(index):
    topics = []
    for topic in TOPICS:
        result = topic_candidates(index, topic, index.as_of)
        kb.need(result["snapshot_sha256"] == index.snapshot and result["as_of_kst"] == index.as_of
                and result["candidates"], "MISSING_TOPIC_CANDIDATES")
        topics.append({"topic":topic, "candidates":result["candidates"]})
    packet = {"topics":topics}
    refs = {}
    for task in clause_review.RULES:
        _, ref = clause_review.select_evidence(packet, task)
        if ref:
            refs[task] = ref
    _, refs["DISPUTE_2"] = clause_review.select_evidence(packet, "DISPUTE", second=True)
    payments = [f for t in topics if t["topic"] == "PAYMENT" for a in t["candidates"]
                if a["citation_id"] == "001706:665" for f in a["fragments"]
                if f["locator"] == "A0665.00/P0001" and f["node_kind"] == "PARAGRAPH"
                and f["official_label"] == "①" and timing_fragment(f["original_text"])
                and f["fragment_sha256"] == kb.content_hash({k:v for k,v in f.items() if k != "fragment_sha256"})]
    kb.need(len(payments) == 1, "PAYMENT_REFERENCE_MISSING")
    refs["PAYMENT"] = {"citationId":"001706:665", "locator":payments[0]["locator"],
                       "fragmentSha256":payments[0]["fragment_sha256"]}
    wrong_day = index.retrieve(TOPICS["PAYMENT"][0], as_of="1900-01-01")
    kb.need(wrong_day["reason"] == "UNVERIFIED_AS_OF" and not wrong_day["candidates"], "STALE_SEARCH_ACCEPTED")
    return refs


def verify(folder):
    return verify_index(folder, *verify_sources(folder))


def verify_index(folder, snapshot, day, *, baseline_stage=None):
    print("REFRESH_EVIDENCE_VERIFIED", day, snapshot, flush=True)
    out = Path(tempfile.mkdtemp(prefix="verification-", dir=folder))
    print("OUTPUT", out, flush=True)
    totals, (prior, current) = database(folder, out, snapshot, baseline_stage=baseline_stage)
    index = LegalSearch(*current[:3])
    previous = LegalSearch(*prior[:3])
    kb.need([a.key for a in index.articles] == [a.key for a in previous.articles],
            "ARTICLE_EFFECTIVITY_CHANGED")
    kb.need((index.snapshot, index.as_of) == (snapshot, day), "WRONG_SEARCH_INDEX")
    cases = (kb.HERE / "retrieval_dev_cases.json").read_bytes()
    labels = json.loads(cases)["cases"]
    rows, metrics = evaluate(index, labels, 5)
    refs = citations(index)
    kb.need(rows == evaluate(previous, labels, 5)[0] and refs == citations(previous),
            "REVIEW_RETRIEVAL_OR_CITATION_DRIFT")
    report = {"status":"ISOLATED_DB_AND_CITATIONS_VERIFIED", "activated":False,
              "snapshot":snapshot, "asOfKst":day, "mysql":legal_mysql()[1], "counts":totals,
              "articleCount":len(index.articles), "excluded":current[3], "references":refs,
              "comparedTo":prior[0], "rankingsAndReferencesUnchanged":True,
              "developmentOnly":True, "casesSha256":kb.digest(cases), "metricsAt5":metrics,
              "results":rows, "finished":kb.utc_now()}
    (out / "verification.json").write_bytes(kb.canonical(report))
    print(report["status"], "articles", len(index.articles), "references", len(refs), metrics)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        verify(args.folder.resolve())
    except kb.Blocked as exc:
        raise SystemExit("STOPPED " + str(exc)) from None
    except Exception as exc:
        raise SystemExit("STOPPED " + type(exc).__name__) from None
