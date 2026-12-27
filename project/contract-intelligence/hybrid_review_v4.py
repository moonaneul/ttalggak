"""H4: source-linked legal issue triage with controlled applicability checks.

Application questions are server-authored factual prompts chosen by the model
from a versioned catalog. They are not legal rules or automatic determinations.
H3 raw responses remain rejected under H3; no retrospective output repair.
"""
from __future__ import annotations

from copy import deepcopy

import draft_protocol_v2 as dp
import hybrid_review_v2 as v2
import hybrid_review_v3 as v3
import legal_kb as kb
from local_contract_pipeline import COMMON
from model_eval import obj, arr, enum, STRING

VERSION = "local-contract-hybrid-v4-source-linked-applicability-codes"
CHECK_CATALOG_VERSION = "contract-applicability-factual-checks-v1"
GENERAL_CHECKS = {
    "CONTRACT_TYPE": "실제 업무 수행 방식과 계약의 유형을 확인했나요?",
    "PARTY_ROLES": "계약 당사자의 지위, 실제 역할 및 거래 관계를 확인했나요?",
    "MORE_FACTS_REQUIRED": "법률 적용을 검토할 추가 계약 자료나 사실관계가 필요한가요?",
}
TOPIC_CHECKS = {
    "SCOPE": {"WORK_COMPLETION": "완료해야 할 결과물과 업무 수행의 범위를 확인했나요?", "EXCLUDED_WORK": "별도 협의가 필요한 작업과 이미 합의된 작업을 구분했나요?"},
    "PAYMENT": {"DELIVERY_OR_COMPLETION": "납품물 인도 여부, 작업 완료 시점 및 검수 절차를 확인했나요?", "AGREED_PAYMENT_TIMING": "합의한 지급 발생 조건과 실제 지급 기일, 결재 지연 시 처리 방법을 확인했나요?", "PAYMENT_PARTY_RELATION": "대금을 지급하는 당사자와 실제 거래 형태, 별도 지급 합의의 존재를 확인했나요?"},
    "SCHEDULE": {"TIME_OBLIGATION": "착수 조건, 납품 예정일 및 일정 지연의 원인을 확인했나요?", "TIME_EXTENSION": "일정 연장에 관한 기존 합의와 변경 절차를 확인했나요?"},
    "ACCEPTANCE": {"ACTUAL_INSPECTION": "납품 방식, 검수 담당자, 검수 기한 및 결과 통지 방식을 확인했나요?", "ACCEPTANCE_AGREEMENT": "당사자가 합의한 검수 기준과 재검수 조건을 확인했나요?"},
    "CHANGE": {"CHANGE_CONSENT": "최초 합의 범위와 변경 요청, 변경 비용 및 기간에 관한 당사자 동의 여부를 확인했나요?"},
    "DEFECT": {"DEFECT_FACTS": "하자의 내용, 발생 시점, 기존 검수 상태와 하자보수 합의를 확인했나요?"},
    "IP": {"CREATION_AND_RIGHTS": "직접 제작한 결과물, 기존 자산, 외부 라이선스 및 권리 귀속 합의를 구분했나요?", "RIGHTS_USE": "소스코드 인도와 사용·수정·재배포 범위에 관한 합의를 확인했나요?"},
    "PRIVACY": {"DATA_HANDLING": "실제로 처리하는 개인정보 종류, 목적, 접근 권한 및 당사자의 처리 역할을 확인했나요?", "DATA_SECURITY": "정보의 보관·삭제·재위탁 및 보호조치에 관한 실제 계약 조건을 확인했나요?"},
    "CONFIDENTIALITY": {"SECRET_HANDLING": "비밀로 관리되는 정보, 공개 범위, 접근자 및 관리 방법을 확인했나요?"},
    "TERMINATION": {"TERMINATION_FACTS": "계약 종료 사유, 현재 이행 상태, 통지와 종료 시 정산 조건을 확인했나요?"},
    "DAMAGES": {"LOSS_AND_CAUSE": "실제 손해, 발생 원인, 책임 범위와 손해배상 합의 내용을 확인했나요?"},
    "DISPUTE": {"DISPUTE_AGREEMENT": "분쟁 해결 방식, 관할에 관한 합의 및 당사자의 거래 관계를 확인했나요?"},
}

PROMPT = COMMON + """
역할: 계약의 검토 필요 항목과 공식 법령 원문 후보를 연결하는 검토 보조. 법적 결론은 내리지 않는다.
topic, focusOptions, applicabilityCheckOptions, eligibleFactIds, evidence를 읽고 해당 계약에 구체적으로 필요한 검토 항목을 선택한다.
factId는 해당 계약 원문 필드, focusCode는 검토 초점, applicabilityCheckCode는 적용 여부를 확인하기 위해 필요한 사실관계 질문 코드다. 질문 문구는 서버가 표시한다. 코드에 대응하는 법률이 실제 적용된다는 뜻은 아니다.
관련 근거가 있고 추가 확인 필요하면 POTENTIAL_RISK_NEEDS_REVIEW와 실제 원문 E번호 primaryReferenceId를 선택한다. 직접 관련 근거 또는 정보가 부족하면 INSUFFICIENT_EVIDENCE를 선택할 수 있다. 제목-only는 근거가 아니다. NONE이면 additionalReferenceIds는 빈 배열이다.
contractQuestion은 선택한 원문 필드에 대한 구체적 질문 하나를 자연스러운 한국어로 작성한다. 1~250자, 물음표로 끝낸다. 법령 번호, 법률 규정 서술, E번호, 위법/유효/무효 판단, 미확정 금액·날짜를 사실로 단정하지 않는다.
출력 키: topic,status,focusCode,factId,primaryReferenceId,additionalReferenceIds,applicabilityCheckCode,contractQuestion. applicationQuestion 등 법률 자유 서술 필드는 작성하지 않는다. 정확한 법령 원문과 검토 항목은 서버가 별도 표시한다.
"""


