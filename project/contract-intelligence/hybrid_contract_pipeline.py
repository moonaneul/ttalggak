"""Approved source-bound draft + advisory Qwen review, development trial only.

The deterministic draft is NOT claimed as model-generated. Model suggestions are
never merged, even when their structure is valid. The legal review evaluates the
source-bound draft, not proposed wording. Any transport/schema failure stops.
"""
from __future__ import annotations

from copy import deepcopy

import draft_protocol_v2 as dp
import contract_basis as cb
import legal_kb as kb
from legal_review_basis import evidence_packet, validate_review_output
from local_contract_pipeline import COMMON, fact_rows
from model_eval import obj, arr, enum, STRING
import source_bound_contract as sb

VERSION = "local-contract-hybrid-v1-source-bound"
SUGGESTION_TYPES = ("NO_SUGGESTION", "CLARIFICATION_QUESTION", "WORDING_SUGGESTION")
REVIEW_STATES = ("NO_OBVIOUS_CONFLICT", "POTENTIAL_CONFLICT", "INSUFFICIENT_INFORMATION")

SUGGEST = COMMON + """
역할: 계약서 초안 작성 보조. 입력의 sourceValue와 blocks는 저장된 원문과 초안이며 수정하지 않는다.
각 facts 키에 대해 suggestions 객체에 같은 키로 {kind,text}를 정확히 한 개 출력한다. kind는 NO_SUGGESTION, CLARIFICATION_QUESTION, WORDING_SUGGESTION 중 하나다.
구체적 조건이 없거나 의미가 불명확하면 CLARIFICATION_QUESTION으로 당사자에게 확인할 질문을 한국어로 작성한다. 명확한 조건은 NO_SUGGESTION으로 하고 text는 빈 문자열이다.
WORDING_SUGGESTION은 원문·수치·상태를 보존하면서 표현만 보완할 수 있을 때 작성한다. 금액, 기간, 권리, 책임, 지급 조건, 계약 체결 여부를 새로 정하지 않는다. 제안·참고 자료를 합의 조건이라고 쓰지 않는다. 모든 문구는 사용자 검토 전 미적용 제안이다.
응답 형태: {"status":"ADVISORY_ONLY","suggestions":{"입력 factId":{"kind":"CLARIFICATION_QUESTION","text":"확인 질문"}}}. 모든 키를 포함한다.
"""

CONSISTENCY = COMMON + """
역할: 독립 합의 내용 일관성 검토. 각 facts의 sourceValue와 실제 사용자에게 보여 줄 blocks 및 stateLabel을 대조한다.
각 factId마다 review에 status와 reason을 기록한다. 누락·수치 변경·의무 변경·참고 자료의 임의 확정이 보이면 POTENTIAL_CONFLICT, 자료가 불충분하면 INSUFFICIENT_INFORMATION, 명백한 차이를 발견하지 못한 경우만 NO_OBVIOUS_CONFLICT이다.
원문이 짧거나 일정이 미확정인 경우 합의 확정 또는 계약 유효성을 보장하지 않는다. 다른 프로젝트 정보는 사용하지 않는다.
응답 형태: {"status":"REVIEW_ONLY","review":{"입력 factId":{"status":"INSUFFICIENT_INFORMATION","reason":"확인해야 할 이유"}}}. 각 facts 키를 모두 포함한다.
"""

LEGAL = COMMON + """
역할: 법률 근거 기반 위험 검토. 사용자가 저장한 원문 및 sourceDraftSections만 검토한다. 모델의 다른 문구 제안은 계약 조건이 아니며 검토 대상에서 제외된다.
topic과 동일 분야에 제공된 공식 법령 근거만 사용하며, 현재 계약에 적용된다고 단정하지 않는다. 적용 대상·전제 조건·시행 버전 및 부족한 사실을 고려한다. 계약 무효, 적법성 또는 법률적 보증을 선언하지 않는다.
위험과 근거, 적용 조건을 확인할 필요가 있으면 POTENTIAL_RISK_NEEDS_REVIEW, 직접 관련 근거 또는 사실이 부족하면 INSUFFICIENT_EVIDENCE. reason에는 검토 이유, applicationConditions에는 구체적으로 확인할 전제 조건을 쓴다.
referenceIds는 제공된 evidence의 E번호만 선택한다. 존재하지 않는 E번호, 다른 법조문 및 출처를 만들지 않는다. 근거가 부족하면 아무 인용 없이 보류할 수 있다.
응답 형태: {"topic":"입력 topic","status":"INSUFFICIENT_EVIDENCE","reason":"검토 이유","applicationConditions":["확인할 조건"],"referenceIds":[]}
"""


