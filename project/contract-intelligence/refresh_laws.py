"""Read-only MOLEG refresh. Never activate an unreviewed snapshot."""
import argparse
from datetime import datetime
import getpass
import os
from pathlib import Path
import sys
import tempfile
import time
import warnings
import xml.etree.ElementTree as ET

import legal_kb as kb
from legal_search import snapshot_digest

BASELINE = "4057fae47e7a4103bad6c78f79588c403856970c4cfc6d029939e8ead2a237e4"
BASE_BATCH = "1132692ca5c15bcf8f3e74eeb3e9a74cce60ab3b34267d023f4db9d10e15792a"
DATA = kb.HERE / "data"
EQUIVALENT = ("UNCHANGED", "NON_LEGAL_ONLY")


def today():
    return datetime.now(kb.KST).date().isoformat()


def baseline():
    from legal_snapshots import reviewed_batch
    source = DATA / "initial-20261221"
    kb.need(reviewed_batch("2026-12-21", kb.digest((source / "batch.json").read_bytes())), "BASELINE_BATCH_CHANGED")
    plan, digest, rows = kb.validate_batch(source, kb.HERE / "source_plan.json")
    kb.need(snapshot_digest(plan, digest, rows) == BASELINE, "BASELINE_SNAPSHOT_CHANGED")
    current = {row["law_id"]: (row, rec, version, parts)
               for row, rec, _, version, parts, _ in rows if row["scope"] == "CURRENT"}
    kb.need(len(current) == 12 and len(rows) == 14, "BASELINE_SIZE")
    return current


def xml_content(raw):
    # Compare the entire document, including annexes not indexed by legal_search.
    # Ministry contact details are not provisions. Preserve annexes and all
    # other content, including changes outside the searchable articles.
    root = ET.fromstring(raw)
    info = root.find("기본정보")
    if info is not None:
        for child in list(info):
            if child.tag in ("전화번호", "연락부서"):
                info.remove(child)
    for node in root.iter():
        if len(node) and node.text and not node.text.strip():
            node.text = None
        if node.tail and not node.tail.strip():
            node.tail = None
    return ET.canonicalize(ET.tostring(root, encoding="unicode"))


def compare(old, new, raw=None):
    row, rec, version, parts = new
    base, prior, previous, original = old
    kb.need((row["law_id"], row["kind"], row["scope"]) ==
            (base["law_id"], base["kind"], "CURRENT"), "WRONG_SOURCE")
    kb.need(version["promulgated_on"] == kb.date8(row["promulgated"]), "MISSING_PROMULGATION")
    kb.need(version["revision_kind"] == row["revision_type"], "REVISION_MISMATCH")
    def by_locator(items):
        return {i["locator"]: i["fragment_sha256"] for i in items}
    a, b = by_locator(original), by_locator(parts)
    same_key = kb.version_key(row) == kb.version_key(base)
    same_content = version["content_sha256"] == previous["content_sha256"]
    same_raw = rec["raw_sha256"] == prior["raw_sha256"]
    if not same_key:
        state = "VERSION_CHANGED"
    elif not same_content:
        state = "CONFLICT_SAME_VERSION"
    elif not same_raw and raw is not None and xml_content(raw) == xml_content(
            (DATA / "initial-20261221" / prior["file"]).read_bytes()):
        state = "NON_LEGAL_ONLY"
    else:
        state = "UNCHANGED" if same_raw else "RAW_CHANGED"
    return {"lawId": row["law_id"], "name": row["name"], "state": state,
            "prior": kb.version_key(base), "new": kb.version_key(row),
            "added": sorted(b.keys()-a.keys()), "removed": sorted(a.keys()-b.keys()),
            "modified": sorted(k for k in a.keys() & b.keys() if a[k] != b[k])}


def check_day(day):
    kb.need(today() == day, "KST_DAY_CHANGED")


