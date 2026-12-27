"""Import the reviewed ministry inventory without any contract text."""
import json
from datetime import datetime, timezone

import audit_standard_forms as forms
import legal_kb as kb

AUDIT_SHA = "6c5ecdf8127d4364d3a321edf36350032a4eace50b59d2b25d26bb5fb70b26ac"
COLUMNS = ("audit_sha256", "ordinal_no", "form_name", "source_url", "checked_utc",
           "local_sha256", "association_sha256", "ministry_hwp_sha256",
           "ministry_hwpx_sha256", "comparison", "rights_code")
METRICS = ("sameFile", "tag67Equal", "numberedChanges", "hwpParas", "hwpxParas",
           "hwpOnly", "hwpxOnly", "inserts", "deletes")
USE = "USE ddalkkak_legal;\n"


def prepare(path):
    record = json.loads(forms.pinned(path, AUDIT_SHA))
    kb.need([item["ordinal"] for item in record["forms"]] == list(range(1, 7)), "WRONG_FORM_SET")
    stamp = datetime.fromisoformat(record["checkedUtc"]).astimezone(timezone.utc)
    rows = []
    for item, name, pair in zip(record["forms"], forms.hwp.NAMES, forms.PAIRS, strict=True):
        local, other = pair
        kb.need(item["sameFile"] == (item["hwpSha"] == local), "FORM_HASH_CONFLICT")
        comparison = {field: item[field] for field in METRICS}
        rows.append((AUDIT_SHA, item["ordinal"], name, record["source"],
                     stamp.replace(tzinfo=None).isoformat(" ", "microseconds"),
                     local, other or local, item["hwpSha"], item["hwpxSha"],
                     kb.canonical(comparison).decode(), "KOGL_4_NO_AI_TRAINING"))
    values = ",\n".join(kb.sql_tuple(*row) for row in rows)
    equal = " AND ".join(f"{field}=VALUES({field})" for field in COLUMNS)
    batch = (USE + "SET SESSION sql_mode='STRICT_ALL_TABLES';\nSTART TRANSACTION;\n"
             f"INSERT INTO standard_form_audit ({','.join(COLUMNS)}) VALUES {values}\n"
             f"ON DUPLICATE KEY UPDATE ordinal_no=IF({equal},ordinal_no,NULL);\nCOMMIT;\n")
    return batch.encode(), rows


def verify(sql, rows):
    flags = ("latest_confirmed", "allow_rag", "allow_training", "allow_rewrite")
    query = USE + f"SELECT {','.join(COLUMNS + flags)} FROM standard_form_audit ORDER BY ordinal_no"
    actual = []
    for line in sql(query.encode()).splitlines():
        fields = line.split("\t")
        fields[9] = kb.canonical(json.loads(fields[9])).decode()
        actual.append(fields)
    kb.need(actual == [list(map(str, row)) + ["0"] * len(flags) for row in rows],
            "FORM_READBACK_MISMATCH")
    for flag in flags:
        try:
            sql((USE + f"UPDATE standard_form_audit SET {flag}=1").encode())
        except RuntimeError as error:
            if "3819" not in str(error):
                raise
        else:
            raise kb.Blocked("FORM_POLICY_NOT_ENFORCED")