def suggestion_schema(ids):
    return obj({"status": enum("ADVISORY_ONLY"), "suggestions": obj({i: obj({"kind": enum(*SUGGESTION_TYPES), "text": STRING}) for i in ids})})


def consistency_schema(ids):
    return obj({"status": enum("REVIEW_ONLY"), "review": obj({i: obj({"status": enum(*REVIEW_STATES), "reason": STRING}) for i in ids})})


def classify_suggestions(rows, output):
    ids = {r["id"]: r for r in rows}
    kb.need(dp.strict_schema_ok(output, suggestion_schema(ids)), "INVALID_HYBRID_SUGGESTION_SCHEMA")
    results = []
    for fid, item in output["suggestions"].items():
        kind, text = item["kind"], item["text"]
        issues = []
        if kind == "NO_SUGGESTION":
            if text.strip(): issues.append("UNEXPECTED_TEXT_FOR_NO_SUGGESTION")
        elif not 1 <= len(text.strip()) <= 1600: issues.append("INVALID_ADVISORY_TEXT_LENGTH")
        if kind == "WORDING_SUGGESTION" and not issues:
            issues.extend(dp.prose_issues(ids[fid], text))
        results.append({"factId": fid, "kind": kind, "rawText": text, "issues": issues,
                        "status": "REJECTED_NOT_APPLIED" if issues else ("NO_SUGGESTION" if kind == "NO_SUGGESTION" else "UNAPPLIED_USER_REVIEW_REQUIRED"),
                        "applied": False})
    return results


def check_consistency(ids, output):
    kb.need(dp.strict_schema_ok(output, consistency_schema(ids)), "INVALID_HYBRID_CONSISTENCY_SCHEMA")
    kb.need(all(1 <= len(x["reason"].strip()) <= 1600 for x in output["review"].values()), "INVALID_HYBRID_CONSISTENCY_REASON")
    return {"status": "MODEL_FINDINGS_REQUIRE_HUMAN_REVIEW", "allowCommit": False,
            "concerns": [i for i, x in output["review"].items() if x["status"] != "NO_OBVIOUS_CONFLICT"],
            "findings": deepcopy(output["review"]), "provesLegalCorrectness": False}


def compact_topic(topic):
    """Whole retrieved articles, compact model evidence, exact reference mapping.

    Aliases are scoped to this one topic/call. No fabricated hash or text is
    requested from the model. Raw source metadata stays in selected candidates.
    """
    selected = deepcopy(topic); selected["candidates"] = []
    evidence, lookup = [], {}
    for article in topic["candidates"]:
        fragments = []; bindings = {}
        for f in article["fragments"]:
            if not f["original_text"].strip(): continue
            alias = f"E{len(lookup)+len(bindings)+1:03d}"
            fragments.append({"referenceId": alias, "locator": f["locator"], "text": f["original_text"],
                              "articleEffectiveOn": f["article_effective_on"]})
            bindings[alias] = {"citationId": article["citation_id"], "locator": f["locator"], "fragmentSha256": f["fragment_sha256"]}
        if not fragments: continue
        annotation = {"lawName": article["law_name"], "articleNo": article["article_no"], "articleBranch": article["article_branch"],
                      "title": article["title"], "versionMst": article["mst"], "versionEffectiveOn": article["effective_on"],
                      "sourceUrl": article["source_url"], "applicability": "UNVERIFIED", "fragments": fragments}
        if len(kb.canonical(evidence + [annotation])) > 12_000: continue
        selected["candidates"].append(deepcopy(article)); evidence.append(annotation); lookup.update(bindings)
    ids = {a["citation_id"] for a in selected["candidates"]}
    coverage = {"retrievedArticles": len(topic["candidates"]), "providedArticles": len(ids), "providedFragments": len(lookup),
                "omittedCitationIds": [a["citation_id"] for a in topic["candidates"] if a["citation_id"] not in ids],
                "selection": "WHOLE_RETRIEVED_ARTICLES_COMPACT_12000_BYTE_LIMIT"}
    return selected, evidence, lookup, coverage


def legal_schema(topic, refs):
    return obj({"topic": enum(topic), "status": enum("POTENTIAL_RISK_NEEDS_REVIEW", "INSUFFICIENT_EVIDENCE"),
                "reason": STRING, "applicationConditions": arr(STRING), "referenceIds": arr(enum(*refs) if refs else STRING)})


