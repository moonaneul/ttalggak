"""After hybrid H1: deterministic math/structure, semantic questions, grounded legal output.

The H1 failure is not repaired or converted into a pass. V2 narrows model authority,
and can run an explicitly labelled targeted two-stage regression without rerunning
the draft-guidance stage. No business writes; no external inference.
"""
from __future__ import annotations

from copy import deepcopy
import re

import contract_basis as cb
import draft_protocol_v2 as dp
import hybrid_contract_pipeline as h1
import legal_kb as kb
from legal_review_basis import evidence_packet, validate_review_output
from local_contract_pipeline import COMMON, fact_rows
from model_eval import obj, arr, enum, STRING
import source_bound_contract as sb

VERSION = "local-contract-hybrid-v2-verified-structure-grounded-review"
NUMERIC_IDS = {"amountWon", "baseAmountWon", "durationDays", "baseDurationDays"}
SEMANTIC = COMMON + """
역할: 계약 의미의 명확성 검토. 구조·금액 합계·기간 합계 검증은 서버가 수행했으며 model은 재계산하거나 오류를 판정하지 않는다.
semanticFacts에 있는 각 항목의 원문과 화면 표시 내용을 읽고, 당사자 합의가 더 필요한 경우 CLARIFY_WITH_PARTIES를 선택하여 원문에 기반한 구체적 질문 하나를 작성한다. 실제 모순이 의심되는 경우에도 사실로 단정하지 말고 당사자에게 확인할 질문으로 제시한다.
확인할 모호성이 없으면 NO_OBVIOUS_ISSUE를 선택하고 question은 빈 문자열이다. 질문은 200자 이내 자연스러운 한국어이며 물음표로 끝낸다. 기존 합의 금액·기간이 불일치한다고 판단하거나 조건을 임의로 결정하지 않는다. 참고/제안 자료는 합의 조건이 아니다.
응답: {"status":"SEMANTIC_REVIEW_ONLY","review":{"입력 factId":{"kind":"CLARIFY_WITH_PARTIES","question":"구체적으로 무엇을 확인해야 하나요?"}}}. semanticFacts의 모든 키를 정확히 한 번 포함한다.
"""

LEGAL = COMMON + """
역할: 공식 법령 근거 검토 담당. 제공된 evidence의 각 fragment에는 고유 referenceId(E번호)가 있다. SOURCE_EXCERPT_SELECTABLE만 선택할 수 있고 HEADING_ONLY_NOT_SELECTABLE은 조문 제목으로서 근거로 선택하지 않는다. 실제 적용 여부가 확인되지 않은 법령 후보이므로 법적 보증이나 위법/무효를 단정하지 않는다.
검토할 법률 위험의 구체적인 원문 근거가 있으면 POTENTIAL_RISK_NEEDS_REVIEW, 관련 근거 또는 사실이 부족하면 INSUFFICIENT_EVIDENCE를 선택한다.
위험이 있으면 반드시 primaryReferenceId에 해당 원문 fragment의 E번호 하나를 고른다. 둘 이상의 조항을 이용한 경우 additionalReferenceIds에 다른 E번호를 추가한다. 근거 부족 시 primaryReferenceId를 NONE으로 선택할 수 있으며, 이때 additionalReferenceIds는 빈 배열이고 법령의 내용이나 조문을 인용하지 않는다.
reason에는 해당 계약의 위험 또는 보류 이유를 한두 문장으로 작성한다. primaryApplicationCondition에는 법률이 실제 적용되는지 확인할 계약 유형과 사실 조건을 구체적으로 쓴다. risk이면 빈 문자열이 될 수 없다. 추가 전제 조건은 additionalConditions에 쓴다.
법령명과 조문·시행 버전은 서버가 선택된 referenceId에 결합하여 표시한다. 문장 안에 법령 번호를 임의로 쓰지 말고, 근거가 필요하면 선택한 E번호만 사용한다. 다른 프로젝트, 외부 정보, 미적용 AI 문구를 사용하지 않는다.
응답 키는 topic,status,primaryReferenceId,additionalReferenceIds,reason,primaryApplicationCondition,additionalConditions이다.
"""


