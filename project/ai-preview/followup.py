"""Read-only AI drafts from inputs that Java has already authorized."""
from datetime import date
from decimal import Decimal
from functools import partial
import re

from pipeline import analyze, ask_model
from fr22_scope_matching import SCOPE_MATCHING, compare_sentences
from quantity_conditions import allowed_upload_failure, changed_quantity
from result_conditions import compound_display_decision, direct_result_clause, display_prerequisite
from lookup_conditions import login_lookup
from time_conditions import decide_window, explicit_scope_condition, window_message


GROUNDING = """\nA concrete feature request may still need clarification. If the current evidence neither
supports the requested behavior nor explicitly excludes it or specifies the condition being changed,
choose UNCLEAR with no refs. Related subject matter is not sufficient evidence. A request to add an
action is not a defect report. Distinguish each exact action and output: viewing a list on screen does
not establish whether downloading a file is included. These rules also apply to terminology such as Excel and XLSX."""

GROUNDING += """\nFor defect reports, compare who acts, the exact action, the promised result and any
explicit prerequisite. Equivalent wording is enough. If the reported facts satisfy the prerequisite and
the promised result fails, choose IN_SCOPE. If a decisive prerequisite is missing from the request,
choose UNCLEAR. Never assume a deadline, time window, role or limit has been met because a button fails.
Do not cite an exclusion for a different action, even if it shares the same words. A failed existing
action does not ask for a related excluded automation to be added. For example, when editing is allowed
only within a stated time window, 'I cannot edit' alone does not establish that editing should be allowed.
Failure to transition to the promised status after a documented trigger is a defect candidate."""

GROUNDING += """\nTreat a promised field reported blank, missing from the user's result, or invisible after
the agreed action as a defect report when the record names that same field and situation. Distinguish
the user's result from a separate operator's records even when both use words such as receipt or status.
Cite the minimum clauses that prove the classification. A related record with a different actor or
different displayed field is not supporting evidence. A mixed request needs evidence for both parts.
For a request specifying a new number, first match the affected object and unit to the agreed limit.
If the user asks to allow a different maximum, this is a change whenever the agreed limit concerns
the same object and unit, even if the request uses wording such as maintain, accept, or register and
never explicitly says 'change'. Distinguish this from a reported failure at an already permitted value."""


def review_scope_model(prompt, count, labels, port):
    return compare_sentences(prompt, count, labels, port, classifier=ask_model,
                             supplement=GROUNDING + SCOPE_MATCHING, review_mixed=True, review_outputs=True)


