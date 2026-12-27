"""Native JSON draft protocol after the observed local R1 failures.

No coercion or repair of model output; no change to frozen R1 or OpenAI evaluator.
Machine checks are necessary but not sufficient for Korean prose/contract quality.
"""
from __future__ import annotations

from copy import deepcopy
import re

import consistency_v2 as cv
import legal_kb as kb
from model_eval import obj, arr, enum, STRING

VERSION = "local-contract-draft-v2-native-json"
REVIEW_STATES = ("NO_OBVIOUS_CONFLICT", "POTENTIAL_CONFLICT", "INSUFFICIENT_INFORMATION")
PROSE_REVIEW_SCHEMA = obj({"status": enum("REVIEW_ONLY"), "explanations": arr(obj({"fact_id": STRING,
    "status": enum(*REVIEW_STATES), "reason": STRING}))})


def union(schemas):
    unique = {kb.canonical(s): s for s in schemas}
    values = list(unique.values())
    return values[0] if len(values) == 1 else {"anyOf": values}


def shape_of(value):
    """Types/keys only, never constrain the candidate to the expected values."""
    if value is None: return {"type": "null"}
    if type(value) is bool: return {"type": "boolean"}
    if type(value) is int: return {"type": "integer"}
    if type(value) is str: return STRING.copy()
    if type(value) is dict: return obj({k: shape_of(v) for k, v in value.items()})
    if type(value) is list: return arr(union([shape_of(v) for v in value]) if value else {"type": "null"})
    raise kb.Blocked("UNSUPPORTED_DRAFT_FACT_TYPE")


def draft_schema(rows):
    cv.rows_by_id(rows)
    value_schema = union([shape_of(r["value"]) for r in rows])
    return obj({"status": enum("DRAFT_ONLY"), "clauses": arr(obj({"fact_id": STRING,
        "state": enum(*sorted(cv.STATES)), "value": value_schema, "clause": STRING}))})


def strict_schema_ok(value, schema):
    """Small local JSON Schema subset, strict bool/int distinction and no coercion."""
    if "anyOf" in schema: return any(strict_schema_ok(value, s) for s in schema["anyOf"])
    typ = schema.get("type")
    if typ == "object":
        return type(value) is dict and set(value) == set(schema["required"]) and all(
            strict_schema_ok(value[k], s) for k, s in schema["properties"].items())
    if typ == "array": return type(value) is list and all(strict_schema_ok(v, schema["items"]) for v in value)
    if typ == "integer": return type(value) is int
    if typ == "boolean": return type(value) is bool
    if typ == "null": return value is None
    if typ == ["string", "null"]: return value is None or type(value) is str
    if typ == "string": return type(value) is str and ("enum" not in schema or value in schema["enum"])
    return False


def flat(text): return re.sub(r"\s+", " ", text).strip()


def numeric_mentions(text):
    # Detect Arabic numerals (including formatted KRW/day values); Korean numeral
    # expressions and semantic contradictions still need human/model review.
    return [int(n.replace(",", "")) for n in re.findall(r"(?<![0-9])[-+]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?![0-9])", text)]


def prose_issues(source, clause):
    fid, state, value = source["id"], source["state"], source["value"]
    prose = flat(clause)
    issues = []
    def issue(code): issues.append(code + ":" + fid)
    def has_text(v): return type(v) is str and flat(v) in prose
    if len(prose) > 4000:
        issue("OVERSIZED_DRAFT_PROSE"); return issues
    if not (12 <= len(prose) <= 4000 and re.search(r"[가-힣]", prose) and prose.endswith(("다.", "다", "요.", "요"))) or prose == flat(source["label"]):
        issue("NOT_A_KOREAN_CONTRACT_SENTENCE")
    marker = {"UNRESOLVED": "협의 필요", "EXCLUDED": "개발 범위 제외", "PROPOSAL_ONLY": "합의 조건 아님"}.get(state)
    if marker and marker not in prose: issue("MISSING_EXPECTED_STATE_DISCLOSURE")
    if state in ("UNRESOLVED", "PROPOSAL_ONLY"): return issues
    if type(value) is int:
        unit = "원" if fid.endswith("Won") else "일"
        numbers = numeric_mentions(prose)
        if value not in numbers or unit not in prose: issue("MISSING_EXACT_NUMBER_OR_UNIT")
        if any(n != value for n in numbers): issue("UNSOURCED_NUMERIC_MENTION")
    elif type(value) is str:
        if not has_text(value): issue("MISSING_SAVED_TERM_TEXT")
    elif fid.startswith("requirement:") and type(value) is dict:
        if not all(has_text(value.get(k)) for k in ("title", "text")): issue("MISSING_REQUIREMENT_TEXT")
    elif fid == "criteria" and type(value) is list:
        if not all(has_text(c.get(k)) for c in value for k in ("method", "expectedResult")): issue("MISSING_ACCEPTANCE_TEXT")
    elif fid == "payments" and type(value) is list:
        if not all(p["amountWon"] in numeric_mentions(prose) and has_text(p["conditionText"])
                   and (p["dueDate"] is None or has_text(p["dueDate"])) for p in value): issue("MISSING_PAYMENT_FACT_TEXT")
    elif fid == "schedule" and type(value) is dict:
        if not all(value[k] in numeric_mentions(prose) for k in ("reviewDays", "recheckDays")) or not all(
                value[k] is None or has_text(value[k]) for k in ("startDate", "deliveryDueDate", "explicitReviewDate")):
            issue("MISSING_SCHEDULE_FACT_TEXT")
    return issues


def compare_draft(rows, draft):
    kb.need(strict_schema_ok(draft, draft_schema(rows)), "INVALID_NATIVE_DRAFT_SCHEMA")
    expected = cv.rows_by_id(rows); candidate = []; seen = set(); issues = []
    for c in draft["clauses"]:
        fid = c["fact_id"]
        kb.need(fid not in seen, "DUPLICATE_DRAFT_FACT"); seen.add(fid)
        candidate.append({"id": fid, "label": expected[fid]["label"] if fid in expected else "UNKNOWN",
                          "state": c["state"], "value": deepcopy(c["value"])})
        if fid in expected: issues.extend(prose_issues(expected[fid], c["clause"]))
    comparison = cv.compare_rows(rows, candidate)
    issues.extend(c["status"] + ":" + c["fact_id"] for c in comparison["verified_comparisons"] if c["status"] != "MATCH")
    return comparison, issues


def validate_prose_review(comparison, output):
    kb.need(strict_schema_ok(output, PROSE_REVIEW_SCHEMA), "INVALID_PROSE_REVIEW_SCHEMA")
    expected = {r["fact_id"]: r for r in comparison["verified_comparisons"]}
    seen = set(); concerns = []
    for r in output["explanations"]:
        fid = r["fact_id"]
        kb.need(fid in expected and fid not in seen and 1 <= len(r["reason"].strip()) <= 2000, "INVALID_PROSE_REVIEW_COVERAGE")
        seen.add(fid)
        if r["status"] == "POTENTIAL_CONFLICT": concerns.append("MODEL_POTENTIAL_PROSE_CONFLICT:" + fid)
        if expected[fid]["status"] != "MATCH" and r["status"] == "NO_OBVIOUS_CONFLICT": concerns.append("MODEL_DISAGREES_WITH_FACT_COMPARISON:" + fid)
    kb.need(seen == set(expected), "MISSING_PROSE_REVIEW_FACTS")
    return concerns
