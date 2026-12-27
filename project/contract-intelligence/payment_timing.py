"""Local payment timing triage. Rule observations and model output stay separate."""
from __future__ import annotations
from copy import deepcopy
import re
import hybrid_review_v2 as v2
import hybrid_review_v4 as v4
import legal_kb as kb

VERSION = "local-contract-hybrid-v5.2-payment-timing"
TIMING = re.compile(r"(?:\d+|[일이삼사오육칠팔구십한두세네]+)\s*(?:영업일|일|개월|주일|주)\s*(?:내|이내|까지|후|안에)|즉시|동시|당일|익일|다음\s*날|지체\s*없이|\d{1,2}\s*월\s*\d{1,2}\s*일|\d{4}[-./]\d{1,2}[-./]\d{1,2}|매월\s*\d+\s*일")
APPROVAL = re.compile(r"결재|내부\s*승인|지급\s*승인|회계\s*승인")
DEADLINE = re.compile(r"기한|기일|지급일|언제|며칠|시한|지급\s*시점|지급\s*시기|지급\s*일정")
PROMPT = v4.PROMPT + """
PAYMENT 검토에서는 paymentTiming을 먼저 보고, 지급이 발생하는 사건과 실제 지급 기한을 구별한다.
지급 검토 질문 하나에 가장 직접적인 근거 하나만 primaryReferenceId로 고른다. additionalReferenceIds는 빈 배열 []로 둔다. 같은 번호를 두 번 쓰지 않는다.
paymentReferenceOptions에 없는 번호나 참고 문단은 인용하지 않는다. 근거가 부족하면 INSUFFICIENT_EVIDENCE와 NONE을 선택한다.
지급일 필드가 비어 있어도 원문에 상대 기한이 있을 수 있다. 원문에 명시된 기한이 없을 때는 구체적인 지급 조건을 짚고 지급 지연 시 최종 기한을 질문한다. 내부 승인 등이 지급 전제라면 그 조건을 직접 언급한다.
법률 적용 대상 확인 문구를 contractQuestion에 복사하지 않는다. 보수액 산정, 여행, 공시 등 쟁점과 다른 문단은 인용하지 않는다. 적용 가능성이 불분명하면 근거 부족을 선택한다. 선택 가능한 문단도 적용이 확정된 것은 아니다.
"""


def observe(payments):
    if not payments:
        return {"state":"NO_SAVED_PAYMENT", "dueDate":None, "mentionsApproval":False, "timingCue":None}
    p = payments[0]
    text = p["conditionText"]
    cue = TIMING.search(text)
    state = "DATED" if p["dueDate"] else "TEXT_TIMING_REQUIRES_REVIEW" if cue else "NO_DATE_OR_RECOGNIZED_TIMING"
    return {"state":state,"dueDate":p["dueDate"],"mentionsApproval":bool(APPROVAL.search(text)),
            "timingCue":cue.group() if cue else None}


def timing_fragment(text):
    # A lexical topic filter, never an assertion of applicability.
    return (not re.search(r"여행자|공시대상|공시하여|여행의 종료|구매대금이나 사용대가",text)
            and bool(re.search(r"지급|보수|대금",text))
            and bool(re.search(r"시기|기일|기한|지체\s*없이|동시에|지급일|이내|인도한\s*날",text)))


def prepare(payload, lookup, view):
    if payload["topic"] != "PAYMENT":
        return lookup,view
    view = {k:v for k,v in view.items() if k in ("paymentClause","payments")}
    payload["sourceDraftSections"] = view
    fields = payload["basisFields"]
    fields["savedTerms"] = {k:v for k,v in fields["savedTerms"].items() if k=="paymentClause"}
    payload["paymentTiming"] = observe(fields["payments"])
    allowed = {}
    for article in payload["evidence"]:
        for fragment in article["fragments"]:
            alias = fragment["referenceId"]
            if alias not in lookup: continue
            if timing_fragment(fragment["text"]):
                allowed[alias] = lookup[alias]
            else:
                fragment["referenceRole"] = "CONTEXT_ONLY_NOT_TIMING_EVIDENCE"
    payload["coverage"]["paymentTimingEligibleFragments"] = len(allowed)
    # Retain whole articles in evidence records, remove off-topic articles only
    # from the model input. Fragment aliases are deliberately not renumbered.
    shown = [a for a in payload["evidence"] if any(f["referenceId"] in allowed for f in a["fragments"])]
    payload["coverage"]["paymentTimingModelArticles"] = len(shown)
    payload["evidence"] = shown
    payload["paymentReferenceOptions"] = list(allowed)
    payload["paymentConditionToReview"] = fields["payments"][0]["conditionText"] if fields["payments"] else None
    return allowed,view


