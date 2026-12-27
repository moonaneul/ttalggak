"""H3 legal RAG: select official evidence and draft-specific review questions.

No LLM law paraphrasing is authoritative. The model picks traceable source excerpts,
a contract field and a review focus; it proposes clarification/applicability questions.
Server binds the source and renders a labelled reason. Raw model selections and text
are retained, and invalid claims are rejected, never repaired by adding citations.
"""
from __future__ import annotations

from copy import deepcopy
import re

import draft_protocol_v2 as dp
import hybrid_review_v2 as v2
import legal_kb as kb
from local_contract_pipeline import COMMON
from model_eval import obj, arr, enum, STRING

VERSION = "local-contract-hybrid-v3-source-linked-legal-questions"
FOCUS = {
    "SCOPE": {"SCOPE_BOUNDARY": "개발 범위와 제외 범위", "DELIVERABLE": "납품물 정의", "WORK_SPEC": "요구사항의 구체성"},
    "PAYMENT": {"PAYMENT_TRIGGER": "지급 발생 조건", "PAYMENT_DEADLINE": "지급 기일", "ADDITIONAL_COST": "추가 비용의 부담과 협의"},
    "SCHEDULE": {"START_DATE": "착수 일정", "DELIVERY_DATE": "납품 일정", "DELAY_HANDLING": "일정 지연 시 협의"},
    "ACCEPTANCE": {"ACCEPTANCE_CRITERIA": "검수 기준", "REVIEW_PERIOD": "검수 및 재검수 기간", "REVIEW_ACTOR": "검수 주체와 절차"},
    "CHANGE": {"CHANGE_SCOPE": "변경 적용 범위", "CHANGE_AMOUNT": "변경 비용", "CHANGE_APPROVAL": "변경 합의 절차"},
    "DEFECT": {"DEFECT_SCOPE": "하자보수 범위", "DEFECT_PERIOD": "하자보수 기간", "DEFECT_COST": "하자보수 비용 부담"},
    "IP": {"SOURCE_CODE": "소스코드 제공 범위", "RIGHTS_OWNERSHIP": "권리 귀속", "LICENSE_SCOPE": "사용 및 이용 범위"},
    "PRIVACY": {"DATA_SCOPE": "개인정보 처리 범위", "DATA_ROLE": "처리 당사자 역할", "DATA_PROTECTION": "개인정보 보호 조치"},
    "CONFIDENTIALITY": {"SECRET_SCOPE": "비밀정보 범위", "SECRET_ACCESS": "비밀정보 접근 및 제공", "SECRET_PERIOD": "비밀유지 적용 기간"},
    "TERMINATION": {"TERMINATION_TRIGGER": "해제·해지 조건", "TERMINATION_PROCESS": "해제·해지 절차", "TERMINATION_SETTLEMENT": "종료 시 정산 및 자료 처리"},
    "DAMAGES": {"LIABILITY_SCOPE": "손해배상 책임 범위", "LIABILITY_CONDITIONS": "책임 발생 조건", "DAMAGE_CALCULATION": "손해 산정 조건"},
    "DISPUTE": {"DISPUTE_PROCESS": "분쟁 해결 절차", "JURISDICTION": "분쟁 관할 합의", "DISPUTE_RECORD": "분쟁 관련 자료 보존"},
}
GENERAL = {"APPLICABILITY": "법률 적용 대상과 조건", "INSUFFICIENT_INFORMATION": "계약 또는 공식 근거의 부족"}

PROMPT = COMMON + """
역할: 공식 법령 검색 후보와 저장된 계약 원문을 연결해 검토할 질문을 작성한다. 법령 원문은 서버가 표시하므로 법률 규정 내용을 문장으로 다시 인용하거나 설명하지 않는다.
입력 topic, focusOptions, eligibleFactIds, evidence를 읽는다. 검토할 계약 사실 ID 하나(factId), 검토 항목 코드 하나(focusCode), 관련 원문 E번호(primaryReferenceId)를 선택한다. SOURCE_EXCERPT_SELECTABLE만 근거로 쓸 수 있다. 제목-only는 선택하지 않는다.
직접 관련 근거가 있고 추가 검토가 필요하면 POTENTIAL_RISK_NEEDS_REVIEW, 정보나 직접 관련 근거가 없으면 INSUFFICIENT_EVIDENCE로 한다. 위험 상태에서는 반드시 실제 primaryReferenceId를 선택한다. 부족 상태는 NONE이 가능하고 이 경우 additionalReferenceIds는 빈 배열이다.
contractQuestion에는 저장된 계약 조건에 대해 당사자가 확인할 구체적 질문 한 문장을 쓴다. applicationQuestion에는 해당 법령 근거의 적용 대상 또는 사실 전제를 확인할 질문 한 문장을 쓴다. 각각 1~250자이고 물음표로 끝난다.
두 질문은 조문 번호, 법령의 규정 내용, E번호 또는 계약의 유효·무효 판단을 포함하지 않는다. 예를 들어 '납품 완료 후 실제 지급 예정일을 정했나요?', '계약 관계의 유형과 당사자의 역할을 확인했나요?'처럼 질문한다. 이는 작성 형식 예시이며 입력에서 확인되지 않은 조건을 사실로 결정하지 않는다.
출력 키: topic,status,focusCode,factId,primaryReferenceId,additionalReferenceIds,contractQuestion,applicationQuestion. 원문 조문은 선택된 번호를 통해 화면에 따로 표시된다. 계약이 유효하거나 위법이라고 판정하지 않는다.
"""