def refresh(old, secret, folder, report):
    day = report["asOfKst"]
    rows, hashes = [], []
    for source, *_ in old.values():
        report["stage"] = "LIST:" + source["law_id"]
        if rows:
            time.sleep(0.75)
        check_day(day)
        report["listAttempts"] += 1
        row = kb.fetch_current_row(source, day, secret)
        rows.append(row)
        hashes.append(kb.content_hash(row))
        report["lists"].append({"row":row, "rowSha256":hashes[-1], "utc":kb.utc_now()})
        print("LIST_VERIFIED", *kb.version_key(row), flush=True)
    plan = {"baseline_sha":kb.SHA, "as_of_kst":day, "source_evidence_sha256":hashes,
            "source_evidence_kind":"CANONICAL_CURRENT_ROW_V1",
            "scope":"Current versions only, pending review", "versions":rows}
    path = folder / "source_plan.json"
    path.write_bytes(kb.canonical(plan))
    stage = folder / "bodies"

    def before_fetch(row):
        report["stage"] = "BODY:" + row["law_id"]
        check_day(day)
        report["bodyAttempts"] += 1

    time.sleep(0.75)
    kb.need(kb.collect(path, stage, True, secret=secret, before_fetch=before_fetch) == 0,
            "BODY_COLLECTION_STOPPED_SEE_BATCH")
    report["stage"] = "VALIDATE"
    check_day(day)
    verified, digest, batch = kb.validate_batch(stage, path)
    kb.need(verified == plan and len(batch) == len(old), "INCOMPLETE_REFRESH")
    results = [compare(old[row["law_id"]], (row, rec, version, parts), raw)
               for row, rec, raw, version, parts, _ in batch]
    report["comparison"] = results
    report["candidateSnapshot"] = snapshot_digest(verified, digest, batch)
    report["fragments"] = sum(len(item[4]) for item in batch)
    check_day(day)
    if any(r["state"] == "CONFLICT_SAME_VERSION" for r in results):
        report["status"] = "QUARANTINED_CONTENT_CONFLICT"
    elif any(r["state"] not in EQUIVALENT for r in results):
        report["status"] = "CHANGES_REQUIRE_REVIEW"
    else:
        report["status"] = "SOURCES_MATCH_DB_CHECK_REQUIRED"
    for r in results:
        print(r["lawId"], r["state"], "changed locators", sum(len(r[k]) for k in ("added","removed","modified")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check-only", action="store_true")
    modes.add_argument("--confirmed-approval", action="store_true")
    args = parser.parse_args()
    old = baseline()
    print("BASELINE_VERIFIED 12 current, 2 historical. Snapshot:", BASELINE, flush=True)
    if args.check_only:
        return 0
    secret = os.getenv("LAW_API_OC","").strip()
    if not secret and sys.stdin.isatty():
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                secret = getpass.getpass("LAW_API_OC (hidden): ").strip()
            except (getpass.GetPassWarning, EOFError, OSError):
                print("BLOCKED_API HIDDEN_INPUT_UNAVAILABLE, attempts=0")
                return 1
    if not secret or not secret.isprintable() or any(c.isspace() for c in secret) or secret.startswith(
            ("glpat-", "sk-", "https://", "http://")):
        print("BLOCKED_API LAW_API_OC_MISSING_OR_INVALID, attempts=0")
        return 1
    _, report = acquire(old, secret)
    return int(report["status"] != "SOURCES_MATCH_DB_CHECK_REQUIRED")


def acquire(old, secret):
    day = today()
    folder = Path(tempfile.mkdtemp(prefix="law-refresh-"+day+"-", dir=DATA))
    report = {"asOfKst":day, "baseline":BASELINE, "status":"BLOCKED_API", "stage":"PREFLIGHT",
              "started":kb.utc_now(), "listAttempts":0, "bodyAttempts":0, "lists":[], "activated":False}
    try:
        refresh(old, secret, folder, report)
    except (Exception, KeyboardInterrupt) as exc:
        report["status"] = "BLOCKED_API"
        report["error"] = str(exc) if isinstance(exc,kb.Blocked) else type(exc).__name__
    finally:
        report["finished"] = kb.utc_now()
        (folder/"report.json").write_bytes(kb.canonical(report))
    print(report["status"], report["stage"], report.get("error",""),
          "attempts", report["listAttempts"]+report["bodyAttempts"], "report", folder/"report.json")
    return folder, report


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Exception, KeyboardInterrupt) as exc:
        print("STOPPED", str(exc) if isinstance(exc,kb.Blocked) else type(exc).__name__)
        sys.exit(1)