class Adapter(v4.LegalAdapter):
    prepare = staticmethod(prepare)

    @staticmethod
    def schema(topic, lookup, view):
        schema = v4.schema(topic, lookup, view)
        if topic == "PAYMENT":
            # Constrain generation, never repair or accept an invalid model response.
            # Replace only the question field, not the shared v4 STRING schema.
            for branch in schema.get("anyOf", [schema]):
                branch["properties"]["contractQuestion"] = {
                    "type": "string", "pattern": r'^[^"\\\r\n?？]{1,180}[?？]$',
                }
        return schema

    @staticmethod
    def prompt_for(topic):
        return PROMPT if topic == "PAYMENT" else v4.PROMPT

    @staticmethod
    def extra_payload(topic, view):
        data=v4.extra_payload(topic,view)
        if topic=="PAYMENT":
            # Do not provide fully formed server questions for the model to echo.
            data["applicabilityCheckOptions"]=list(v4.check_options(topic))
            data["questionTask"]="지급 조건 원문에 적힌 지급 전제와 기한을 함께 확인하는 한 문장의 질문을 작성하세요. 미정인 지급 시점은 언제까지 지급할 것인지 직접 물으세요. 지급 의무의 발생, 지급 거절이나 미지급을 추측하지 마세요. 계약을 다시 쓰지 말고 짧은 존댓말로 질문하세요."
        return data


def quality(observation, raw):
    issues = []
    question = raw["contractQuestion"]
    if observation["state"] == "NO_DATE_OR_RECOGNIZED_TIMING":
        if not DEADLINE.search(question): issues.append("PAYMENT_TIMING_NOT_QUESTIONED")
        if observation["mentionsApproval"] and not APPROVAL.search(question):
            issues.append("APPROVAL_DEPENDENCY_NOT_QUESTIONED")
    if re.search(r"(?:지급|의무).{0,20}(?:발생하지|없다는|면제|소멸|거절|하지\s*않아도|하지\s*않는다는|않아도)|무효|유효|위법|적법|지급할 필요가 없",question):
        issues.append("UNVERIFIED_LEGAL_PREMISE")
    if raw["status"] == "INSUFFICIENT_EVIDENCE": issues.append("INSUFFICIENT_EVIDENCE")
    if raw["focusCode"] not in ("PAYMENT_TRIGGER","PAYMENT_DEADLINE","APPLICABILITY"):
        issues.append("FOCUS_OUTSIDE_PAYMENT_TIMING")
    if re.search(r"\d+\s*(?:원|만원|일|개월|주|년|월)|\d{4}[-./]",question):
        issues.append("NUMERIC_CLAIM_REQUIRES_REVIEW")
    return {"status":"HELD_FOR_REVIEW" if issues else "CHECKED_REQUIRES_HUMAN_REVIEW",
            "issues":issues,"legalValidity":"NOT_DETERMINED","allowCommit":False}


def analyze_v5(basis,index,model,*,single_topic=None,targeted=False,legal_only=False,checkpoint=None):
    result = v2.analyze_v2(basis,index,model,single_topic=single_topic,targeted=targeted,checkpoint=checkpoint,
                           legal_adapter=Adapter,
                           legal_only=legal_only,protocol_version=VERSION)
    for raw in result["legalReviewRaw"]:
        if raw["topic"]=="PAYMENT":
            observation=observe(basis["payments"])
            result["paymentTiming"]=observation
            result["paymentQuality"]=quality(observation,raw)
            if checkpoint: checkpoint("PAYMENT_QUALITY",deepcopy(result["paymentQuality"]))
            if result["paymentQuality"]["issues"]: result["status"]="HYBRID_PAYMENT_QUALITY_HELD"
    return result
