"""Local-only CONTRACT_INTELLIGENCE data contract and deterministic guard.

Not an AI model, not an authorization service, not an execution or acceptance API.
Only the Java service may assemble authenticated business facts; validation here
does not authenticate JSON supplied directly by a client. Never transmit this
real basis externally. Model evaluation uses separately approved synthetic data.
"""
from __future__ import annotations

import copy
from datetime import date, timedelta
import re

import legal_kb as kb

VERSION = "contract-intelligence-basis-v1"
BOUNDARY = "LOCAL_ONLY_UNAPPROVED_FOR_EXTERNAL_TRANSFER"
TERM_KEYS = {"paymentClause", "additionalCosts", "sourceCodeClause", "defectSupportClause", "cancellationClause"}
MAX_MONEY = 999_999_999_999_999
MAX_DAYS = 2_147_483_647
MAX_BYTES = 240_000
TOP = {"schemaVersion", "dataBoundary", "guard", "actorRole", "basisFormat", "baseAmountWon", "baseDurationDays",
       "amountWon", "durationDays", "items", "proposalContext", "savedTerms", "schedule", "criteria", "payments", "agreementState"}
GUARD = {"workspaceId", "revisionId", "rowVersion", "stateEpoch", "snapshotHash"}
ITEM = {"requirementId", "title", "text", "kind", "scopeType", "additionalAmountWon", "additionalDays", "origin"}
ORIGIN = {"postingItemId", "draftItemId", "threadId", "replyId", "originalAnswerState", "originalAnswerText", "sourceItem"}
SOURCE_ITEM = {"sourceId", "title", "text", "kind", "audience", "knowledgeState", "scopeState"}
PROPOSAL = {"postingRevisionId", "applicationRevisionId", "applicationVersion", "invitationId", "invitationSnapshotHash",
            "applicationHash", "workPlan", "additionalCosts", "availableStartProposal"}
SCHEDULE = {"taxType", "startMode", "startDate", "deliveryDueDate", "reviewDays", "recheckDays", "reviewStartRule", "explicitReviewDate"}
CRITERION = {"criterionId", "requirementId", "inspectorType", "method", "expectedResult", "environmentJson", "required"}
PAYMENT = {"sequenceNo", "amountWon", "conditionText", "dueDate"}


def shape(value, fields, code):
    kb.need(type(value) is dict and set(value) == fields, code)


def integer(value, lower, upper, code):
    kb.need(type(value) is int and lower <= value <= upper, code)


def str_id(value, code, nullable=False):
    if nullable and value is None: return
    kb.need(type(value) is str and bool(re.fullmatch(r"[1-9][0-9]{0,18}", value)) and int(value) <= 2**63-1, code)


def sha(value, code, nullable=False):
    if nullable and value is None: return
    kb.need(type(value) is str and bool(re.fullmatch(r"[0-9a-f]{64}", value)), code)


def text(value, code, nullable=False, nonblank=False):
    if nullable and value is None: return
    kb.need(type(value) is str and (not nonblank or bool(value.strip())), code)


def iso(value, code, nullable=True):
    if nullable and value is None: return None
    kb.need(type(value) is str and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)), code)
    try: return date.fromisoformat(value)
    except ValueError: raise kb.Blocked(code) from None