def compare_request(payload, *, port, model_call=None, text_limit=2000, evidence_limit=1000, row_limit=40,
                    max_full_chars=None):
    project = payload["project_id"]
    version = payload["active_version"]
    evidence = payload["evidence"]
    if len(evidence) > row_limit or len({row["id"] for row in evidence}) != len(evidence):
        raise ValueError("evidence size or duplicate ID")
    if any(
        (row["project_id"], row["version"]) != (project, version)
        or row["scope"] not in {"included", "excluded", "condition"}
        or not 0 < len(row["text"].strip()) <= evidence_limit
        or not isinstance(row["related_requirement_ids"], list)
        or any(not isinstance(value, str) for value in row["related_requirement_ids"])
        for row in evidence
    ):
        raise ValueError("invalid evidence scope or shape")
    selected = payload.get("selected_requirements", [])
    if not isinstance(selected, list) or len(selected) > 30 or any(not isinstance(x, str) for x in selected):
        raise ValueError("invalid selected requirements")
    user_text = payload["user_text"]
    task = payload.get("task", "change")
    scope_review = payload.get("scope_review", False)
    if type(scope_review) is not bool:
        raise ValueError("invalid scope review option")
    window = None
    finding = None
    condition = None
    prerequisite = None
    lookup = None
    if task == "change" and project and version and payload["requested_version"] == version and 0 < len(user_text.strip()) <= text_limit:
        condition = explicit_scope_condition(user_text, evidence)
        window = decide_window(user_text, evidence) if condition is None else None
        if condition:
            clause, rule = condition
            answers = {
                "approval_change": "현행 조항의 사전 승인 조건을 변경하는 요청입니다.",
                "approval_unknown": "현행 조항은 사전 승인 후에만 동작을 허용합니다. 신고에서 승인 여부를 확인해야 합니다.",
                "role_change": "현행 조항의 허용 사용자 역할을 넓히는 요청입니다.",
                "role_unknown": "현행 조항의 허용 역할과 오류가 발생한 계정을 확인해야 합니다.",
            }
            classification = "needs_clarification" if rule in {"approval_unknown", "role_unknown"} else "contract_change_candidate"
            answer = window_message(user_text, clause, rule) if rule.startswith("window_") else answers[rule]
            finding = clause, classification, rule, answer
        elif window is None:
            quantity = changed_quantity(user_text, evidence)
            if quantity is not None:
                finding = (
                    quantity, "contract_change_candidate", "explicit_quantity_rule",
                    "요청한 수치는 현재 계약 조건을 바꾸는 후보입니다. 인용한 합의와 변경 범위를 확인해 주세요.",
                )
            elif (upload := allowed_upload_failure(user_text, evidence)) is not None:
                finding = (
                    upload, "existing_work_candidate", "permitted_upload_rule",
                    "신고한 파일 크기는 합의 한도 안에 있습니다. 파일 형식과 다른 첨부의 합산 용량도 확인해 주세요.",
                )
            elif (lookup := login_lookup(user_text, evidence)) is not None:
                clause, classification, target = lookup
                message = {
                    "existing_work_candidate": f"로그인한 상태에서도 ‘{target}’ 조회가 되지 않아 기존 기능의 오류로 보입니다.",
                    "contract_change_candidate": (f"현재 합의에서는 ‘{target}’ 조회에 로그인이 필요합니다. "
                                                  "로그인하지 않은 사람까지 조회 대상을 넓히려면 양쪽의 합의가 필요합니다."),
                    "needs_clarification": f"‘{target}’ 조회에는 로그인이 필요합니다. 오류가 발생한 계정과 조회 대상을 확인해 주세요.",
                }[classification]
                finding = clause, classification, "login_lookup_rule", message
            elif (prerequisite := display_prerequisite(user_text, evidence)) is not None:
                clause, classification, gate, outside = prerequisite
                message = {
                    "existing_work_candidate": "신고에서 현행 표시 조건을 충족했는데 합의한 항목이 보이지 않았습니다.",
                    "contract_change_candidate": "현행 표시 조건을 적용하지 않는 범위까지 표시를 요청했습니다.",
                    "needs_clarification": ("신고한 상황은 현행 표시 조건을 충족하지 않습니다."
                                            if outside else "합의한 항목의 표시 선행 조건이 충족됐는지 확인이 필요합니다."),
                }[classification]
                finding = clause, classification, "display_prerequisite_rule", message
            elif (display := compound_display_decision(user_text, evidence)) is not None:
                clause, classification = display
                message = ("신고한 표시 항목이 현행 계약 조항에 명시돼 있습니다."
                           if classification == "existing_work_candidate"
                           else "현행 조항과 신고한 표시 범위 또는 표시 조건이 달라 확인이 필요합니다.")
                finding = clause, classification, "display_scope_rule", message
            elif (field := direct_result_clause(user_text, evidence)) is not None:
                finding = (
                    field, "existing_work_candidate", "direct_result_rule",
                    "나오지 않았다고 신고한 항목은 현재 계약에 표시 또는 조회 대상으로 명시돼 있습니다.",
                )
    if finding is not None:
        clause, classification, source, answer = finding
        result = {
            "status": "draft", "classification": classification, "handling": None,
            "components": [], "version": version, "evidence_ids": [clause["id"]],
            "citations": [{"id": clause["id"], "text": clause["text"]}],
            "answer": answer, "model_used": False, "decision_source": source,
        }
    elif window is None:
        compare = review_scope_model if scope_review and task == "change" else partial(ask_model, supplement=GROUNDING)
        mode = "short_full"
        if max_full_chars is not None and len(user_text) + sum(len(row["text"]) for row in evidence) > max_full_chars:
            mode = "retrieve"
        result = analyze(
            evidence, project_id=project, requested_version=payload["requested_version"],
            active_version=version, user_text=user_text, selected_requirements=selected, task=task, port=port, mode=mode,
            model_call=model_call if model_call is not None else compare, text_limit=text_limit,
        )
    else:
        check, row = window
        answer = window_message(user_text, row, check)
        result = {
            "status": "draft",
            "classification": "existing_work_candidate" if check == "within_time" else "needs_clarification",
            "handling": None, "components": [], "version": version,
            "evidence_ids": [row["id"]] if row else [],
            "citations": [{"id": row["id"], "text": row["text"]}] if row else [],
            "answer": answer, "model_used": False, "decision_source": "relative_time_rule",
        }
    by_id = {row["id"]: row for row in evidence}
    cited = [by_id[key] for key in result["evidence_ids"]]
    for citation in result["citations"]:
        citation.update(start=0, end=len(citation["text"]), offset_unit="unicode_code_point")
    result["related_requirement_ids"] = sorted({
        value for row in cited for value in row["related_requirement_ids"]
    })
    result["reason"] = result["answer"]
    result["questions"] = {
        "existing_work_candidate": ["어느 화면에서 무엇을 입력하고 눌렀을 때 문제가 생겼나요?"],
        "contract_change_candidate": ["어떤 기능을 추가하거나 바꾸고, 어떻게 작동하면 완료로 볼까요?"],
    }.get(result["classification"], ["바꾸려는 동작과 관련 계약 조건을 알려 주세요."]
          if result["classification"] == "needs_clarification" else [])
    if result["classification"] == "needs_clarification" and not prerequisite:
        if re.search("안내|통지|알림|알려|메시지", user_text):
            question = ("어떤 동작이 일어났을 때 누구에게 보내야 하나요?" if re.search(
                "문자|메일|푸시|카카오|화면", user_text) else
                "서비스 화면에 표시하면 되나요, 문자나 이메일처럼 별도 발송이 필요한가요?")
        elif re.search("조회|열람|수정|권한|접근", user_text):
            question = "현재 계약에서 정한 사용자 외에 누구에게 어떤 권한을 더 주고 싶으세요?"
        else:
            question = "기존에 약속한 결과가 나오지 않는 건가요, 지금과 다른 결과를 원하시나요?"
        result["questions"] = [question]
        if "바꾸려는 동작과 관련 합의 기록" in result["answer"]:
            result["answer"] = result["reason"] = "현재 계약만으로는 이 요청이 기존 범위에 포함되는지 판단하기 어려워요."
    if prerequisite and result["classification"] == "needs_clarification":
        result["questions"] = [f"합의한 표시 조건(‘{prerequisite[2]}’)을 충족한 상태에서도 같은 문제가 발생했나요?"]
    if lookup and result["classification"] == "needs_clarification":
        result["questions"] = [f"로그인한 상태에서 본인 계정의 ‘{lookup[2]}’ 조회를 시도했나요?"]
    if lookup and result["classification"] == "contract_change_candidate":
        result["questions"] = ["로그인하지 않은 사람이 조회할 수 있는 정보와 본인 확인 방법은 무엇인가요?"]
    if condition and condition[1] == "role_unknown":
        result["questions"] = ["어떤 권한의 계정에서 해당 동작을 시도했나요?"]
    if condition and condition[1] == "approval_unknown":
        result["questions"] = ["해당 건에서 담당자의 승인이 완료된 뒤 같은 동작을 시도했나요?"]
    if window and window[0] == "missing_time":
        result["questions"] = ["문제가 발생했을 때 기준 시각까지 몇 분, 몇 시간 또는 며칠 남았나요?"]
    if window and window[0] == "outside_time":
        result["questions"] = ["허용 시간 안에서도 같은 문제가 발생했나요, 아니면 허용 시간을 바꾸고 싶나요?"]
    return result


