"""Isolated, version-pinned official law collector and transactional SQL exporter.

No LLM calls, no transactional business database writes, no templates or cases.
Python standard library only. Read LAW_API_OC only for the approved collect step.
"""
from __future__ import annotations

import argparse
import hashlib
import html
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

HERE = Path(__file__).resolve().parent
PROVIDER = "MOLEG_LAW_OPEN_DATA"
SYNTHETIC_SCOPE = "SYNTHETIC_TEST_NOT_OFFICIAL_DATA"
SYNTHETIC_PROVIDER = "SYNTHETIC_TEST_ONLY"
ENDPOINT = "https://www.law.go.kr/DRF/lawService.do"
KST = timezone(timedelta(hours=9))
MAX_BYTES = 24 * 1024 * 1024
MAX_CALLS = 20
SHA = "d47743e9d31632a83ca6af64c5f0d9799475115d"


class Blocked(Exception):
    """A safe, stable code only; never place provider exceptions or credentials here."""


def need(test, code):
    if not test:
        raise Blocked(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def content_hash(value):
    return digest(canonical(value))


def text(el, tag):
    child = el.find(tag) if el is not None else None
    return "".join(child.itertext()) if child is not None else ""


def date8(value):
    need(isinstance(value, str) and bool(re.fullmatch(r"\d{8}", value)), "INVALID_DATE")
    try:
        return datetime.strptime(value, "%Y%m%d").date().isoformat()
    except ValueError:
        raise Blocked("INVALID_DATE") from None


def num(value, code):
    need(isinstance(value, str) and bool(re.fullmatch(r"[0-9]+", value)), code)
    return int(value)


def normalize_name(value):
    return re.sub(r"\s+", "", value)


def version_key(row):
    return row["law_id"], row["mst"], row["effective"]


def load_plan(path, *, allow_synthetic=False):
    raw = path.read_bytes()
    try:
        plan = json.loads(raw)
        need(plan["baseline_sha"] == SHA, "BASELINE_MISMATCH")
        if plan.get("scope") == SYNTHETIC_SCOPE:
            need(allow_synthetic, "SYNTHETIC_PLAN_NOT_ALLOWED")
        else:
            hashes = plan.get("source_evidence_sha256", [])
            need(isinstance(hashes, list) and bool(hashes) and all(isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes), "MISSING_SOURCE_EVIDENCE_HASHES")
        as_of = datetime.strptime(plan["as_of_kst"], "%Y-%m-%d").date().isoformat()
        need(as_of == plan["as_of_kst"], "INVALID_AS_OF")
        rows = plan["versions"]
        need(isinstance(rows, list) and 0 < len(rows) <= MAX_CALLS, "PLAN_SIZE_LIMIT")
        seen, current = set(), set()
        for row in rows:
            need(row["kind"] in ("STATUTE", "DECREE") and row["scope"] in ("CURRENT", "HISTORY_SAMPLE"), "UNSUPPORTED_SOURCE_SCOPE")
            need(isinstance(row["name"], str) and bool(row["name"]), "INVALID_LAW_NAME")
            num(row["law_id"], "INVALID_LAW_ID")
            num(row["mst"], "INVALID_MST")
            eff = date8(row["effective"])
            need(eff <= as_of, "FUTURE_VERSION_IN_PLAN")
            if row.get("promulgated"):
                date8(row["promulgated"])
            key = version_key(row)
            need(key not in seen, "DUPLICATE_VERSION_IN_PLAN")
            seen.add(key)
            if row["scope"] == "CURRENT":
                need(row["law_id"] not in current, "AMBIGUOUS_CURRENT_VERSION")
                current.add(row["law_id"])
        need(bool(current), "NO_CURRENT_VERSIONS")
        return plan, digest(raw)
    except (KeyError, TypeError, ValueError):
        raise Blocked("INVALID_PLAN") from None


def source_url(row):
    return ENDPOINT + "?" + urllib.parse.urlencode({"target": "eflaw", "type": "XML", "MST": row["mst"], "efYd": row["effective"]})


def parse_version(raw, row, *, secret=None):
    """Retain only source-identified article hierarchy; raw XML retains all other material.

    Locators use deterministic sibling ordinals. The official label is stored
    separately and never synthesized. An unnumbered, textless 항 wrapper is
    structural, not a legal paragraph (its children attach to the article).
    """
    need(0 < len(raw) <= MAX_BYTES, "INVALID_XML_SIZE")
    need(b"<!DOCTYPE" not in raw.upper() and b"<!ENTITY" not in raw.upper(), "UNSAFE_XML_DECLARATION")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        raise Blocked("INVALID_XML") from None
    if secret:
        # XML can join text split by CDATA boundaries or comments during parsing.
        for node in root.iter():
            for value in (node.text, node.tail, *node.attrib.values()):
                if value:
                    check_credential(value, secret)
    meta = root.find("기본정보")
    need(meta is not None, "MISSING_VERSION_METADATA")
    need(num(text(meta, "법령ID").strip(), "MISSING_LAW_ID") == num(row["law_id"], "INVALID_LAW_ID"), "LAW_ID_MISMATCH")
    need(normalize_name(text(meta, "법령명_한글")) == normalize_name(row["name"]), "LAW_NAME_MISMATCH")
    need(text(meta, "시행일자").strip() == row["effective"], "EFFECTIVE_DATE_MISMATCH")
    promulgated = text(meta, "공포일자").strip()
    if row.get("promulgated") and promulgated:
        need(promulgated == row["promulgated"], "PROMULGATION_DATE_MISMATCH")
    version = {
        "law_id": row["law_id"], "mst": row["mst"], "name": text(meta, "법령명_한글"), "kind": row["kind"],
        "effective_on": date8(row["effective"]), "promulgated_on": date8(promulgated) if promulgated else None,
        "revision_kind": text(meta, "제개정구분").strip() or row.get("revision_type") or None,
    }
    fragments, locators = [], set()
    skipped = {"non_article_units": 0, "unnumbered_wrappers": 0, "empty_non_article_nodes": 0}

    def emit(locator, parent, kind, art, branch, art_eff, ordinal, official, title, original):
        need(locator not in locators, "DUPLICATE_FRAGMENT_LOCATOR")
        need(parent is None or parent in locators, "ORPHAN_FRAGMENT")
        need(len(locator) <= 120 and len(official) <= 100 and len(title) <= 500, "FRAGMENT_FIELD_LIMIT")
        locators.add(locator)
        f = {"locator": locator, "parent_locator": parent, "node_kind": kind, "article_no": art,
             "article_branch": branch, "article_effective_on": art_eff, "ordinal_in_parent": ordinal,
             "official_label": official, "article_title": title, "original_text": original}
        f["fragment_sha256"] = content_hash(f)
        fragments.append(f)

    def descend(node, context, art, branch, art_eff, title, counters):
        tag_map = {"항": ("P", "PARAGRAPH", "항번호", "항내용"), "호": ("I", "ITEM", "호번호", "호내용"), "목": ("S", "SUBITEM", "목번호", "목내용")}
        for child in list(node):
            if child.tag not in tag_map:
                continue
            letter, kind, label_tag, content_tag = tag_map[child.tag]
            label, original = text(child, label_tag), text(child, content_tag)
            has_children = any(x.tag in tag_map for x in child)
            if not label.strip() and not original.strip():
                if has_children:
                    skipped["unnumbered_wrappers"] += 1
                    descend(child, context, art, branch, art_eff, title, counters)
                else:
                    skipped["empty_non_article_nodes"] += 1
                continue
            ordinal = counters.get((context, letter), 0) + 1
            counters[(context, letter)] = ordinal
            locator = f"{context}/{letter}{ordinal:04d}"
            emit(locator, context, kind, art, branch, art_eff, ordinal, label, title, original)
            descend(child, locator, art, branch, art_eff, title, counters)

    articles = root.findall(".//조문단위")
    for article in articles:
        if text(article, "조문여부").strip() != "조문":
            skipped["non_article_units"] += 1
            continue
        n = num(text(article, "조문번호").strip(), "MISSING_ARTICLE_NUMBER")
        b = num(text(article, "조문가지번호").strip() or "0", "INVALID_ARTICLE_BRANCH")
        title = text(article, "조문제목")
        eff = text(article, "조문시행일자").strip()
        art_eff = date8(eff) if eff else None
        locator = f"A{n:04d}.{b:02d}"
        original = text(article, "조문내용")
        # Deleted or heading-only statute records are retained as they exist, not
        # silently removed. They are never generated as missing legal obligations.
        emit(locator, None, "ARTICLE", n, b, art_eff, n, text(article, "조문번호"), title, original)
        descend(article, locator, n, b, art_eff, title, {})
    need(bool(fragments) and any(f["original_text"].strip() for f in fragments), "NO_ARTICLE_TEXT")
    version["content_sha256"] = content_hash({"metadata": version, "fragments": fragments})
    return version, fragments, skipped


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def check_credential(value, secret):
    """Check copies only. Never rewrite source bytes to make a response pass."""
    for _ in range(4):
        need(secret not in value, "CREDENTIAL_ECHO_IN_SOURCE_RESPONSE")
        decoded = html.unescape(value) if "&" in value else value
        need(secret not in decoded, "CREDENTIAL_ECHO_IN_SOURCE_RESPONSE")
        if "%" in decoded:
            decoded = urllib.parse.unquote(decoded)
        if decoded == value:
            return
        value = decoded
    raise Blocked("EXCESSIVE_RESPONSE_ENCODING")


def fetch(row, secret):
    raw = _request_xml(source_url(row), secret)
    try:
        decoded = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Blocked("INVALID_RESPONSE_ENCODING") from None
    check_credential(decoded, secret)
    return raw


def _field(node, tag):
    matches = node.findall(tag)
    need(len(matches) == 1 and not len(matches[0]), "INVALID_LIST_FIELD")
    return (matches[0].text or "").strip()


def current_row(raw, expected, day, secret):
    """Project untrusted search XML to a single version. Discard links and attributes."""
    need(b"\x00" not in raw and b"<!DOCTYPE" not in raw.upper() and b"<!ENTITY" not in raw.upper(),
         "UNSAFE_XML_DECLARATION")
    try:
        root = ET.fromstring(raw)
    except (ET.ParseError, ValueError, LookupError):
        raise Blocked("INVALID_LIST_XML") from None
    rows = root.findall("law")
    need(root.tag == "LawSearch" and str(len(rows)) == _field(root, "totalCnt"), "INCOMPLETE_LAW_LIST")
    exact = [r for r in rows if normalize_name(_field(r, "법령명한글")) == normalize_name(expected["name"])]
    need(len(exact) == 1, "NON_UNIQUE_CURRENT_LAW")
    law = exact[0]
    row = {"name": _field(law, "법령명한글"), "law_id": _field(law, "법령ID"),
           "mst": _field(law, "법령일련번호"), "effective": _field(law, "시행일자"),
           "promulgated": _field(law, "공포일자"), "revision_type": _field(law, "제개정구분명")}
    for value in row.values():
        check_credential(value, secret)
    need(row["law_id"] == expected["law_id"], "LAW_ID_MISMATCH")
    need(re.fullmatch("[0-9]+", row["mst"]), "INVALID_MST")
    need(date8(row["effective"]) <= day, "FUTURE_EFFECTIVE_DATE")
    need(date8(row["promulgated"]) <= day, "FUTURE_PROMULGATION")
    need(re.fullmatch("[가-힣 ]{1,30}", row["revision_type"]), "INVALID_REVISION_TYPE")
    return dict(row, kind=expected["kind"], scope="CURRENT")


def fetch_current_row(expected, day, secret):
    query = urllib.parse.urlencode({"target":"eflaw", "type":"XML", "nw":"3",
                                    "query":expected["name"], "display":"30"})
    raw = _request_xml("https://www.law.go.kr/DRF/lawSearch.do?" + query, secret)
    return current_row(raw, expected, day, secret)


def _request_xml(public_url, secret):
    """Transient bytes may contain OC. Never log, hash or save here."""
    need(secret, "LAW_API_OC_MISSING")
    url = public_url + "&" + urllib.parse.urlencode({"OC": secret})
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/xml,text/xml", "User-Agent": "DDALKKAK-LEGAL-KB/0.1"})
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=30) as rsp:
            need(rsp.status == 200, "HTTP_STATUS_NOT_200")
            raw = rsp.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise Blocked(f"HTTP_{exc.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise Blocked("NETWORK_" + type(exc).__name__) from None
    need(0 < len(raw) <= MAX_BYTES, "RESPONSE_SIZE_LIMIT")
    need(b"\x00" not in raw, "INVALID_RESPONSE_ENCODING")
    return raw


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def collect(plan_path, out, approved, *, secret=None, before_fetch=None):
    if secret is None:
        secret = os.getenv("LAW_API_OC", "").strip()
    need(approved and secret, "APPROVAL_OR_LAW_API_OC_MISSING")
    plan, plan_hash = load_plan(plan_path)
    need(not out.exists(), "OUTPUT_DIRECTORY_EXISTS_CHOOSE_FRESH_PATH")
    out.mkdir(parents=True)
    batch = {"status": "IN_PROGRESS", "plan": plan, "plan_sha256": plan_hash, "versions": [], "started_at_utc": utc_now()}
    stage = "initialization"
    try:
        for i, row in enumerate(plan["versions"]):
            stage = f"{row['law_id']}/{row['mst']}/{row['effective']}"
            if i:
                time.sleep(0.75)
            if before_fetch is not None:
                before_fetch(row)
            raw = fetch(row, secret)
            version, fragments, skipped = parse_version(raw, row, secret=secret)
            filename = f"{row['law_id']}_{row['mst']}_{row['effective']}.xml"
            (out / filename).write_bytes(raw)
            batch["versions"].append({"source": row, "file": filename, "source_url": source_url(row),
                "raw_sha256": digest(raw), "content_sha256": version["content_sha256"], "fragments": len(fragments),
                "skipped": skipped, "fetched_at_utc": utc_now()})
            print(f"[PASS] {stage}: {len(fragments)} fragments", flush=True)
        batch["status"] = "COMPLETE"
    except Blocked as exc:
        batch.update(status="BLOCKED_API", failed_stage=stage, error_code=str(exc))
    except Exception as exc:
        batch.update(status="BLOCKED_API", failed_stage=stage, error_code=type(exc).__name__)
    batch["finished_at_utc"] = utc_now()
    (out / "batch.json").write_bytes(canonical(batch))
    print(f"{batch['status']}: {len(batch['versions'])}/{len(plan['versions'])}; evidence {out / 'batch.json'}")
    if batch["status"] != "COMPLETE":
        print(f"Stopped: {batch.get('failed_stage')} {batch.get('error_code')}; do not retry without review.")
        return 1
    return 0


def sql_text(v):
    return "NULL" if v is None else "CONVERT(X'" + str(v).encode("utf-8").hex() + "' USING utf8mb4)"


def sql_tuple(*values):
    return "(" + ",".join(str(x) if isinstance(x, int) else sql_text(x) for x in values) + ")"


def validate_batch(path, plan_path, *, allow_synthetic=False):
    plan, plan_hash = load_plan(plan_path, allow_synthetic=allow_synthetic)
    batch = json.loads((path / "batch.json").read_text(encoding="utf-8"))
    need(batch["status"] == "COMPLETE" and batch["plan_sha256"] == plan_hash and batch["plan"] == plan, "INCOMPLETE_OR_WRONG_BATCH")
    need(len(batch["versions"]) == len(plan["versions"]), "BATCH_VERSION_COUNT_MISMATCH")
    validated = []
    for row, rec in zip(plan["versions"], batch["versions"]):
        need(rec["source"] == row and rec["source_url"] == source_url(row), "BATCH_SOURCE_MISMATCH")
        filename = f"{row['law_id']}_{row['mst']}_{row['effective']}.xml"
        need(rec["file"] == filename, "INVALID_BATCH_FILENAME")
        raw = (path / filename).read_bytes()
        need(digest(raw) == rec["raw_sha256"], "RAW_DIGEST_MISMATCH")
        version, fragments, _ = parse_version(raw, row)
        need(version["content_sha256"] == rec["content_sha256"] and len(fragments) == rec["fragments"], "NORMALIZED_DIGEST_MISMATCH")
        fetched = datetime.fromisoformat(rec["fetched_at_utc"])
        need(fetched.tzinfo is not None and fetched.utcoffset() == timedelta(0), "INVALID_FETCH_TIME")
        validated.append((row, rec, raw, version, fragments, fetched.replace(tzinfo=None).isoformat(sep=" ", timespec="microseconds")))
    return plan, plan_hash, validated


def export_sql(stage, plan_path, output, *, allow_synthetic=False):
    plan, plan_hash, versions = validate_batch(stage, plan_path, allow_synthetic=allow_synthetic)
    provider = SYNTHETIC_PROVIDER if plan.get("scope") == SYNTHETIC_SCOPE else PROVIDER
    need(not output.exists(), "SQL_OUTPUT_EXISTS")
    current = [{"key": version_key(r), "content_sha256": v["content_sha256"]} for r, _, _, v, _, _ in versions if r["scope"] == "CURRENT"]
    snapshot_hash = content_hash({"as_of_kst": plan["as_of_kst"], "current": current, "plan_sha256": plan_hash})
    batch_hash = content_hash({"plan_sha256": plan_hash, "raw_hashes": [rec["raw_sha256"] for _, rec, *_ in versions]})
    count = sum(len(fragments) for _, _, _, _, fragments, _ in versions)
    # Strict NOT NULL writes give an atomic, fail-closed conflict check, including
    # same identity but different normalized content. No --force on mysql client.
    with output.open("x", encoding="utf-8", newline="\n") as f:
        def stmt(s):
            f.write(s + ";\n")
        stmt("USE ddalkkak_legal")
        stmt("SET SESSION sql_mode='STRICT_ALL_TABLES,NO_ENGINE_SUBSTITUTION'")
        stmt("SET SESSION time_zone='+00:00'")
        stmt("START TRANSACTION")
        stmt("INSERT INTO legal_snapshot(snapshot_sha256,plan_sha256,as_of_kst) VALUES " + sql_tuple(snapshot_hash,plan_hash,plan["as_of_kst"]) + " ON DUPLICATE KEY UPDATE snapshot_id=LAST_INSERT_ID(snapshot_id)")
        stmt("SET @snapshot_id=LAST_INSERT_ID()")
        for row, rec, raw, v, fragments, fetched in versions:
            stmt("INSERT INTO legal_document(provider,kind,provider_document_id) VALUES " + sql_tuple(provider,v["kind"],v["law_id"]) + " ON DUPLICATE KEY UPDATE document_id=LAST_INSERT_ID(document_id),kind=IF(kind=VALUES(kind),kind,NULL)")
            stmt("SET @doc_id=LAST_INSERT_ID()")
            stmt("INSERT INTO legal_version(document_id,master_seq,effective_on,promulgated_on,law_name,revision_kind,content_sha256) VALUES (@doc_id," + ",".join(sql_text(v[k]) for k in ("mst","effective_on","promulgated_on","name","revision_kind","content_sha256")) + ") ON DUPLICATE KEY UPDATE version_id=LAST_INSERT_ID(version_id),content_sha256=IF(content_sha256=VALUES(content_sha256),content_sha256,NULL)")
            stmt("SET @version_id=LAST_INSERT_ID()")
            stmt("INSERT INTO legal_source_observation(version_id,raw_sha256,raw_xml,source_url,fetched_at_utc) VALUES (@version_id," + sql_text(rec["raw_sha256"]) + ",X'" + raw.hex() + "'," + sql_text(rec["source_url"]) + "," + sql_text(fetched) + ") ON DUPLICATE KEY UPDATE observation_id=observation_id")
            columns = ("locator","parent_locator","node_kind","article_no","article_branch","article_effective_on","ordinal_in_parent","official_label","article_title","original_text","fragment_sha256")
            for frag in fragments:
                values = ",".join(str(frag[k]) if isinstance(frag[k], int) else sql_text(frag[k]) for k in columns)
                stmt("INSERT INTO legal_fragment(version_id," + ",".join(columns) + ") VALUES (@version_id," + values + ") ON DUPLICATE KEY UPDATE fragment_sha256=IF(fragment_sha256=VALUES(fragment_sha256),fragment_sha256,NULL)")
            if row["scope"] == "CURRENT":
                stmt("INSERT INTO legal_snapshot_version(snapshot_id,document_id,version_id) VALUES (@snapshot_id,@doc_id,@version_id) ON DUPLICATE KEY UPDATE version_id=IF(version_id=VALUES(version_id),version_id,NULL)")
        stmt("INSERT INTO legal_import_batch(batch_sha256,snapshot_id,version_count,fragment_count) VALUES (" + sql_text(batch_hash) + ",@snapshot_id," + str(len(versions)) + "," + str(count) + ") ON DUPLICATE KEY UPDATE batch_sha256=batch_sha256")
        stmt("COMMIT")
    print(f"SQL ready: versions={len(versions)}, fragments={count}, snapshot={snapshot_hash}, file={output}")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--plan", type=Path, default=HERE / "source_plan.json")
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--confirmed-approval", action="store_true")
    e = sub.add_parser("export-sql")
    e.add_argument("--plan", type=Path, default=HERE / "source_plan.json")
    e.add_argument("--stage", type=Path, required=True)
    e.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    try:
        if args.command == "collect":
            return collect(args.plan, args.out, args.confirmed_approval)
        return export_sql(args.stage, args.plan, args.output)
    except Blocked as exc:
        print(f"STOPPED: {exc}")
        return 1
    except Exception as exc:
        print(f"STOPPED: {type(exc).__name__}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
