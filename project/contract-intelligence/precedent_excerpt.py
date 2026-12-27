"""Only independently checked public judgment fragments may enter the review schema."""
import json

import legal_kb as kb
import verify_contract_cases as cases

REVIEW_SHA = "439c5f935af3bb803f8a1b4f101dae8cb9055375a5922672676ca050df587fbf"
COLUMNS = ("case_id", "report_sha256", "review_sha256", "source_url", "locator",
           "excerpt", "excerpt_sha256", "privacy_review", "applicability", "later_decisions")
USE = "USE ddalkkak_precedent_review;\n"


def prepare(path):
    with path.open("rb") as source:
        raw = source.read(65537)
    # Pin the entire review, including the exact links and citation relationships.
    kb.need(kb.digest(raw) == REVIEW_SHA, "UNREVIEWED_EXCERPTS")
    records = json.loads(raw)
    kb.need([item["caseNo"] for item in records] == list(cases.CASES), "CASE_SET_MISMATCH")
    rows = []
    for item in records:
        serial = cases.CASES[item["caseNo"]][2]
        url = "https://www.law.go.kr/LSW/precInfoP.do?precSeq=" + serial
        kb.need(item["caseId"] == serial and item["source"] == url, "WRONG_PUBLIC_SOURCE")
        excerpt = item["excerpt"]
        rows.append((serial, cases.REPORT_SHA256, REVIEW_SHA, url, item["locator"], excerpt,
                     kb.digest(excerpt.encode()), item["privacy"], item["conditions"],
                     kb.canonical(item["later"]).decode()))
    values = ",\n".join(kb.sql_tuple(*row) for row in rows)
    equal = " AND ".join(f"{key}=VALUES({key})" for key in COLUMNS)
    batch = (USE + "SET SESSION sql_mode='STRICT_ALL_TABLES';\nSTART TRANSACTION;\n"
             f"INSERT INTO precedent_excerpt ({','.join(COLUMNS)}) VALUES {values}\n"
             f"ON DUPLICATE KEY UPDATE case_id=IF({equal},case_id,NULL);\nCOMMIT;\n")
    return batch.encode(), rows


def verify(sql, rows):
    fields = ",".join("e." + key for key in COLUMNS)
    query = (USE + f"SELECT {fields} FROM precedent_excerpt e JOIN precedent_observation o "
             "USING (case_id,report_sha256) WHERE NOT e.allow_rag AND NOT o.allow_rag "
             "AND e.excerpt_sha256=SHA2(e.excerpt,256) ORDER BY e.case_id")
    actual = []
    for line in sql(query.encode()).splitlines():
        *values, later = line.split("\t")
        actual.append((*values, kb.canonical(json.loads(later)).decode()))
    kb.need(actual == sorted(rows), "EXCERPT_READBACK_MISMATCH")
    for change in ("allow_rag=1", "excerpt='changed'"):
        try:
            sql((USE + "UPDATE precedent_excerpt SET " + change).encode())
        except RuntimeError as error:
            if "3819" not in str(error):
                raise
        else:
            raise kb.Blocked("EXCERPT_GUARD_MISSING")
