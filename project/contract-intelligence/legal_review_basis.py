"""Local-only evidence packet and citation guard. No legal judgment or model IO."""
from __future__ import annotations

from copy import deepcopy
import contract_basis as cb
import legal_kb as kb

# Fixed topical queries, not inferred applicability and not contract text sent
# to an external service. These have NOT been independently evaluated.
TOPICS = {
    "SCOPE": ("개발 용역 도급 계약 목적물 완성 개발 범위 과업내용", ("items",)),
    "PAYMENT": ("보수 지급 시기 대금 지급 조건", ("amountWon", "payments", "savedTerms")),
    "SCHEDULE": ("계약 이행지체 개발 일정 납기 과업기간", ("durationDays", "schedule")),
    "ACCEPTANCE": ("목적물 인도 검사 검수 결과 통지 기준", ("items", "criteria", "schedule")),
    "CHANGE": ("과업내용 변경 계약금액 기간 조정", ("items", "savedTerms")),
    "DEFECT": ("하자보수 목적물 하자 담보책임", ("savedTerms",)),
    "IP": ("저작재산권 양도 프로그램 이용허락 저작권", ("savedTerms", "items")),
    "PRIVACY": ("개인정보 처리 위탁 안전성 확보 조치", ("items", "savedTerms")),
    "CONFIDENTIALITY": ("영업비밀 비밀로 관리된 경제적 가치 공공연히 알려져 있지 아니하고", ("items", "savedTerms")),
    "TERMINATION": ("계약 해제 해지 원상회복 채무불이행", ("savedTerms",)),
    "DAMAGES": ("채무불이행 손해배상 손해배상액 예정", ("savedTerms",)),
    "DISPUTE": ("분쟁 계약 합의관할 관할법원", ("savedTerms",)),
}


# Keep former development inputs out of independent scoring after query revisions.
RETIRED_QUERIES = ("영업비밀 보호 비밀유지 의무 침해",)


def topic_candidates(index, topic, as_of):
    mode = "contract" if topic == "SCOPE" else "bigram"
    return index.retrieve(TOPICS[topic][0], mode, 5, as_of)


def evidence_packet(basis, index, as_of):
    """Generate candidates, preserving the exact official excerpts. Local only."""
    cb.validate_basis(basis)
    kb.need(isinstance(as_of, str) and as_of == index.as_of, "UNVERIFIED_LEGAL_AS_OF")
    topics = []
    for topic, (_, fields) in TOPICS.items():
        result = topic_candidates(index, topic, as_of)
        topics.append({"topic": topic, "sourceFields": list(fields), "retrievalStatus": result["status"],
                       "candidates": result["candidates"], "applicability": "UNVERIFIED"})
    return {"schemaVersion": "contract-intelligence-legal-evidence-v1", "status": "TOPIC_CANDIDATES_ONLY",
            "guard": deepcopy(basis["guard"]), "basisDigest": kb.content_hash(basis),
            "snapshotSha256": index.snapshot, "asOfKst": as_of, "topics": topics,
            "externalTransfer": "PROHIBITED", "legalDecision": "NOT_EXECUTED"}


def validate_review_output(packet, output):
    """Check only traceability and safe state, not legal correctness of reasoning.

    packet must be created locally from a freshly authorized Java basis and verified
    index. It is not a client-supplied authority. A changed contract requires re-capture.
    """
    issues = []
    if type(output) is not dict or set(output) != {"guard", "basisDigest", "snapshotSha256", "asOfKst", "findings"}:
        return {"status": "NEEDS_REVIEW", "issues": ["INVALID_LEGAL_OUTPUT_SHAPE"], "allowCommit": False}
    for field in ("guard", "basisDigest", "snapshotSha256", "asOfKst"):
        if kb.canonical(output[field]) != kb.canonical(packet[field]): issues.append("STALE_OR_FOREIGN:" + field)
    expected = {t["topic"]: t for t in packet["topics"]}
    seen = set()
    if type(output["findings"]) is not list:
        return {"status": "NEEDS_REVIEW", "issues": issues + ["INVALID_FINDINGS"], "allowCommit": False}
    for f in output["findings"]:
        if type(f) is not dict or set(f) != {"topic", "status", "reason", "applicationConditions", "citations"}:
            issues.append("INVALID_FINDING_SHAPE"); continue
        topic = f["topic"]
        if not isinstance(topic, str) or topic not in expected or topic in seen:
            issues.append("UNKNOWN_OR_DUPLICATE_TOPIC"); continue
        seen.add(topic)
        if f["status"] not in ("POTENTIAL_RISK_NEEDS_REVIEW", "INSUFFICIENT_EVIDENCE"):
            issues.append("UNAUTHORIZED_LEGAL_DECISION:" + topic)
        if type(f["reason"]) is not str or not f["reason"].strip() or type(f["applicationConditions"]) is not list or any(type(x) is not str or not x.strip() for x in f["applicationConditions"]):
            issues.append("MISSING_REASON_OR_CONDITIONS:" + topic)
        allowed = {(a["citation_id"], fragment["locator"], fragment["fragment_sha256"])
                   for a in expected[topic]["candidates"] for fragment in a["fragments"] if fragment["original_text"].strip()}
        c = f["citations"]
        if type(c) is not list:
            issues.append("INVALID_CITATIONS:" + topic); continue
        used = set()
        for ref in c:
            if type(ref) is not dict or set(ref) != {"citationId", "locator", "fragmentSha256"} or any(type(v) is not str for v in ref.values()):
                issues.append("INVALID_CITATION:" + topic); continue
            key = (ref["citationId"], ref["locator"], ref["fragmentSha256"])
            if key in used or key not in allowed: issues.append("UNVERIFIED_CITATION:" + topic)
            used.add(key)
        if f["status"] == "POTENTIAL_RISK_NEEDS_REVIEW" and (not c or not f["applicationConditions"]):
            issues.append("MISSING_EVIDENCE_OR_APPLICABILITY:" + topic)
    if seen != set(expected): issues.append("MISSING_REVIEW_TOPICS")
    return {"status": "NEEDS_REVIEW" if issues else "CITATION_TRACE_CHECKED_EXPERT_REVIEW_REQUIRED",
            "issues": issues, "allowCommit": False, "legalValidity": "NOT_DETERMINED"}