def numeric_check(basis):
    cb.validate_basis(basis)
    additions = [{"requirementId": i["requirementId"], "amountWon": i["additionalAmountWon"], "days": i["additionalDays"]} for i in basis["items"]]
    amount = basis["baseAmountWon"] + sum(i["amountWon"] for i in additions)
    days = basis["baseDurationDays"] + sum(i["days"] for i in additions)
    kb.need(amount == basis["amountWon"] and days == basis["durationDays"], "DETERMINISTIC_TOTAL_MISMATCH")
    return {"status": "EXACT_ARITHMETIC_MATCH_ONLY", "baseAmountWon": basis["baseAmountWon"], "baseDurationDays": basis["baseDurationDays"],
            "additions": additions, "computedAmountWon": amount, "computedDurationDays": days,
            "savedAmountWon": basis["amountWon"], "savedDurationDays": basis["durationDays"],
            "paymentAmountStatus": "EXACT_MATCH" if basis["payments"] else "UNRESOLVED_NOT_CHECKED", "modelMayRecalculate": False}


def semantic_schema(ids):
    return obj({"status": enum("SEMANTIC_REVIEW_ONLY"), "review": obj({i: obj({"kind": enum("NO_OBVIOUS_ISSUE", "CLARIFY_WITH_PARTIES"), "question": STRING}) for i in ids})})


def semantic_result(ids, raw):
    kb.need(dp.strict_schema_ok(raw, semantic_schema(ids)), "INVALID_SEMANTIC_REVIEW_SCHEMA")
    results = []
    for fid, item in raw["review"].items():
        q = item["question"].strip(); problems = []
        if item["kind"] == "NO_OBVIOUS_ISSUE" and q: problems.append("UNEXPECTED_QUESTION")
        if item["kind"] == "CLARIFY_WITH_PARTIES" and not (0 < len(q) <= 200 and q.endswith(("?", "？"))): problems.append("NOT_A_CONCISE_CLARIFICATION_QUESTION")
        if re.search(r"(금액|총액|기간|일수|합계).{0,70}(불일치|일치하지\s*않|맞지\s*않|틀리|차이가\s*있)", q): problems.append("UNAUTHORIZED_MODEL_ARITHMETIC_ASSERTION")
        results.append({"factId": fid, "kind": item["kind"], "rawQuestion": item["question"], "issues": problems,
                        "status": "REJECTED_NOT_APPLIED" if problems else ("USER_CONFIRMATION_REQUIRED" if q else "NO_QUESTION_FROM_MODEL"), "applied": False})
    return {"status": "SEMANTIC_ADVISORY_ONLY", "findings": results, "modelDecidesArithmetic": False, "allowCommit": False}


def grounded_legal_schema(topic, refs):
    ids = list(refs)
    def branch(status, primary):
        return obj({"topic": enum(topic), "status": enum(status), "primaryReferenceId": enum(*primary),
                    "additionalReferenceIds": arr(enum(*ids) if ids else STRING), "reason": STRING,
                    "primaryApplicationCondition": STRING, "additionalConditions": arr(STRING)})
    abstain = branch("INSUFFICIENT_EVIDENCE", ["NONE"] + ids)
    # Risk has a required real reference ID in the schema, not an optional array.
    return {"anyOf": [branch("POTENTIAL_RISK_NEEDS_REVIEW", ids), abstain]} if ids else abstain


def review_evidence(topic):
    selected, evidence, lookup, coverage = h1.compact_topic(topic)
    # An article title alone is not a normative excerpt. Retain its original
    # context but remove it from model-selectable evidence IDs.
    for article, shown in zip(selected["candidates"], evidence):
        number = str(article["article_no"]).lstrip("0") or "0"
        branch = str(article["article_branch"]).lstrip("0") or "0"
        header = f"제{number}조" + (f"의{branch}" if branch != "0" else "")
        titled = header + (f"({article['title']})" if article["title"] else "")
        def compact(s): return "".join(s.split())
        for f in shown["fragments"]:
            if compact(f["text"]) in (compact(header), compact(titled)):
                f["referenceRole"] = "HEADING_ONLY_NOT_SELECTABLE"
                lookup.pop(f["referenceId"], None)
            else: f["referenceRole"] = "SOURCE_EXCERPT_SELECTABLE"
    return selected, evidence, lookup, {**coverage, "selectableFragments": len(lookup), "headingOnlyFragments": coverage["providedFragments"] - len(lookup)}


