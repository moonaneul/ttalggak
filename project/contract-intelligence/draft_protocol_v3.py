"""Field-keyed local draft protocol: strict one entry per source fact.

Native model values remain untrusted and are compared to the original source.
The original source and the raw model wording are separate presentation fields.
No omitted row is filled, no model wording is rewritten, and no approval occurs.
"""
from __future__ import annotations

from copy import deepcopy

import consistency_v2 as cv
import draft_protocol_v2 as v2
import legal_kb as kb
from model_eval import obj, enum, STRING

VERSION = "local-contract-draft-v3-required-fact-map"
TAX = {"INCLUDED": "부가세 포함", "EXCLUDED": "부가세 별도", "EXEMPT": "부가세 면세"}
START = {"AGREED_START": "착수일 협의", "FIXED_DATE": "착수일 지정"}
REVIEW_START = {"SUBMISSION": "납품 제출일", "ACCESS_CONFIRMED": "접근 확인일", "EXPLICIT_DATE": "시작일 지정"}


def draft_schema(rows):
    expected = cv.rows_by_id(rows)
    return obj({"status": enum("DRAFT_ONLY"), "clauses": obj({fid: obj({"state": enum(*sorted(cv.STATES)),
        "value": v2.shape_of(row["value"]), "clause": STRING}) for fid, row in expected.items()})})


def source_quotes(row):
    """Highlight user-facing original clauses, not internal hashes/IDs."""
    fid, value, state = row["id"], row["value"], row["state"]
    if state in ("UNRESOLVED", "PROPOSAL_ONLY"): return []
    if type(value) is str: return [value]
    if fid.startswith("requirement:") and type(value) is dict: return [value["title"], value["text"]]
    if fid == "criteria": return [c[k] for c in value for k in ("method", "expectedResult")]
    if fid == "payments": return [p["conditionText"] for p in value]
    if fid == "schedule": return [value[k] for k in ("startDate", "deliveryDueDate", "explicitReviewDate") if value[k] is not None]
    return []


def required_mentions(row):
    fid, value, state = row["id"], row["value"], row["state"]
    marker = {"UNRESOLVED": "협의 필요", "PROPOSAL_ONLY": "합의 조건 아님", "EXCLUDED": "개발 범위 제외"}.get(state)
    mentions = [marker] if marker else []
    if state in ("UNRESOLVED", "PROPOSAL_ONLY"): return mentions
    if type(value) is int: mentions.append(f"{value:,}{'원' if fid.endswith('Won') else '일'}")
    if fid == "schedule" and type(value) is dict:
        mentions.extend([f"검수 {value['reviewDays']}일", f"재검수 {value['recheckDays']}일",
                         TAX[value["taxType"]], START[value["startMode"]], REVIEW_START[value["reviewStartRule"]]])
    if fid.startswith("requirement:") and type(value) is dict and state == "SAVED_DRAFT_VALUE":
        if value["additionalAmountWon"]: mentions.append(f"{value['additionalAmountWon']:,}원")
        if value["additionalDays"]: mentions.append(f"{value['additionalDays']}일")
    return mentions


def draft_input(rows):
    # The model gets its own output keys and verbatim source data explicitly.
    return {r["id"]: {"label": r["label"], "state": r["state"], "value": deepcopy(r["value"]),
                       "verbatimQuotes": source_quotes(r), "requiredMentions": required_mentions(r)} for r in rows}


def clause_rows(draft):
    """Lossless view for downstream review; the raw map is also retained."""
    return [{"fact_id": fid, **deepcopy(value)} for fid, value in draft["clauses"].items()]


def compare_draft(rows, draft):
    kb.need(v2.strict_schema_ok(draft, draft_schema(rows)), "DRAFT_REQUIRED_KEYS_OR_NATIVE_TYPES_MISMATCH")
    expected = cv.rows_by_id(rows); candidate = []; issues = []; presentation = []
    for c in clause_rows(draft):
        fid = c["fact_id"]; src = expected[fid]
        candidate.append({"id": fid, "label": src["label"], "state": c["state"], "value": deepcopy(c["value"])})
        issues.extend(v2.prose_issues(src, c["clause"]))
        # Explicit schedule/requirement mentions are source-bound, not inferred.
        # Whitespace and number punctuation are irrelevant to this lexical check.
        def compact(s): return "".join(s.split()).replace(",", "")
        if fid == "schedule" and type(src["value"]) is dict:
            for mention in required_mentions(src)[2:]:
                if compact(mention) not in compact(c["clause"]): issues.append("MISSING_SCHEDULE_CATEGORY:" + fid + ":" + mention)
        if fid.startswith("requirement:") and src["state"] == "SAVED_DRAFT_VALUE" and type(src["value"]) is dict:
            for mention in required_mentions(src):
                if compact(mention) not in compact(c["clause"]): issues.append("MISSING_ADDITIONAL_REQUIREMENT_TERM:" + fid + ":" + mention)
        # Keep independently bound source facts, not a repaired model clause.
        presentation.append({"factId": fid, "authoritativeSource": deepcopy(src), "modelDraftSuggestion": c["clause"],
                             "status": "USER_REVIEW_REQUIRED"})
    comparison = cv.compare_rows(rows, candidate)
    issues.extend(c["status"] + ":" + c["fact_id"] for c in comparison["verified_comparisons"] if c["status"] != "MATCH")
    return comparison, issues, presentation
