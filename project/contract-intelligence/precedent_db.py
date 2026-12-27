"""Build an offline MySQL development bundle from pinned law and case evidence."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import time

from isolated_payment_db import fresh_mysql
import legal_kb as kb
from legal_search import load_snapshot, snapshot_digest, snapshot_query
import precedent_excerpt
import refresh_laws
import standard_form_db
import verify_contract_cases as cases
from verify_law_refresh import counts, TABLES

SNAPSHOT = "46dd655e36d6a7d7290077fe81486fb90790a9b3339267032801f976b94cae46"
COLUMNS = ("case_id", "case_no", "court", "decided_on", "review_scope", "source_url",
           "body_sha256", "body_chars", "checked_at_utc", "report_sha256")
FIELDS = set("caseId caseNo decided scope source bodyTextSha256 bodyChars checkedAt softwareTerms status".split())
USE_REVIEW = "USE ddalkkak_precedent_review;\n"


def encode_rows(rows):
    kb.need([row["caseNo"] for row in rows] == list(cases.CASES), "CASE_SET_MISMATCH")
    result = []
    for row in rows:
        number = row["caseNo"]
        day, _, serial, scope = cases.CASES[number]
        source = "https://www.law.go.kr/LSW/precInfoP.do?mode=0&precSeq=" + serial
        kb.need(set(row) == FIELDS and row["caseId"] == serial and row["decided"] == day
                and row["scope"] == scope and row["source"] == source
                and row["status"] == "IDENTITY_CHECKED_REVIEW_REQUIRED", "CASE_METADATA_MISMATCH")
        length, digest = cases.BODY_OBSERVATIONS[number]
        kb.need((row["bodyChars"], row["bodyTextSha256"]) == (length, digest), "BODY_CHANGED")
        stamp = datetime.fromisoformat(row["checkedAt"])
        kb.need(stamp.tzinfo is not None, "MISSING_TIMEZONE")
        checked = stamp.astimezone(timezone.utc).replace(tzinfo=None).isoformat(" ", "microseconds")
        result.append((serial, number, "대법원", datetime.strptime(day, "%Y%m%d").date().isoformat(),
                       scope, source, digest, length, checked, cases.REPORT_SHA256))
    return result


def import_sql(path):
    with path.open("rb") as stream:
        raw = stream.read(65537)
    kb.need(kb.digest(raw) == cases.REPORT_SHA256, "REPORT_HASH_MISMATCH")
    report = json.loads(raw)
    kb.need(report["allowRag"] is False and report["status"] == "PRECEDENTS_REVIEW_REQUIRED",
            "INVALID_REVIEW_STATE")
    rows = encode_rows(report["cases"])
    # Reject conflicting rows even on a retry. The strict NOT NULL failure rolls back the batch.
    equal = " AND ".join(f"{key}=VALUES({key})" for key in COLUMNS)
    values = ",\n".join(kb.sql_tuple(*row) for row in rows)
    statement = (USE_REVIEW + "SET SESSION sql_mode='STRICT_ALL_TABLES';\nSTART TRANSACTION;\n"
                 f"INSERT INTO precedent_observation ({','.join(COLUMNS)}) VALUES {values}\n"
                 f"ON DUPLICATE KEY UPDATE case_id=IF({equal} AND raw_xml_sha256 IS NULL,case_id,NULL);\n"
                 "COMMIT;\n")
    return statement.encode(), rows


def verify_review(sql, expected):
    query = (USE_REVIEW + f"SELECT {','.join(COLUMNS)},raw_xml_sha256 IS NULL,allow_rag "
             "FROM precedent_observation ORDER BY case_id;")
    actual = sql(query.encode()).splitlines()
    kb.need(actual == sorted("\t".join(map(str, row)) + "\t1\t0" for row in expected),
            "REVIEW_READBACK_MISMATCH")
    for change in ("allow_rag=1", "body_chars=0"):
        try:
            sql((USE_REVIEW + "UPDATE precedent_observation SET " + change).encode())
        except RuntimeError as error:
            if "3819" not in str(error):
                raise
        else:
            raise kb.Blocked("INVALID_REVIEW_UPDATE_ALLOWED")


def build(initial, refresh, report, review=None, forms_audit=None):
    batch, expected = import_sql(report)
    if review is not None:
        excerpt_batch, excerpt_rows = precedent_excerpt.prepare(review)
    if forms_audit is not None:
        form_batch, form_rows = standard_form_db.prepare(forms_audit)
    base = initial, kb.HERE / "source_plan.json"
    current = refresh / "bodies", refresh / "source_plan.json"
    for inputs, pin in ((base, refresh_laws.BASELINE), (current, SNAPSHOT)):
        kb.need(snapshot_digest(*kb.validate_batch(*inputs)) == pin, "UNEXPECTED_LAW_SNAPSHOT")
    data = kb.HERE / "data"
    data.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="legal-review-", dir=data))
    print("OUTPUT", out, flush=True)
    for name in ("schema.sql", "precedent_schema.sql"):
        (out / name).write_bytes((kb.HERE / name).read_bytes())
    kb.export_sql(*base, out / "initial.sql")
    kb.export_sql(*current, out / "refresh.sql")
    (out / "observations.sql").write_bytes(batch)
    if review is not None:
        (out / "precedent_excerpt.sql").write_bytes((kb.HERE / "precedent_excerpt.sql").read_bytes())
        (out / "excerpts.sql").write_bytes(excerpt_batch)
    if forms_audit is not None:
        (out / "standard_form_schema.sql").write_bytes((kb.HERE / "standard_form_schema.sql").read_bytes())
        (out / "form_audit.sql").write_bytes(form_batch)
    env = {k: v for k, v in os.environ.items() if k.upper() in
           {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH", "COMSPEC"}}
    with tempfile.TemporaryDirectory(prefix="review-mysql-", dir=data) as tmp:
        with fresh_mysql(Path(tmp), env) as (sql, _):
            for name in ("schema.sql", "initial.sql", "refresh.sql", "precedent_schema.sql"):
                sql((out / name).read_bytes())
            for _ in range(2):
                sql(batch)
                verify_review(sql, expected)
            if review is not None:
                sql((out / "precedent_excerpt.sql").read_bytes())
                for _ in range(2):
                    sql(excerpt_batch)
                    precedent_excerpt.verify(sql, excerpt_rows)
            if forms_audit is not None:
                sql((out / "standard_form_schema.sql").read_bytes())
                for _ in range(2):
                    sql(form_batch)
                    standard_form_db.verify(sql, form_rows)
            totals = counts(sql)
            kb.need(totals == (12, 14, 14, 14225, 2, 24, 2), "LAW_COUNTS_CHANGED")
            kb.need(sql(b"USE ddalkkak_legal; SELECT COUNT(*) FROM legal_source_observation "
                        b"WHERE SHA2(raw_xml,256) <> raw_sha256;") == "0", "LAW_SOURCE_CHANGED")
            export = out / "snapshot-db.hex"
            export.write_bytes(sql(snapshot_query(SNAPSHOT).encode()).encode("ascii") + b"\n")
            pin, day, articles, _ = load_snapshot(export, *current)
            kb.need(pin == SNAPSHOT and len(articles) == 2500, "LAW_READBACK_MISMATCH")
        time.sleep(2)
    result = dict(status="REVIEW_METADATA_VERIFIED", mysql="8.0.46", snapshot=pin, asOfKst=day,
                  counts=dict(zip(TABLES, totals)), articles=len(articles), precedents=len(expected),
                  reportSha256=cases.REPORT_SHA256, rawPrecedents=0, allowRag=False,
                  finished=kb.utc_now(), files={p.name: kb.digest(p.read_bytes()) for p in out.iterdir()})
    if review is not None:
        result.update(status="REVIEW_EXCERPTS_VERIFIED", excerptCount=len(excerpt_rows),
                      reviewSha256=precedent_excerpt.REVIEW_SHA)
    if forms_audit is not None:
        result.update(formAudit="FORM_METADATA_VERIFIED", formCount=len(form_rows),
                      formAuditSha256=standard_form_db.AUDIT_SHA, rawForms=0,
                      allowFormTraining=False, allowFormRewrite=False, latestFormsConfirmed=False)
    (out / "verification.json").write_bytes(kb.canonical(result))
    print(result["status"], totals, len(articles), len(expected), "allowRag=false")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("--initial", "--refresh", "--report"):
        parser.add_argument(option, type=Path, required=True)
    parser.add_argument("--review", type=Path, help="Pinned public excerpts for review only")
    parser.add_argument("--forms-audit", type=Path, help="Reviewed ministry inventory only")
    args = parser.parse_args()
    build(args.initial, args.refresh, args.report, args.review, args.forms_audit)