def grounded_legal_result(topic, selected, lookup, raw):
    kb.need(dp.strict_schema_ok(raw, grounded_legal_schema(topic, lookup)), "INVALID_GROUNDED_LEGAL_SCHEMA")
    first, extra = raw["primaryReferenceId"], raw["additionalReferenceIds"]
    kb.need(not (first == "NONE" and extra), "ADDITIONAL_REFERENCE_WITHOUT_PRIMARY")
    refs = ([] if first == "NONE" else [first]) + extra
    kb.need(len(set(refs)) == len(refs) and all(i in lookup for i in refs), "INVALID_OR_FOREIGN_LEGAL_REFERENCE")
    kb.need(bool(raw["reason"].strip()) and len(raw["reason"]) <= 2000, "INVALID_LEGAL_REASON")
    cond = raw["primaryApplicationCondition"]
    conditions = ([cond] if cond.strip() else []) + raw["additionalConditions"]
    kb.need(all(0 < len(c.strip()) <= 1000 for c in conditions), "INVALID_LEGAL_APPLICATION_CONDITION")
    if raw["status"] == "POTENTIAL_RISK_NEEDS_REVIEW":
        kb.need(bool(refs) and bool(cond.strip()), "MISSING_PRIMARY_EVIDENCE_OR_CONDITION")
    prose = "\n".join([raw["reason"], *conditions]); cited_ids = {lookup[i]["citationId"] for i in refs}
    # If the model uses article numbers despite the instructions, they must match a
    # selected article. A matching number cannot establish legal applicability.
    known = {(str(a["article_no"]).lstrip("0") or "0", str(a["article_branch"]).lstrip("0") or "0")
             for a in selected["candidates"] if a["citation_id"] in cited_ids}
    for number, branch, paragraph in re.findall(r"(?:제\s*)?(\d+)\s*조(?:\s*의\s*(\d+))?(?:\s*제\s*(\d+)\s*항)?", prose):
        pair = (number.lstrip("0") or "0", branch.lstrip("0") or "0")
        kb.need(pair in known, "UNBOUND_ARTICLE_MENTION")
        if paragraph:
            permitted = {a["citation_id"] for a in selected["candidates"] if (str(a["article_no"]).lstrip("0") or "0", str(a["article_branch"]).lstrip("0") or "0") == pair}
            kb.need(any(lookup[i]["citationId"] in permitted and re.search(r"/P0*" + str(int(paragraph)) + r"(?:/|$)", lookup[i]["locator"]) for i in refs), "UNBOUND_PARAGRAPH_MENTION")
    for mention in re.findall(r"(?<![A-Za-z0-9])E\d{3,}(?![0-9])", prose): kb.need(mention in refs, "UNBOUND_REFERENCE_MENTION")
    return {"topic": topic, "status": raw["status"], "reason": raw["reason"], "applicationConditions": conditions,
            "citations": [deepcopy(lookup[i]) for i in refs]}