def validate_basis(basis):
    shape(basis, TOP, "INVALID_BASIS_SHAPE")
    kb.need(len(kb.canonical(basis)) <= MAX_BYTES, "AI_INPUT_TOO_LARGE_NO_TRUNCATION")
    kb.need(basis["schemaVersion"] == VERSION and basis["dataBoundary"] == BOUNDARY, "INVALID_LOCAL_DATA_BOUNDARY")
    kb.need(basis["actorRole"] in ("CLIENT", "DEVELOPER"), "UNEXPECTED_ACTOR_ROLE")
    g = basis["guard"]; shape(g, GUARD, "INVALID_GUARD")
    for k in ("workspaceId", "revisionId"): str_id(g[k], "INVALID_GUARD_ID")
    for k in ("rowVersion", "stateEpoch"): integer(g[k], 0, 2**63-1, "INVALID_GUARD_VERSION")
    sha(g["snapshotHash"], "INVALID_GUARD_HASH")
    for k in ("amountWon", "baseAmountWon"): integer(basis[k], 1, MAX_MONEY, "INVALID_AMOUNT")
    for k in ("durationDays", "baseDurationDays"): integer(basis[k], 1, MAX_DAYS, "INVALID_DURATION")
    mode = basis["basisFormat"]
    kb.need(mode in ("proposal-contract-draft-v1", "direct-invitation-contract-v1"), "UNSUPPORTED_BASIS_FORMAT")
    direct = mode == "direct-invitation-contract-v1"
    proposal = basis["proposalContext"]; shape(proposal, PROPOSAL, "INVALID_PROPOSAL_CONTEXT")
    for k in ("postingRevisionId", "applicationRevisionId", "invitationId"):
        str_id(proposal[k], "INVALID_PROPOSAL_ID", True)
    for k in ("invitationSnapshotHash", "applicationHash"): sha(proposal[k], "INVALID_PROPOSAL_HASH", True)
    for k in ("workPlan", "additionalCosts"): text(proposal[k], "INVALID_PROPOSAL_TEXT", True)
    iso(proposal["availableStartProposal"], "INVALID_PROPOSAL_DATE")
    if direct:
        kb.need(proposal["invitationId"] is not None and proposal["invitationSnapshotHash"] is not None
                and all(proposal[k] is None for k in ("postingRevisionId", "applicationRevisionId", "applicationVersion", "applicationHash", "workPlan", "additionalCosts", "availableStartProposal")), "MIXED_DIRECT_AND_APPLICATION_BASIS")
    else:
        kb.need(all(proposal[k] is not None for k in ("postingRevisionId", "applicationRevisionId", "applicationHash"))
                and proposal["invitationId"] is None and proposal["invitationSnapshotHash"] is None, "MISSING_APPLICATION_BASIS")
        integer(proposal["applicationVersion"], 0, 2**63-1, "INVALID_APPLICATION_VERSION")
    ids, origins, included, deferred = set(), set(), set(), set()
    amount, days = basis["baseAmountWon"], basis["baseDurationDays"]
    kb.need(type(basis["items"]) is list and bool(basis["items"]), "MISSING_ITEMS")
    for i in basis["items"]:
        shape(i, ITEM, "INVALID_ITEM_SHAPE")
        rid = i["requirementId"]; str_id(rid, "INVALID_REQUIREMENT_ID")
        kb.need(rid not in ids, "DUPLICATE_REQUIREMENT")
        ids.add(rid)
        for k in ("title", "text"): text(i[k], "INVALID_REQUIREMENT_TEXT", nonblank=True)
        kb.need(i["kind"] in ("FUNCTION", "QUALITY") and i["scopeType"] in ("INCLUDED", "EXCLUDED", "DEFERRED"), "INVALID_REQUIREMENT_ENUM")
        if i["scopeType"] == "INCLUDED": included.add(rid)
        if i["scopeType"] == "DEFERRED": deferred.add(rid)
        integer(i["additionalAmountWon"], 0, MAX_MONEY, "INVALID_ADDITIONAL_AMOUNT")
        integer(i["additionalDays"], 0, MAX_DAYS, "INVALID_ADDITIONAL_DAYS")
        amount += i["additionalAmountWon"]; days += i["additionalDays"]
        o = i["origin"]; shape(o, ORIGIN, "INVALID_ORIGIN")
        for k in ("postingItemId", "threadId", "replyId"): str_id(o[k], "INVALID_ORIGIN_ID", True)
        # DraftDtos.ItemInput permits opaque IDs up to 120 chars, not only longs.
        text(o["draftItemId"], "INVALID_DRAFT_ITEM_ID", True, True)
        kb.need(o["draftItemId"] is None or len(o["draftItemId"]) <= 120, "INVALID_DRAFT_ITEM_ID")
        for k in ("originalAnswerState", "originalAnswerText"): text(o[k], "INVALID_ORIGIN_TEXT", True)
        if direct:
            kb.need(o["draftItemId"] is not None and all(o[k] is None for k in ("postingItemId", "threadId", "replyId"))
                    and i["additionalAmountWon"] == i["additionalDays"] == 0, "INVALID_DIRECT_ITEM_ORIGIN")
            origin = o["draftItemId"]
        else:
            kb.need(o["postingItemId"] is not None and o["draftItemId"] is None
                    and (o["replyId"] is None) == (o["threadId"] is None), "INVALID_POSTING_ITEM_ORIGIN")
            kb.need(o["replyId"] is not None or i["additionalAmountWon"] == i["additionalDays"] == 0, "UNSOURCED_ADDITIONAL_TERMS")
            origin = o["postingItemId"]
        kb.need(origin not in origins, "DUPLICATE_ITEM_ORIGIN")
        origins.add(origin)
        source = o["sourceItem"]; shape(source, SOURCE_ITEM, "INVALID_ORIGINAL_REQUEST")
        kb.need(source["sourceId"] == origin, "ORIGINAL_REQUEST_ORIGIN_MISMATCH")
        for k in ("title", "kind", "audience", "knowledgeState"): text(source[k], "INVALID_ORIGINAL_REQUEST_FIELD", nonblank=True)
        text(source["text"], "INVALID_ORIGINAL_REQUEST_TEXT")
        text(source["scopeState"], "INVALID_ORIGINAL_SCOPE", nullable=True)
        kb.need((source["scopeState"] is None) == direct, "INVALID_ORIGINAL_REQUEST_SCOPE")
    kb.need(amount == basis["amountWon"] and days == basis["durationDays"], "AMOUNT_OR_DURATION_MISMATCH")
    saved, schedule = basis["savedTerms"], basis["schedule"]
    criteria, payments = basis["criteria"], basis["payments"]
    kb.need(type(saved) is dict and type(criteria) is list and type(payments) is list, "INVALID_TERMS_COLLECTIONS")
    status = basis["agreementState"]
    if status == "DRAFT_TERMS_INCOMPLETE":
        kb.need(saved == {} and schedule is None and criteria == [] and payments == [], "UNSAVED_TERMS_MUST_NOT_BE_FACTS")
    else:
        kb.need(status == "SAVED_DRAFT_TERMS" and included and not deferred, "INVALID_SAVED_TERMS_STATE")
        shape(saved, TERM_KEYS, "MISSING_SAVED_TERMS")
        for value in saved.values(): text(value, "BLANK_SAVED_TERM", nonblank=True)
        shape(schedule, SCHEDULE, "INVALID_SCHEDULE")
        kb.need(schedule["taxType"] in ("INCLUDED", "EXCLUDED", "EXEMPT"), "TAX_UNDECIDED")
        kb.need(schedule["startMode"] in ("AGREED_START", "FIXED_DATE"), "INVALID_START_MODE")
        kb.need(schedule["reviewStartRule"] in ("SUBMISSION", "ACCESS_CONFIRMED", "EXPLICIT_DATE"), "INVALID_REVIEW_RULE")
        start = iso(schedule["startDate"], "INVALID_START_DATE")
        delivery = iso(schedule["deliveryDueDate"], "INVALID_DELIVERY_DATE")
        review = iso(schedule["explicitReviewDate"], "INVALID_REVIEW_DATE")
        kb.need((start is not None and delivery is not None) if schedule["startMode"] == "FIXED_DATE" else (start is None and delivery is None), "START_MODE_DATE_MISMATCH")
        if start is not None:
            try: expected_due = start + timedelta(days=basis["durationDays"])
            except OverflowError: raise kb.Blocked("DELIVERY_DATE_OVERFLOW") from None
            kb.need(delivery == expected_due, "DELIVERY_DATE_MISMATCH")
        kb.need((review is not None) == (schedule["reviewStartRule"] == "EXPLICIT_DATE"), "REVIEW_MODE_DATE_MISMATCH")
        for k in ("reviewDays", "recheckDays"): integer(schedule[k], 1, 3650, "INVALID_REVIEW_DAYS")
        covered, criterion_ids = set(), set()
        for c in criteria:
            shape(c, CRITERION, "INVALID_CRITERION")
            str_id(c["criterionId"], "INVALID_CRITERION_ID"); str_id(c["requirementId"], "INVALID_CRITERION_REQUIREMENT")
            kb.need(c["criterionId"] not in criterion_ids and c["requirementId"] in included, "DUPLICATE_OR_OUT_OF_SCOPE_CRITERION")
            criterion_ids.add(c["criterionId"]); covered.add(c["requirementId"])
            kb.need(c["inspectorType"] in ("CLIENT", "DEVELOPER", "EXTERNAL_REPORT") and type(c["required"]) is bool, "INVALID_INSPECTOR")
            for k in ("method", "expectedResult", "environmentJson"): text(c[k], "INVALID_CRITERION_TEXT", nonblank=True)
        kb.need(covered == included, "MISSING_ACCEPTANCE_CRITERIA")
        kb.need(len(payments) == 1, "UNSUPPORTED_PAYMENT_STRUCTURE")
        p = payments[0]; shape(p, PAYMENT, "INVALID_PAYMENT")
        integer(p["sequenceNo"], 1, 1, "INVALID_PAYMENT_SEQUENCE")
        integer(p["amountWon"], 1, MAX_MONEY, "INVALID_PAYMENT_AMOUNT")
        kb.need(p["amountWon"] == basis["amountWon"] and p["conditionText"] == saved["paymentClause"], "PAYMENT_CONFLICT")
        iso(p["dueDate"], "INVALID_PAYMENT_DUE_DATE")
    return basis