def check_options(topic):
    kb.need(topic in TOPIC_CHECKS, "UNKNOWN_APPLICABILITY_TOPIC")
    return {**TOPIC_CHECKS[topic], **GENERAL_CHECKS}


def extra_payload(topic, view):
    return {"focusOptions": v3.focus_options(topic), "eligibleFactIds": list(view),
            "applicabilityCheckOptions": check_options(topic),
            "reviewFormat": "SELECT_EVIDENCE_FIELD_FOCUS_AND_APPLICABILITY_CODE"}


def schema(topic, lookup, view):
    refs, facts = list(lookup), list(view)
    kb.need(bool(facts), "NO_CONTRACT_FIELDS_FOR_LEGAL_TOPIC")

    def branch(status, primary):
        focuses = [k for k in v3.focus_options(topic) if status != "POTENTIAL_RISK_NEEDS_REVIEW" or k != "INSUFFICIENT_INFORMATION"]
        return obj({"topic": enum(topic), "status": enum(status), "focusCode": enum(*focuses), "factId": enum(*facts),
                    "primaryReferenceId": enum(*primary), "additionalReferenceIds": arr(enum(*refs) if refs else STRING),
                    "applicabilityCheckCode": enum(*check_options(topic)), "contractQuestion": STRING})
    abstain = branch("INSUFFICIENT_EVIDENCE", ["NONE"] + refs)
    return {"anyOf": [branch("POTENTIAL_RISK_NEEDS_REVIEW", refs), abstain]} if refs else abstain


def bind(topic, lookup, view, raw):
    kb.need(dp.strict_schema_ok(raw, schema(topic, lookup, view)), "INVALID_CODED_LEGAL_SCHEMA")
    first, extra = raw["primaryReferenceId"], raw["additionalReferenceIds"]
    kb.need(not (first == "NONE" and extra), "ADDITIONAL_REFERENCE_WITHOUT_PRIMARY")
    refs = ([] if first == "NONE" else [first]) + extra
    kb.need(len(set(refs)) == len(refs) and all(i in lookup for i in refs), "INVALID_OR_FOREIGN_LEGAL_REFERENCE")
    if raw["status"] == "POTENTIAL_RISK_NEEDS_REVIEW":
        kb.need(bool(refs), "MISSING_PRIMARY_LEGAL_REFERENCE")
    v3.check_question(raw["contractQuestion"])
    fact_id, label = raw["factId"], v3.focus_options(topic)[raw["focusCode"]]
    app_code = raw["applicabilityCheckCode"]
    app_question = check_options(topic)[app_code]
    reason = (f"{label}: 저장된 계약 정보와 선택된 공식 근거의 관련성 및 실제 적용 여부를 확인해야 합니다. "
              if raw["status"] == "POTENTIAL_RISK_NEEDS_REVIEW" else
              f"{label}: 제공된 자료만으로 법률 판단을 보류합니다. ") + "AI 확인 질문: " + raw["contractQuestion"]
    finding = {"topic": topic, "status": raw["status"], "reason": reason,
               "applicationConditions": [app_question], "citations": [deepcopy(lookup[i]) for i in refs]}
    structured = {"reasonOrigin": "SERVER_RENDERED_FOCUS_AND_RAW_MODEL_QUESTION", "focusCode": raw["focusCode"], "focusLabel": label,
                  "sourceFactId": fact_id, "sourceFactState": view[fact_id]["state"], "sourceFact": deepcopy(view[fact_id]),
                  "contractQuestion": raw["contractQuestion"], "applicationQuestion": app_question,
                  "applicationQuestionOrigin": "SERVER_FACTUAL_CHECK_CATALOG_MODEL_SELECTED",
                  "applicabilityCheckCode": app_code, "checkCatalogVersion": CHECK_CATALOG_VERSION,
                  "referenceIds": refs, "legalApplicability": "UNVERIFIED", "requiresExpertReview": True,
                  "modelParaphrasedLaw": False}
    return finding, structured


class LegalAdapter:
    PROMPT = PROMPT
    extra_payload = staticmethod(extra_payload)
    schema = staticmethod(schema)
    bind = staticmethod(bind)


def analyze_v4(basis, index, model, *, single_topic=None, targeted=False, legal_only=False, checkpoint=None):
    return v2.analyze_v2(basis, index, model, single_topic=single_topic, targeted=targeted, checkpoint=checkpoint,
                         legal_adapter=LegalAdapter, legal_only=legal_only, protocol_version=VERSION)
