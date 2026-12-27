"""Source-bound draft for the approved hybrid design. No inference or writes.

Every authoritative field is retained exactly; human-readable sections are a
deterministic rendering, not recovered or repaired LLM prose. Suggestions must
never be merged into these sections. Only existing approval procedures can change
the authoritative business state.
"""
from __future__ import annotations

from copy import deepcopy

import contract_basis as cb
import draft_protocol_v3 as dp3
import legal_kb as kb
from local_contract_pipeline import fact_rows

VERSION = "contract-source-bound-draft-v1"
LABELS = {"paymentClause": "지급 조건 원문", "additionalCosts": "추가 비용 원문", "sourceCodeClause": "소스코드 처리 원문",
          "defectSupportClause": "하자보수 원문", "cancellationClause": "해제·해지 원문"}
STATE_LABELS = {"SAVED_DRAFT_VALUE": "저장된 초안 조건 (체결 전)", "UNRESOLVED": "협의 필요 (미확정)",
                "PROPOSAL_ONLY": "합의 조건 아님 (참고 자료)", "EXCLUDED": "개발 범위 제외"}


def section(row):
    fid, state, value = row["id"], row["state"], row["value"]
    title = LABELS.get(fid, row["label"])
    blocks = []
    def add(label, text): blocks.append({"label": label, "text": text})
    if state == "UNRESOLVED": add("조건", "협의 필요 (미확정)")
    elif fid == "proposalContext":
        for k, label in (("workPlan", "제안 업무 계획"), ("additionalCosts", "제안 추가 비용"), ("availableStartProposal", "제안 착수 가능일")):
            if value[k] is not None: add(label, value[k])
        if not blocks: add("참고", "제안 조건 없음. 합의 조건 아님.")
    elif fid.startswith(("requirement:", "source:")):
        add("요구사항 제목", value["title"]); add("요구사항 원문", value["text"])
        add("종류", {"FUNCTION": "기능", "QUALITY": "품질"}[value["kind"]]); add("범위 상태", {"INCLUDED":"포함", "EXCLUDED":"제외", "DEFERRED":"미확정"}[value["scopeType"]])
        add("저장된 추가 금액", f"{value['additionalAmountWon']:,}원"); add("저장된 추가 기간", f"{value['additionalDays']}일")
        # Origin (including exact original response and original posting item) is
        # preserved in sourceValue, never interpreted as another agreed term.
    elif type(value) is int:
        add("저장된 값", f"{value:,}{'원' if fid.endswith('Won') else '일'}")
    elif type(value) is str:
        add("저장 원문", value)
    elif fid == "schedule":
        add("부가세 방식", dp3.TAX[value["taxType"]]); add("착수 방식", dp3.START[value["startMode"]])
        add("착수일", value["startDate"] or "날짜 미지정"); add("납품 예정일", value["deliveryDueDate"] or "날짜 미지정")
        add("검수 시작 조건", dp3.REVIEW_START[value["reviewStartRule"]]); add("명시 검수 시작일", value["explicitReviewDate"] or "날짜 미지정")
        add("검수 기간", f"{value['reviewDays']}일"); add("재검수 기간", f"{value['recheckDays']}일")
    elif fid == "criteria":
        for c in value:
            add("요구사항 식별자", c["requirementId"]); add("검수 주체", {"CLIENT":"의뢰인", "DEVELOPER":"개발자", "EXTERNAL_REPORT":"외부 검수 자료"}[c["inspectorType"]])
            add("검수 방법 원문", c["method"]); add("예상 결과 원문", c["expectedResult"]); add("검수 환경 원문", c["environmentJson"])
            add("필수 여부", "필수" if c["required"] else "필수 아님")
    elif fid == "payments":
        for p in value:
            add("지급 순서", str(p["sequenceNo"])); add("지급 금액", f"{p['amountWon']:,}원")
            add("지급 조건 원문", p["conditionText"]); add("지급 기일", p["dueDate"] or "기일 미지정")
    else: raise kb.Blocked("UNSUPPORTED_SOURCE_BOUND_FACT")
    return {"factId": fid, "heading": title, "state": state, "stateLabel": STATE_LABELS[state], "blocks": blocks,
            "sourceValue": deepcopy(value), "sourceRowSha256": kb.content_hash(row), "editableByModel": False}


def assemble(basis):
    cb.validate_basis(basis)
    rows = fact_rows(basis)
    return {"schemaVersion": VERSION, "status": "SOURCE_BOUND_DRAFT_REQUIRES_USER_REVIEW", "guard": deepcopy(basis["guard"]),
            "basisDigest": kb.content_hash(basis), "agreementState": basis["agreementState"],
            "sections": [section(r) for r in rows if r["state"] != "PROPOSAL_ONLY"],
            "referenceSections": [section(r) for r in rows if r["state"] == "PROPOSAL_ONLY"],
            "allowCommit": False, "legalValidity": "NOT_DETERMINED", "draftOrigin": "DETERMINISTIC_FROM_AUTHORIZED_SOURCE"}


def compare_against_source(basis, candidate):
    """Exact render + source comparison. This does not measure LLM accuracy."""
    expected = assemble(basis)
    if type(candidate) is not dict or set(candidate) != set(expected):
        return {"status": "SOURCE_DRAFT_MISMATCH", "issues": ["INVALID_DRAFT_SHAPE"], "allowCommit": False}
    issues = ["SOURCE_DRAFT_FIELD_MISMATCH:" + k for k in expected if kb.canonical(expected[k]) != kb.canonical(candidate[k])]
    return {"status": "SOURCE_DRAFT_MISMATCH" if issues else "SOURCE_RENDER_EXACT_MATCH_ONLY",
            "issues": issues, "allowCommit": False, "aiAccuracyMeasured": False}


def model_render_view(draft):
    """Explicit view, with originals and displayed blocks for semantic review."""
    return {s["factId"]: {"heading": s["heading"], "state": s["state"], "stateLabel": s["stateLabel"],
                          "blocks": deepcopy(s["blocks"]), "sourceValue": deepcopy(s["sourceValue"])}
            for s in draft["sections"] + draft["referenceSections"]}