FACT_KEYS = ("baseAmountWon", "baseDurationDays", "amountWon", "durationDays", "items", "savedTerms", "schedule", "criteria", "payments")


def prepare_preview(basis):
    """Deterministic exact facts and unresolved fields. NOT model-generated prose."""
    validate_basis(basis)
    unresolved = [f"requirement:{i['requirementId']}" for i in basis["items"] if i["scopeType"] == "DEFERRED"]
    if basis["agreementState"] == "DRAFT_TERMS_INCOMPLETE":
        unresolved.extend(["schedule", "acceptanceCriteria", "paymentTerms"] + sorted(TERM_KEYS))
    return {"schemaVersion": "contract-intelligence-preview-v1", "status": "DRAFT_ONLY_REQUIRES_USER_REVIEW",
            "guard": copy.deepcopy(basis["guard"]), "basisDigest": kb.content_hash(basis),
            "facts": {k: copy.deepcopy(basis[k]) for k in FACT_KEYS}, "unresolved": unresolved,
            "proposalContext": copy.deepcopy(basis["proposalContext"]), "agreementState": basis["agreementState"],
            "legalReviewStatus": "NOT_EXECUTED", "externalTransfer": "PROHIBITED"}


def review_consistency(current_basis, candidate):
    """Check a proposed structured preview against a freshly authorized basis.

    Exact structural comparison is intentionally stricter than prose similarity.
    No generic model-output correction, legal conclusion or write occurs here.
    """
    original = prepare_preview(current_basis)
    if type(candidate) is not dict or set(candidate) != set(original):
        return {"status": "NEEDS_REVIEW", "issues": ["INVALID_PREVIEW_SHAPE"], "allowCommit": False}
    issues = []
    for key, issue in (("guard", "STALE_OR_FOREIGN_BASIS"), ("basisDigest", "BASIS_DIGEST_MISMATCH"),
                       ("schemaVersion", "INVALID_PREVIEW_VERSION"), ("status", "UNAUTHORIZED_STATE_CHANGE"),
                       ("proposalContext", "PROPOSAL_CONTEXT_DISTORTED"), ("unresolved", "UNRESOLVED_ITEMS_CHANGED"),
                       ("agreementState", "UNAUTHORIZED_AGREEMENT_STATE"), ("legalReviewStatus", "UNVERIFIED_LEGAL_CLAIM"),
                       ("externalTransfer", "UNAUTHORIZED_DATA_TRANSFER")):
        if kb.canonical(candidate[key]) != kb.canonical(original[key]): issues.append(issue)
    if type(candidate["facts"]) is not dict or set(candidate["facts"]) != set(original["facts"]):
        issues.append("MISSING_OR_EXTRA_FACTS")
    else:
        for key in FACT_KEYS:
            if kb.canonical(candidate["facts"][key]) != kb.canonical(original["facts"][key]): issues.append("FACT_MISMATCH:" + key)
    return {"status": "NEEDS_REVIEW" if issues else "STRUCTURED_FACTS_MATCH_ONLY", "issues": issues,
            "allowCommit": False}
