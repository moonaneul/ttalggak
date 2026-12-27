"""Isolated CONTRACT_INTELLIGENCE wire protocol; optional local payment review, no business writes."""
import hashlib
import hmac
import json
import re
import uuid

import contract_basis as cb
import legal_kb as kb
from legal_review_basis import evidence_packet
from legal_snapshots import reviewed

SCHEMA = "contract-intelligence-handoff-v1"
TASK = "CONTRACT_INTELLIGENCE"
MAX_REQUEST = 256_000
MAX_RESPONSE = 2_000_000
TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{32,128}")


class TransportError(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status, self.code = status, code


def validate_token(token):
    if not isinstance(token, str) or not TOKEN_RE.fullmatch(token):
        raise TransportError(503, "SERVICE_NOT_CONFIGURED")
    return token


def authenticate(token, supplied):
    if not isinstance(supplied, str) or not TOKEN_RE.fullmatch(supplied) or not hmac.compare_digest(token, supplied):
        raise TransportError(401, "UNAUTHORIZED")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError("invalid number")


def validate_clarifications(basis, links):
    # The authenticated Java service supplies exactly the selected reply per
    # included item. The two tables can legitimately share numeric keys.
    expected = [(item["requirementId"], item["origin"]["threadId"], item["origin"]["replyId"])
                for item in basis["items"]
                if item["scopeType"] == "INCLUDED" and item["origin"]["replyId"] is not None]
    if not expected or type(links) is not list or len(links) != len(expected):
        raise ValueError("selection")
    seen, replies = set(), set()
    for row, (item, thread, reply) in zip(links, expected):
        if (type(row) is not dict or set(row) != {"requirementId", "threadId", "messageId",
                "replyToMessageId", "question", "answer"} or not thread or thread in seen or reply in replies
                or (row["requirementId"], row["threadId"], row["messageId"], row["replyToMessageId"])
                != (item, thread, "r-" + reply, "q-" + thread)):
            raise ValueError("link")
        seen.add(thread)
        replies.add(reply)
        for key in ("question", "answer"):
            text = row[key]
            if not isinstance(text, str) or not text.strip() or len(text) > 4000 or "<|" in text:
                raise ValueError("message")


def execute(body, supplied_hash, index, jobs=None):
    """Only after service-token authentication. Exact body digest is mandatory."""
    if len(body) > MAX_REQUEST:
        raise TransportError(413, "REQUEST_TOO_LARGE")
    sha = hashlib.sha256(body).hexdigest()
    if not isinstance(supplied_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", supplied_hash) or not hmac.compare_digest(sha, supplied_hash):
        raise TransportError(422, "REQUEST_HASH_MISMATCH")
    try:
        req = json.loads(body.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_reject_constant)
        if type(req) is not dict or set(req) - {"clarifications"} != {"schemaVersion", "requestId", "task", "operation", "asOfKst", "basis"}:
            raise ValueError("envelope")
        if req["schemaVersion"] != SCHEMA or req["task"] != TASK:
            raise ValueError("schema or task")
        if not isinstance(req["requestId"], str) or str(uuid.UUID(req["requestId"])) != req["requestId"]:
            raise ValueError("request ID")
        if req["operation"] == "ANALYZE":
            raise TransportError(503, "MODEL_NOT_CONFIGURED")
        payment = req["operation"] in ("PAYMENT_START","PAYMENT_POLL")
        from clause_review import OPERATIONS
        clause = OPERATIONS.get(req["operation"])
        if (payment or clause) and jobs is None: raise TransportError(503,"MODEL_NOT_CONFIGURED")
        if not payment and not clause and req["operation"] != "PREVIEW_ONLY":
            raise ValueError("operation")
        cb.iso(req["asOfKst"], "INVALID_AS_OF", False)
        preview = cb.prepare_preview(req["basis"])
        if "clarifications" in req:
            if not clause:
                raise ValueError("clause only")
            validate_clarifications(req["basis"], req["clarifications"])
    except (ValueError, TypeError, UnicodeError, RecursionError, kb.Blocked):
        raise TransportError(422, "INVALID_REQUEST") from None
    if index is None or req["asOfKst"] != index.as_of or not reviewed(index.as_of, index.snapshot):
        raise TransportError(503, "LEGAL_SNAPSHOT_UNAVAILABLE_FOR_DATE")
    try:
        evidence = evidence_packet(req["basis"], index, req["asOfKst"])
        envelope = {"schemaVersion": SCHEMA, "requestId": req["requestId"], "task": TASK,
                               "requestSha256": sha, "status": "PREVIEW_ONLY_MODEL_NOT_CONFIGURED",
                               "modelCalled": False, "allowCommit": False, "preview": preview,
                               "legalEvidence": evidence}
        if payment:
            review=jobs.read(req["basis"],index,req["operation"]=="PAYMENT_START")
            envelope.update(status="PAYMENT_REVIEW_ONLY",modelCalled=review["status"]!="RUNNING",paymentReview=review)
        if clause:
            task,start = clause
            review = jobs.clause(req["basis"], index, start, task, evidence, links=req.get("clarifications"))
            envelope.update(status="CLAUSE_REVIEW_ONLY", modelCalled=review["status"] not in ("RUNNING","NO_MATCH"), clauseReview=review)
        result = kb.canonical(envelope)
    except (kb.Blocked, ValueError, TypeError, UnicodeError, RecursionError):
        raise TransportError(503, "LEGAL_EVIDENCE_UNAVAILABLE") from None
    if len(result) > MAX_RESPONSE:
        raise TransportError(503, "RESPONSE_TOO_LARGE_NO_TRUNCATION")
    return result