def analyze_v2(basis, index, model, *, single_topic=None, targeted=False, checkpoint=None,
               legal_adapter=None, legal_only=False, protocol_version=None):
    kb.need(not legal_only or (targeted and legal_adapter is not None), "LEGAL_ONLY_REQUIRES_EXPLICIT_TARGETED_ADAPTER")
    def save(stage, data):
        if checkpoint: checkpoint(stage, data)
    draft = sb.assemble(basis); exact = sb.compare_against_source(basis, draft); numbers = numeric_check(basis)
    kb.need(not exact["issues"], "SOURCE_DRAFT_MISMATCH")
    save("SOURCE_DRAFT", {"draft": draft, "sourceComparison": exact, "numericCheck": numbers})
    view = sb.model_render_view(draft); rows = fact_rows(basis)
    semantic_view = {i: v for i,v in view.items() if i not in NUMERIC_IDS}
    packet = evidence_packet(basis, index, index.as_of)
    kb.need(single_topic is None or single_topic in {t["topic"] for t in packet["topics"]}, "UNKNOWN_TRIAL_TOPIC")
    context = {"guard": draft["guard"], "basisDigest": draft["basisDigest"], "agreementState": draft["agreementState"],
               "actorRole": basis["actorRole"], "draftOrigin": draft["draftOrigin"]}
    if targeted:
        guidance = {"status": "NOT_EXECUTED_TARGETED_REVIEW_REGRESSION", "suggestions": []}
    else:
        raw = model.generate("DRAFT_GUIDANCE", {"context": context, "facts": view}, h1.suggestion_schema(view), h1.SUGGEST, 1800)
        guidance = {"status": "ADVISORY_ONLY", "suggestions": h1.classify_suggestions(rows, raw), "raw": raw}
    save("DRAFT_GUIDANCE", guidance)
    if legal_only:
        kb.need(targeted and legal_adapter is not None, "LEGAL_ONLY_REQUIRES_EXPLICIT_TARGETED_ADAPTER")
        semantic = {"status": "NOT_EXECUTED_LEGAL_ONLY_REGRESSION", "findings": []}
    else:
        raw = model.generate("SEMANTIC_REVIEW", {"context": context, "deterministicNumberCheck": numbers, "semanticFacts": semantic_view},
                             semantic_schema(semantic_view), SEMANTIC, 1300)
        save("SEMANTIC_REVIEW_RAW", raw)
        semantic = semantic_result(semantic_view, raw)
    save("SEMANTIC_REVIEW", semantic)
    findings, supplied, coverage, raw_outputs, reference_bindings, focus_bindings = [], [], [], [], [], []
    for t in packet["topics"]:
        if single_topic and t["topic"] != single_topic: continue
        selected, evidence, lookup, limits = review_evidence(t)
        fields = set(t["sourceFields"]); ids = set(fields)
        if "savedTerms" in fields: ids.update(cb.TERM_KEYS)
        if "items" in fields: ids.update(r["id"] for r in rows if r["id"].startswith(("requirement:", "source:")))
        relevant_view = {i: view[i] for i in view if i in ids}
        payload = {"context": context, "topic": t["topic"], "asOfKst": packet["asOfKst"],
            "snapshotSha256": packet["snapshotSha256"], "basisFields": {k: deepcopy(basis[k]) for k in t["sourceFields"]},
            "sourceDraftSections": relevant_view, "evidence": evidence, "coverage": limits}
        if legal_adapter is not None and hasattr(legal_adapter, "prepare"):
            lookup, relevant_view = legal_adapter.prepare(payload, lookup, relevant_view)
            save("LEGAL_INPUT:" + t["topic"], {"payload": payload, "eligibleReferences": lookup})
        if legal_adapter is None:
            schema, prompt = grounded_legal_schema(t["topic"], lookup), LEGAL
        else:
            payload.update(legal_adapter.extra_payload(t["topic"], relevant_view))
            schema = legal_adapter.schema(t["topic"], lookup, relevant_view)
            prompt = legal_adapter.prompt_for(t["topic"]) if hasattr(legal_adapter, "prompt_for") else legal_adapter.PROMPT
        raw = model.generate("LEGAL:" + t["topic"], payload, schema, prompt, 1200)
        save("LEGAL_RAW:" + t["topic"], {"output": raw, "references": lookup, "selected": selected, "coverage": limits})
        if legal_adapter is None:
            finding = grounded_legal_result(t["topic"], selected, lookup, raw)
        else:
            finding, structured = legal_adapter.bind(t["topic"], lookup, relevant_view, raw)
            save("LEGAL_FOCUS:" + t["topic"], structured)
            focus_bindings.append({"topic":t["topic"], **structured})
        one = {k: deepcopy(packet[k]) for k in ("guard", "basisDigest", "snapshotSha256", "asOfKst")}; one["findings"] = [finding]
        checked = validate_review_output({**packet, "topics": [selected]}, one)
        save("LEGAL_GUARD:" + t["topic"], checked)
        kb.need(not checked["issues"], "MODEL_LEGAL_CITATION_VALIDATION_FAILED:" + t["topic"])
        findings.append(finding); supplied.append(selected); coverage.append({"topic": t["topic"], **limits}); raw_outputs.append(raw)
        reference_bindings.append({"topic": t["topic"], "references": lookup})
    result = {k: deepcopy(packet[k]) for k in ("guard", "basisDigest", "snapshotSha256", "asOfKst")}; result["findings"] = findings
    checked = validate_review_output({**packet, "topics": supplied}, result)
    kb.need(not checked["issues"], "MODEL_LEGAL_REVIEW_VALIDATION_FAILED")
    return {"status": "HYBRID_LEGAL_ONLY_REVIEW_REQUIRED" if legal_only else ("HYBRID_TARGETED_REVIEW_REQUIRED" if targeted else ("HYBRID_PARTIAL_REVIEW_REQUIRED" if single_topic else "HYBRID_FULL_REVIEW_REQUIRED")),
            "protocolVersion": protocol_version or VERSION, "sourceBoundDraft": draft, "sourceComparison": exact, "numericCheck": numbers,
            "draftGuidance": guidance, "semanticReview": semantic, "legalReviewRaw": raw_outputs, "legalReferenceBindings": reference_bindings,
            "legalReview": result, "legalGuard": checked, "modelEvidence": supplied, "modelEvidenceCoverage": coverage, "legalFocusBindings": focus_bindings,
            "reviewedTopicCount": len(supplied), "totalTopicCount": len(packet["topics"]), "allowCommit": False,
            "manualReviewRequired": True, "legalValidity": "NOT_DETERMINED", "modelGeneratedAuthoritativeDraft": False,
            "fullPipelineExecutedThisRun": not targeted}