def bind_legal(topic, lookup, raw):
    kb.need(dp.strict_schema_ok(raw, legal_schema(topic, lookup)), "INVALID_HYBRID_LEGAL_SCHEMA")
    refs = raw["referenceIds"]
    kb.need(len(set(refs)) == len(refs) and all(r in lookup for r in refs), "INVALID_OR_FOREIGN_LEGAL_REFERENCE")
    # Explicit reference resolution, not text repair or law inference.
    return {"topic": raw["topic"], "status": raw["status"], "reason": raw["reason"],
            "applicationConditions": deepcopy(raw["applicationConditions"]), "citations": [deepcopy(lookup[r]) for r in refs]}


def analyze_hybrid(basis, index, model, *, single_topic=None):
    draft = sb.assemble(basis); exact = sb.compare_against_source(basis, draft)
    kb.need(not exact["issues"], "SOURCE_DRAFT_MISMATCH")
    rows = fact_rows(basis); view = sb.model_render_view(draft)
    packet = evidence_packet(basis, index, index.as_of)
    kb.need(single_topic is None or single_topic in {t["topic"] for t in packet["topics"]}, "UNKNOWN_TRIAL_TOPIC")
    context = {"guard": draft["guard"], "basisDigest": draft["basisDigest"], "agreementState": draft["agreementState"],
               "actorRole": basis["actorRole"], "draftOrigin": draft["draftOrigin"]}
    suggestions_raw = model.generate("DRAFT_GUIDANCE", {"context": context, "facts": view}, suggestion_schema(view), SUGGEST, 1800)
    suggestions = classify_suggestions(rows, suggestions_raw)
    # Rejected wording does not alter the source draft and is not an API failure.
    review_raw = model.generate("CONSISTENCY", {"context": context, "facts": view}, consistency_schema(view), CONSISTENCY, 1800)
    consistency = check_consistency(view, review_raw)
    findings, supplied, coverage, raw_outputs, reference_bindings = [], [], [], [], []
    for t in packet["topics"]:
        if single_topic and t["topic"] != single_topic: continue
        selected, evidence, lookup, limits = compact_topic(t)
        fields = set(t["sourceFields"]); ids = set(fields)
        if "savedTerms" in fields: ids.update(cb.TERM_KEYS)
        if "items" in fields: ids.update(r["id"] for r in rows if r["id"].startswith(("requirement:", "source:")))
        raw = model.generate("LEGAL:" + t["topic"], {"context": context, "topic": t["topic"], "asOfKst": packet["asOfKst"],
                "snapshotSha256": packet["snapshotSha256"], "basisFields": {k: deepcopy(basis[k]) for k in t["sourceFields"]},
                "sourceDraftSections": {i: view[i] for i in view if i in ids}, "evidence": evidence, "coverage": limits},
                legal_schema(t["topic"], lookup), LEGAL, 1200)
        finding = bind_legal(t["topic"], lookup, raw)
        result = {k: deepcopy(packet[k]) for k in ("guard", "basisDigest", "snapshotSha256", "asOfKst")}; result["findings"] = [finding]
        checked = validate_review_output({**packet, "topics": [selected]}, result)
        kb.need(not checked["issues"], "MODEL_LEGAL_CITATION_VALIDATION_FAILED:" + t["topic"])
        findings.append(finding); supplied.append(selected); coverage.append({"topic": t["topic"], **limits})
        raw_outputs.append(raw); reference_bindings.append({"topic": t["topic"], "references": lookup})
    result = {k: deepcopy(packet[k]) for k in ("guard", "basisDigest", "snapshotSha256", "asOfKst")}; result["findings"] = findings
    checked = validate_review_output({**packet, "topics": supplied}, result)
    kb.need(not checked["issues"], "MODEL_LEGAL_REVIEW_VALIDATION_FAILED")
    # The three model stages have run; no claim that advice or legal reasoning is correct.
    return {"status": "HYBRID_PARTIAL_REVIEW_REQUIRED" if single_topic else "HYBRID_FULL_REVIEW_REQUIRED", "protocolVersion": VERSION,
            "sourceBoundDraft": draft, "sourceComparison": exact, "draftGuidanceRaw": suggestions_raw, "draftGuidance": suggestions,
            "consistencyReview": consistency, "legalReviewRaw": raw_outputs, "legalReferenceBindings": reference_bindings,
            "legalReview": result, "legalGuard": checked, "modelEvidence": supplied, "modelEvidenceCoverage": coverage,
            "reviewedTopicCount": len(supplied), "totalTopicCount": len(packet["topics"]), "allowCommit": False,
            "manualReviewRequired": True, "legalValidity": "NOT_DETERMINED", "modelGeneratedAuthoritativeDraft": False}
