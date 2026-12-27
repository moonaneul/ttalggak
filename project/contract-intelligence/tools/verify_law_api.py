"""One-time, read-only API coverage probe. Uses LAW_API_OC; never prints it.

Run on the API-approved development PC. No package dependencies, writes only
the sanitized evidence JSON next to this script, and never modifies Git/DB.
This is not a legal applicability determination or a production collector.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path


KST = timezone(timedelta(hours=9))
BASE = "https://www.law.go.kr/DRF/"
MAX_CALLS = 30
MAX_BYTES = 24 * 1024 * 1024
OUT = Path(__file__).resolve().with_name("law_api_evidence.json")
SHA = "d47743e9d31632a83ca6af64c5f0d9799475115d"

# These are candidate sources and article selectors, not claims of legal
# applicability. The retrieved titles and text must be reviewed separately.
CANDIDATES = {
    "민법": [390, 393, 398, 536, 543, 544, 548, 551, 664, 665, 667, 668, 673],
    "저작권법": [9, 10, 45, 46],
    "개인정보 보호법": [15, 17, 18, 21, 26, 29],
    "부정경쟁방지 및 영업비밀보호에 관한 법률": [2, 10, 11],
    "하도급거래 공정화에 관한 법률": [2, 3, 4, 8, 9, 13, 16],
    "소프트웨어 진흥법": [2, 43, 45, 47, 48, 49, 50],
    "약관의 규제에 관한 법률": [2, 3, 6, 7, 8, 9],
    "전자문서 및 전자거래 기본법": [4, 5, 6],
    "전자서명법": [3],
    "민사소송법": [29],
}


class Blocked(Exception):
    pass


class RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def now():
    return datetime.now(KST).isoformat(timespec="seconds")


def value(node, tag):
    if node is None:
        return ""
    child = node.find(tag)
    return "".join(child.itertext()).strip() if child is not None else ""


def numeric_equal(a, b):
    return str(a).isdigit() and str(b).isdigit() and int(a) == int(b)


def date_field(v):
    if not re.fullmatch(r"\d{8}", v):
        return False
    try:
        datetime.strptime(v, "%Y%m%d")
        return True
    except ValueError:
        return False


def normalized(v):
    return re.sub(r"\s+", "", v)


def need(condition, message):
    if not condition:
        raise Blocked(message)


class Probe:
    def __init__(self, secret):
        self.secret = secret
        self.calls = []
        self.opener = urllib.request.build_opener(RejectRedirect())
        self.stage = "initialization"
        self.report = {
            "started_kst": now(),
            "baseline_sha": SHA,
            "provider": "법제처 국가법령정보 공동활용",
            "status": "RUNNING",
            "request_limit": MAX_CALLS,
            "approval_confirmation": "operator confirmed before run; not independently verified from account",
            "actual_api_calls": self.calls,
            "laws": {},
            "history": {},
            "precedents": {},
            "coverage_limit": "법률 조항의 실제 적용 여부와 완전성, 표준계약서 권리/버전은 별도 검토 필요",
        }

    def get(self, label, endpoint, **params):
        self.stage = label
        need(len(self.calls) < MAX_CALLS, "REQUEST_LIMIT")
        path = BASE + endpoint
        public_url = path + "?" + urllib.parse.urlencode(params)
        url = path + "?" + urllib.parse.urlencode({**params, "OC": self.secret})
        evidence = {"label": label, "time_kst": now(), "source_without_oc": public_url,
                    "schema_verified": False}
        self.calls.append(evidence)
        # One request at a time, no automatic retries or redirects.
        if len(self.calls) > 1:
            time.sleep(0.65)
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/xml,text/xml", "User-Agent": "DDALKKAK-contract-api-coverage/1.0"})
            with self.opener.open(req, timeout=25) as response:
                evidence["http_status"] = response.status
                raw = response.read(MAX_BYTES + 1)
                need(0 < len(raw) <= MAX_BYTES, "INVALID_RESPONSE_SIZE")
        except urllib.error.HTTPError as exc:
            evidence["http_status"] = exc.code
            raise Blocked(f"HTTP_{exc.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise Blocked(f"NETWORK_{type(exc).__name__}") from None
        evidence["response_bytes"] = len(raw)
        evidence["response_sha256"] = hashlib.sha256(raw).hexdigest()
        try:
            root = ET.fromstring(raw)
        except ET.ParseError:
            raise Blocked("RESPONSE_NOT_VALID_XML") from None
        evidence["response_root"] = root.tag
        return root

    def ok(self):
        self.calls[-1]["schema_verified"] = True

    @staticmethod
    def law_row(row):
        return {"name": value(row, "법령명한글"),
                "law_id": value(row, "법령ID"),
                "mst": value(row, "법령일련번호"),
                "effective": value(row, "시행일자"),
                "promulgated": value(row, "공포일자"),
                "revision_type": value(row, "제개정구분명")}

    def list_law(self, name):
        root = self.get("current list: " + name, "lawSearch.do", target="eflaw", type="XML", nw="3", query=name, display="30")
        need(root.tag == "LawSearch" and value(root, "totalCnt").isdigit(), "INVALID_LAW_LIST_SCHEMA")
        rows = [self.law_row(x) for x in root.findall("law")]
        exact = [x for x in rows if normalized(x["name"]) == normalized(name)]
        need(len(exact) == 1, "EXACT_CURRENT_LAW_NOT_UNIQUE")
        row = exact[0]
        need(row["law_id"].isdigit() and row["mst"].isdigit() and date_field(row["effective"]), "MISSING_LAW_ID_MST_OR_EFFECTIVE_DATE")
        need(row["effective"] <= datetime.now(KST).strftime("%Y%m%d"), "FUTURE_EFFECTIVE_VERSION")
        self.ok()
        return row

    def body(self, row, label):
        root = self.get(label, "lawService.do", target="eflaw", type="XML", MST=row["mst"], efYd=row["effective"])
        base = root.find("기본정보")
        need(base is not None, "MISSING_LAW_BODY_METADATA")
        need(numeric_equal(value(base, "법령ID"), row["law_id"]), "LAW_ID_MISMATCH")
        need(value(base, "시행일자") == row["effective"], "EFFECTIVE_DATE_MISMATCH")
        body_name = value(base, "법령명_한글")
        need(normalized(body_name) == normalized(row["name"]), "LAW_NAME_MISMATCH")
        nodes = root.findall(".//조문단위")
        articles = [x for x in nodes if value(x, "조문번호").isdigit() and (value(x, "조문내용") or x.findall(".//항"))]
        need(bool(articles), "MISSING_ARTICLE_BODY")
        self.ok()
        return articles

    def current(self, name, wanted):
        row = self.list_law(name)
        articles = self.body(row, "current body: " + name)
        found = []
        for node in articles:
            number = int(value(node, "조문번호"))
            if number not in wanted:
                continue
            found.append({"article_number": number, "branch_number": value(node, "조문가지번호"),
                          "title": value(node, "조문제목"), "article_effective": value(node, "조문시행일자"),
                          "article_text": value(node, "조문내용"),
                          "paragraph_texts": ["".join(x.itertext()).strip() for x in node.findall(".//항내용")],
                          "item_texts": ["".join(x.itertext()).strip() for x in node.findall(".//호내용")],
                          "subitem_texts": ["".join(x.itertext()).strip() for x in node.findall(".//목내용")]})
        present = {x["article_number"] for x in found}
        self.report["laws"][name] = {**row, "article_count": len(articles), "selected_articles": found,
                                     "not_found_candidate_articles": sorted(set(wanted) - present),
                                     "body_source": self.calls[-1]["source_without_oc"],
                                     "body_sha256": self.calls[-1]["response_sha256"]}
        print(f"[PASS] {name}: body {len(articles)} articles; selected {len(found)}", flush=True)
        return row

    def article_probe(self, row):
        root = self.get("civil article 664", "lawService.do", target="eflawjosub", type="XML", MST=row["mst"], efYd=row["effective"], JO="066400")
        number_nodes = root.findall(".//조문번호")
        article_texts = root.findall(".//조문내용")
        need(any(numeric_equal("".join(x.itertext()).strip(), "664") for x in number_nodes), "ARTICLE_NUMBER_MISMATCH")
        need(any("".join(x.itertext()).strip() for x in article_texts), "ARTICLE_TEXT_MISSING")
        eff_fields = root.findall(".//시행일자")
        need(any("".join(x.itertext()).strip() == row["effective"] for x in eff_fields), "ARTICLE_VERSION_MISMATCH")
        self.ok()
        print("[PASS] single article and version", flush=True)

    def history_probe(self, row):
        root = self.get("civil history list", "lawSearch.do", target="eflaw", type="XML", nw="1", LID=str(int(row["law_id"])), sort="efdes", display="10")
        need(root.tag == "LawSearch" and value(root, "totalCnt").isdigit(), "INVALID_HISTORY_LIST_SCHEMA")
        history = [self.law_row(x) for x in root.findall("law")]
        versions = [x for x in history if numeric_equal(x["law_id"], row["law_id"]) and x["mst"].isdigit() and x["mst"] != row["mst"] and date_field(x["effective"]) and x["effective"] < row["effective"]]
        need(bool(versions), "NO_DISTINCT_PAST_VERSION")
        self.ok()
        prior = max(versions, key=lambda x: x["effective"])
        articles = self.body(prior, "civil historical body")
        self.report["history"] = {"current": row, "historical_versions_from_first_page": versions,
                                  "verified_prior_version": prior, "prior_article_count": len(articles),
                                  "prior_body_sha256": self.calls[-1]["response_sha256"]}
        print("[PASS] historical list and distinct past body", flush=True)

    def precedent_probe(self):
        root = self.get("precedent list: 용역대금", "lawSearch.do", target="prec", type="XML", query="용역대금", search="1", display="5", org="400201", sort="ddes")
        need(root.tag == "PrecSearch" and value(root, "totalCnt").isdigit(), "INVALID_PRECEDENT_LIST_SCHEMA")
        cases = [{"case_id": value(x, "판례일련번호"), "case_no": value(x, "사건번호"), "title": value(x, "사건명"), "court": value(x, "법원명"), "decided": value(x, "선고일자")} for x in root.findall("prec")]
        usable = [x for x in cases if x["case_id"].isdigit() and x["case_no"] and x["court"] and x["decided"]]
        need(bool(usable), "NO_USABLE_PRECEDENT_RESULT")
        self.ok()
        case = usable[0]
        detail = self.get("precedent body", "lawService.do", target="prec", type="XML", ID=case["case_id"])
        need(numeric_equal(value(detail, "판례정보일련번호"), case["case_id"]), "PRECEDENT_ID_MISMATCH")
        need(value(detail, "사건번호") == case["case_no"], "PRECEDENT_CASE_NO_MISMATCH")
        need(bool(value(detail, "판례내용")), "MISSING_PRECEDENT_BODY")
        self.ok()
        self.report["precedents"] = {"search_total": int(value(root, "totalCnt")), "list_sample": usable,
                                      "verified_sample": case, "body_text_chars": len(value(detail, "판례내용")),
                                      "has_summary": bool(value(detail, "판결요지")), "has_cited_articles": bool(value(detail, "참조조문")),
                                      "scope": "endpoint availability sample, not software contract relevance proof"}
        print("[PASS] precedent list and full body", flush=True)

    def run(self):
        civil = self.current("민법", CANDIDATES["민법"])
        self.article_probe(civil)
        self.history_probe(civil)
        self.precedent_probe()
        for law, articles in CANDIDATES.items():
            if law != "민법":
                self.current(law, articles)
        self.report["status"] = "API_PROBE_PASS_COVERAGE_REVIEW_REQUIRED"

    def save(self):
        self.report["finished_kst"] = now()
        result = json.dumps(self.report, ensure_ascii=False, indent=2)
        # Remove secret in all forms before any persistence, even if upstream
        # were to echo it in text or an error field. URLs never include OC.
        for representation in {self.secret, urllib.parse.quote(self.secret, safe=""), urllib.parse.quote_plus(self.secret)}:
            if representation:
                result = result.replace(representation, "[REDACTED]")
        OUT.write_text(result, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirmed-approval", action="store_true", help="Confirm law and precedent services are approved for this PC and one-time requests are within the provider limit.")
    args = parser.parse_args()
    secret = os.environ.get("LAW_API_OC", "").strip()
    if not secret or not args.confirmed_approval:
        print("BLOCKED_API: approved services and LAW_API_OC required; no request sent.")
        return 2
    probe = Probe(secret)
    try:
        probe.run()
    except Blocked as exc:
        probe.report.update(status="BLOCKED_API", failed_stage=probe.stage, safe_error_code=str(exc),
                            resume="Verify provider approval, response schema, and network; require explicit resume before retry")
        print(f"BLOCKED_API at {probe.stage}: {exc}", flush=True)
    except Exception as exc:  # Do not leak request URL or response content in tracebacks.
        probe.report.update(status="BLOCKED_API", failed_stage=probe.stage, safe_error_code=type(exc).__name__)
        print(f"BLOCKED_API at {probe.stage}: {type(exc).__name__}", flush=True)
    try:
        probe.save()
    except OSError:
        print("Could not save report. Do not retry API calls until local path is fixed.")
        return 3
    print(f"Status: {probe.report['status']}; attempted calls: {len(probe.calls)}; saved: {OUT}")
    return 0 if probe.report["status"].startswith("API_PROBE_PASS") else 1


if __name__ == "__main__":
    sys.exit(main())