FIELD_NAMES = {"금액": "amount", "일정": "schedule", "범위": "scope"}
CONDITION = re.compile(r"(?m)^[ \t]*(금액|일정|범위)[ \t]*[:：][ \t]*([^\r\n]+)")
EXECUTION_FIELDS = {**FIELD_NAMES, "개발 인력": "staffing", "일수 기준": "day_basis",
                    "휴일 처리": "holiday_policy", "일정 변경": "schedule_change",
                    "기획·설계": "planning_design", "제외 기능": "excluded_features",
                    "사용 기술": "technology", "산출물": "deliverables", "인수인계": "handover",
                    "중간 점검": "milestones", "착수금": "initial_payment", "중도금": "interim_payment",
                    "잔금": "final_payment", "검수·수정": "inspection", "중도 종료": "early_termination",
                    "기획": "planning", "디자인": "design", "화면 설계": "screen_design",
                    "개발 기간": "duration", "시작일": "start_date", "종료일": "end_date",
                    "자료 제공": "material_provision", "승인 기한": "approval_due", "답변 기한": "reply_due",
                    "납품 범위": "delivery_scope", "정산": "settlement", "환불": "refund"}
EXECUTION_CONDITION = re.compile(
    r"(?m)^[ \t]*(" + "|".join(map(re.escape, EXECUTION_FIELDS)) + r")[ \t]*[:：][ \t]*([^\r\n]+)"
)
KRW = re.compile(r"(?P<number>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*(?P<unit>만원|원)")
KOREAN_DATE = re.compile(r"(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일")
ISO_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def extract_conditions(payload):
    execution = payload.get("profile") == "execution"
    names = EXECUTION_FIELDS if execution else FIELD_NAMES
    fields = {field: [] for field in names.values()}
    for document in payload["documents"]:
        text = document["text"]
        for hit in (EXECUTION_CONDITION if execution else CONDITION).finditer(text):
            start, end = hit.span(2)
            end = start + len(text[start:end].rstrip())
            if start != end:
                fields[names[hit[1]]].append({
                    "value": text[start:end], "document_id": document["id"], "start": start, "end": end,
                    "offset_unit": "unicode_code_point",
                    **({key: document.get(key) for key in ("revision_id", "source_id", "page_no")} if execution else {}),
                    **({"review_flag": ("ocr_review_required" if document.get("ocr_review_required") is True
                                       else "ambiguous" if text[start:end] in {"미정", "추후 협의", "별도 협의", "협의 예정"}
                                       else "explicit")} if execution else {}),
                })
    return {"status": "draft", "fields": fields,
            "missing_fields": [field for field, items in fields.items() if not items]}


