"""Verify selected Supreme Court decisions via MOLEG. No model, database or activation."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import urllib.parse
import warnings
from xml.etree import ElementTree as ET

import legal_kb as kb

# Case number, date, normalized title, official ID, review scope.
CASES = {
    "95다7932": ("19960730", "물품대금등", "113983", "SOFTWARE_PARTIAL_COMPLETION"),
    "97다45259": ("19980313", "채무부존재확인", "116435", "SOFTWARE_PAYMENT_BASIS"),
    "2013다206221": ("20130926", "물품대금", "172629", "PROGRAM_SUPPLY"),
    "2022다289174": ("20230330", "용역비", "234451", "NON_SOFTWARE_COMPARISON"),
}
LIMIT = 2 * len(CASES)

# 2026-12-22 first complete DRF observation. A text change requires fresh review.
REPORT_SHA256 = "61469864a169860cb3c99fabb9577f35fbfbfe5e604c70761f0feb969e1a0f70"
BODY_OBSERVATIONS = {
    "95다7932": (2316, "2452cc4ff0a0307991d66b60354ea82d3d063f8446aa9a85e39dc2dcba2cdbb1"),
    "97다45259": (6977, "c8acdbefde1bd4e18216acdd94643a550dc38b436a4917d2fc1ac23feb4f4676"),
    "2013다206221": (1370, "6e64103eff4ddb83849d77232956b475e47aaef500af7edad0f6f6f96b56424e"),
    "2022다289174": (5293, "c60d74348a3f244ab093bc66d2c93e326610530b3c086b574e4de90efe579152"),
}


def changed_bodies(rows):
    return [r["caseNo"] for r in rows
            if (r["bodyChars"], r["bodyTextSha256"]) != BODY_OBSERVATIONS[r["caseNo"]]]


def check_baseline(path):
    with path.open("rb") as file:
        raw = file.read(65537)
    kb.need(kb.digest(raw) == REPORT_SHA256, "REPORT_HASH_MISMATCH")
    report = json.loads(raw)
    kb.need(report["status"] == "PRECEDENTS_REVIEW_REQUIRED" and report["stage"] == "DONE"
            and report["allowRag"] is False and report["attempts"] == LIMIT and report["notFound"] == []
            and report["queryMode"] == "SINGLE_NB_V2" and report["lookups"] == [
                {"caseNo": n, "result": "MATCH", "returned": 1} for n in CASES
            ], "BASELINE_STATUS_MISMATCH")
    rows = report["cases"]
    kb.need([r["caseNo"] for r in rows] == list(CASES), "BASELINE_CASES_MISMATCH")
    for row in rows:
        day, _, case_id, scope = CASES[row["caseNo"]]
        kb.need(row["caseId"] == case_id and row["decided"] == day and row["scope"] == scope
                and row["source"] == "https://www.law.go.kr/LSW/precInfoP.do?mode=0&precSeq=" + case_id
                and row["status"] == "IDENTITY_CHECKED_REVIEW_REQUIRED", "BASELINE_IDENTITY_MISMATCH")
    kb.need(set(BODY_OBSERVATIONS) == set(CASES) and not changed_bodies(rows), "BASELINE_BODY_MISMATCH")


def xml(raw):
    kb.need(0 < len(raw) <= kb.MAX_BYTES and b"\x00" not in raw and
            b"<!DOCTYPE" not in raw.upper() and b"<!ENTITY" not in raw.upper(), "UNSAFE_XML")
    try:
        return ET.fromstring(raw.decode("utf-8-sig"))
    except (ET.ParseError, UnicodeError, ValueError):
        raise kb.Blocked("INVALID_XML") from None


def field(node, key):
    values = node.findall(key)
    kb.need(len(values) == 1, "CASE_FIELD_MISSING_OR_REPEATED")
    value = "".join(values[0].itertext()).strip()
    kb.need(value, "EMPTY_CASE_FIELD")
    return value


def case_number(row):
    return "".join(field(row, "사건번호").split())


def identity(row, number, key):
    day, title, expected, _ = CASES[number]
    case_id = field(row, key)
    kb.need(case_id == expected, "CASE_ID_MISMATCH")
    kb.need(field(row, "법원명") == "대법원" and case_number(row) == number,
            "COURT_OR_NUMBER_MISMATCH")
    kb.need(re.sub(r"[.\s-]", "", field(row, "선고일자")) == day, "DECISION_DATE_MISMATCH")
    kb.need("".join(field(row, "사건명").split()) == title, "CASE_TITLE_MISMATCH")
    return case_id


def listing(raw, number):
    # Never store the list response or provider links, which can echo OC.
    root = xml(raw)
    rows = root.findall("prec")
    kb.need(root.tag == "PrecSearch" and not any(
        node.tag.lower() in {"error", "errorcode", "errormsg", "errmsg"} for node in root
    ) and field(root, "totalCnt") == str(len(rows)), "INVALID_LIST")
    match = None
    for row in rows:
        if case_number(row) != number:
            continue
        kb.need(match is None, "DUPLICATE_CASE")
        match = identity(row, number, "판례일련번호")
    return match, len(rows)


def detail(raw, number, case_id, secret):
    root = xml(raw)
    kb.need(root.tag == "PrecService", "INVALID_CASE_RESPONSE")
    kb.need(identity(root, number, "판례정보일련번호") == case_id, "BODY_ID_MISMATCH")
    body = field(root, "판례내용")
    kb.check_credential(body, secret)
    plain = re.sub(r"<[^>]*>|\s+", "", body)
    kb.need(len(plain) >= 100, "INCOMPLETE_BODY")
    day, _, _, scope = CASES[number]
    return {"caseNo": number, "caseId": case_id, "decided": day, "scope": scope,
            "source": "https://www.law.go.kr/LSW/precInfoP.do?mode=0&precSeq=" + case_id,
            "bodyTextSha256": kb.digest(body.encode("utf-8")), "bodyChars": len(body),
            "softwareTerms": [s for s in ("소프트웨어", "프로그램", "전산시스템") if s in plain],
            "checkedAt": kb.utc_now(), "status": "IDENTITY_CHECKED_REVIEW_REQUIRED"}


def verify(secret, report):
    def request(endpoint, **query):
        kb.need(report["attempts"] < LIMIT, "CALL_LIMIT")
        if report["attempts"]:
            time.sleep(0.7)
        url = "https://www.law.go.kr/DRF/" + endpoint + "?" + urllib.parse.urlencode(
            {"target": "prec", "type": "XML", **query})
        report["attempts"] += 1
        return kb._request_xml(url, secret)

    report["lookups"] = []
    report["notFound"] = []
    found = {}
    for number in CASES:
        report["stage"] = "LIST:" + number
        case_id, count = listing(request("lawSearch.do", nb=number, display=20), number)
        if case_id is None:
            report["notFound"].append(number)
            result = "NUMBER_MISMATCH" if count else "EMPTY_LIST"
        else:
            kb.need(case_id not in found.values(), "DUPLICATE_CASE")
            found[number] = case_id
            result = "MATCH"
        report["lookups"].append({"caseNo": number, "returned": count, "result": result})
        print("LIST", number, "returned", count, result, flush=True)
    for number, case_id in found.items():
        report["stage"] = "BODY:" + number
        row = detail(request("lawService.do", ID=case_id), number, case_id, secret)
        kb.check_credential(kb.canonical(row).decode("utf-8"), secret)
        report["cases"].append(row)
        print("IDENTITY_CHECKED", number, case_id, flush=True)
    report["changedBodies"] = changed_bodies(report["cases"])
    report["stage"] = "DONE"
    if report["notFound"]:
        report["status"] = "COVERAGE_GAP"
    elif report["changedBodies"]:
        report["status"] = "SOURCE_CHANGED_REVIEW_REQUIRED"
    else:
        report["status"] = "PRECEDENTS_REVIEW_REQUIRED"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--confirmed-approval", action="store_true")
    mode.add_argument("--check-baseline", type=Path, help="Check the pinned local report without network access")
    args = parser.parse_args()
    if args.check_baseline is not None:
        try:
            check_baseline(args.check_baseline)
        except (OSError, kb.Blocked) as exc:
            print("BASELINE_REJECTED", str(exc) if isinstance(exc, kb.Blocked) else type(exc).__name__)
            return 1
        print("BASELINE_REPORT_MATCH", len(CASES), "allowRag=false", "networkCalls=0")
        return 0
    secret = os.getenv("LAW_API_OC", "").strip()
    if not secret and sys.stdin.isatty():
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                secret = getpass.getpass("LAW_API_OC (hidden): ").strip()
            except (EOFError, OSError, getpass.GetPassWarning, KeyboardInterrupt):
                secret = ""
    if not secret or not secret.isprintable() or any(c.isspace() for c in secret) or secret.startswith(
            ("sk-", "glpat-", "http:", "https:")):
        print("BLOCKED_API LAW_API_OC_MISSING_OR_INVALID attempts=0")
        return 1
    data = kb.HERE / "data"
    data.mkdir(exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix="precedents-", dir=data)) / "report.json"
    report = {"status": "BLOCKED_API", "stage": "PREFLIGHT", "attempts": 0, "cases": [],
              "queryMode": "SINGLE_NB_V2", "allowRag": False, "started": kb.utc_now()}
    try:
        verify(secret, report)
    except (Exception, KeyboardInterrupt) as exc:
        report["error"] = str(exc) if isinstance(exc, kb.Blocked) else type(exc).__name__
    report["finished"] = kb.utc_now()
    with path.open("xb") as output:
        output.write(kb.canonical(report))
    print(report["status"], report["stage"], report.get("error", ""), "attempts", report["attempts"],
          "verified", len(report["cases"]), "report", path)
    return int(report["status"] != "PRECEDENTS_REVIEW_REQUIRED")


if __name__ == "__main__":
    sys.exit(main())