def focus_options(topic):
    kb.need(topic in FOCUS, "UNKNOWN_LEGAL_FOCUS_TOPIC")
    return {**FOCUS[topic], **GENERAL}


def extra_payload(topic, view):
    return {"focusOptions": focus_options(topic), "eligibleFactIds": list(view),
            "reviewFormat": "SELECT_EVIDENCE_AND_FIELD_ASK_APPLICABILITY_QUESTIONS_ONLY"}


def schema(topic, lookup, view):
    refs, facts = list(lookup), list(view)
    kb.need(bool(facts), "NO_CONTRACT_FIELDS_FOR_LEGAL_TOPIC")
    def branch(status, primary):
        focuses = [k for k in focus_options(topic) if status != "POTENTIAL_RISK_NEEDS_REVIEW" or k != "INSUFFICIENT_INFORMATION"]
        return obj({"topic": enum(topic), "status": enum(status), "focusCode": enum(*focuses), "factId": enum(*facts),
                    "primaryReferenceId": enum(*primary), "additionalReferenceIds": arr(enum(*refs) if refs else STRING),
                    "contractQuestion": STRING, "applicationQuestion": STRING})
    abstain = branch("INSUFFICIENT_EVIDENCE", ["NONE"] + refs)
    return {"anyOf": [branch("POTENTIAL_RISK_NEEDS_REVIEW", refs), abstain]} if refs else abstain


def check_question(q):
    kb.need(type(q) is str and 1 <= len(q.strip()) <= 250 and q.strip().endswith(("?", "？")), "LEGAL_NOT_A_BOUNDED_QUESTION")
    # Do not permit statutory free-form claims in this explicit question-only role.
    # This is a limited lexical guard, not a proof of semantic correctness.
    kb.need(not re.search(r"(?:제\s*)?\d+\s*(?:조|항)|(?<![A-Za-z0-9])E\d{3,}(?![0-9])|규정\s*(?:한다|하므로|하고\s*있|되어\s*있)|무효(?:이다|입니다)|위법(?:이다|입니다)|적법(?:하다|합니다)", q),
            "LEGAL_QUESTION_CONTAINS_STATUTE_OR_DEFINITIVE_CLAIM")


def bind(topic, lookup, view, raw):
    kb.need(dp.strict_schema_ok(raw, schema(topic, lookup, view)), "INVALID_FOCUSED_LEGAL_SCHEMA")
    first, extra = raw["primaryReferenceId"], raw["additionalReferenceIds"]
    kb.need(not (first == "NONE" and extra), "ADDITIONAL_REFERENCE_WITHOUT_PRIMARY")
    refs = ([] if first == "NONE" else [first]) + extra
    kb.need(len(set(refs)) == len(refs) and all(i in lookup for i in refs), "INVALID_OR_FOREIGN_LEGAL_REFERENCE")
    if raw["status"] == "POTENTIAL_RISK_NEEDS_REVIEW": kb.need(bool(refs), "MISSING_PRIMARY_LEGAL_REFERENCE")
    check_question(raw["contractQuestion"]); check_question(raw["applicationQuestion"])
    selected_fact, focus = raw["factId"], focus_options(topic)[raw["focusCode"]]
    # The reason is deliberately a server rendering of the selected review code,
    # not a model's legal conclusion and not a repair of any previous LLM prose.
    reason = (f"{focus}: 저장된 계약 조건과 선택한 공식 근거의 적용 여부 확인 필요. " if raw["status"] == "POTENTIAL_RISK_NEEDS_REVIEW" else
              f"{focus}: 제공된 자료만으로 법률적 판단을 보류함. ") + "AI 확인 질문: " + raw["contractQuestion"]
    finding = {"topic": topic, "status": raw["status"], "reason": reason, "applicationConditions": [raw["applicationQuestion"]],
               "citations": [deepcopy(lookup[i]) for i in refs]}
    structured = {"reasonOrigin": "SERVER_RENDERED_FOCUS_AND_RAW_MODEL_QUESTION", "focusCode": raw["focusCode"], "focusLabel": focus,
                  "sourceFactId": selected_fact, "sourceFactState": view[selected_fact]["state"], "sourceFact": deepcopy(view[selected_fact]),
                  "contractQuestion": raw["contractQuestion"], "applicationQuestion": raw["applicationQuestion"], "referenceIds": refs,
                  "legalApplicability": "UNVERIFIED", "requiresExpertReview": True, "modelParaphrasedLaw": False}
    return finding, structured


class LegalAdapter:
    PROMPT = PROMPT
    extra_payload = staticmethod(extra_payload)
    schema = staticmethod(schema)
    bind = staticmethod(bind)


def analyze_v3(basis, index, model, *, single_topic=None, targeted=False, legal_only=False, checkpoint=None):
    return v2.analyze_v2(basis, index, model, single_topic=single_topic, targeted=targeted, checkpoint=checkpoint,
                         legal_adapter=LegalAdapter, legal_only=legal_only, protocol_version=VERSION)