def compare_conditions(payload):
    extracted = extract_conditions(payload)
    return {**extracted, "conflicts": [
        field for field, items in extracted["fields"].items()
        if len({condition_key(field, item["value"]) for item in items}) > 1
    ]}


def condition_key(field, raw):
    """Normalize only unambiguous standalone values and preserve original citations."""
    if field == "amount":
        match = KRW.fullmatch(raw)
        if match and len(match["number"]) <= 24:
            number = Decimal(match["number"].replace(",", ""))
            won = number * (10000 if match["unit"] == "만원" else 1)
            if won == won.to_integral_value():
                return ("KRW", int(won))
    if field == "schedule":
        match = ISO_DATE.fullmatch(raw) or KOREAN_DATE.fullmatch(raw)
        if match:
            try:
                return ("date", date(*map(int, match.groups())).isoformat())
            except ValueError:
                pass
    return ("original", raw)


def acceptance_guide(payload):
    return {"status": "draft", "checks": [{
        "criterion_id": item["id"], "expected_result": item["expected_result"],
        "input": item.get("test_input"), "procedure": item.get("procedure"),
        "missing": [field for field in ("test_input", "procedure", "environment") if not item.get(field)],
        "environment": item.get("environment"),
        **({"evidence_coverage": evidence_coverage(item, payload)} if "required_evidence_types" in item else {}),
    } for item in payload["criteria"]]}


def evidence_coverage(criterion, payload):
    required = set(criterion["required_evidence_types"])
    if not payload.get("project_id") or not payload.get("revision_id") or not payload.get("delivery_id"):
        raise ValueError("project, contract revision and delivery required")
    valid_scope = (payload["project_id"], payload["revision_id"], payload["delivery_id"], criterion["id"])
    observations = [item for item in payload.get("observations", []) if (
        item["project_id"], item["revision_id"], item["delivery_id"], item["criterion_id"],
    ) == valid_scope and item["kind"] in required]
    missing = sorted(required - {item["kind"] for item in observations})
    return {"observed_ids": sorted({item["id"] for item in observations}), "missing_types": missing,
            "status": "incomplete_evidence" if missing else "human_review_required"}
