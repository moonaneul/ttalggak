"""FR-27. Preserve independent cutoffs when saved answers select indexed intake."""
import pytest

from app.consult_outcomes import classify_tail
from app.consult_predicate import short_cutoff
from test_consult_requirements import Local, invoke, make_wire
from test_consult_v3 import answer_source, with_answer


@pytest.mark.parametrize("tag", list("FCXUN"))
@pytest.mark.parametrize("limit, expected", [
    ("취소는 45분 전까지만", "취소는 45분 전까지만 가능합니다."),
    ("취소는 6시간 전까지", "취소는 6시간 전까지 가능합니다."),
    ("변경은 2일 전까지", "변경은 2일 전까지 가능합니다."),
])
def test_cutoff_survives_two_unrelated_answers(tag, limit, expected):
    brief = f"공연 예약 기능이 필요해요. 결제 제외, {limit}."
    _, initial = classify_tail(brief, [])
    assert [r["text"] for r in initial if r["state"] == "KNOWN"] == [expected]

    request = make_wire(brief)
    with_answer(request, "q-budget", "개발 예산이 정해졌나요, 협의 예정인가요?", "견적이 얼마나 나올까요?")
    with_answer(request, "q-delivery_date", "희망 완료일이 정해졌나요, 협의 예정인가요?", "2달 내")
    model = Local({"tags": "CCF" + tag, "question": ""})
    model.open_dialogue = True
    result = invoke(model, request).result
    by_key = {row.item_key: row for row in result.suggested_items}
    assert len(by_key) == len(result.suggested_items) == 5
    terms = [row for row in by_key.values() if row.source_ids == ["draft-123-brief"]]
    assert len(terms) == 3
    active, = [row for row in terms if row.kind == "FEATURE" and row.state == "KNOWN"]
    assert "공연" in active.text and "예약" in active.text
    omitted, = [row for row in terms if row.state == "EXCLUDED"]
    assert omitted.title == "결제" and result.excluded_item_keys == [omitted.item_key]
    rule, = [row for row in terms if row.kind == "CONDITION" and row.state == "KNOWN"]
    assert rule.text == expected
    budget, delivery = by_key["budget"], by_key["delivery_date"]
    assert budget.state == "UNDECIDED" and budget.source_ids == [answer_source("q-budget")]
    assert "견적" in budget.text and not any(c.isdigit() for c in budget.text)
    assert delivery.state == "KNOWN" and delivery.source_ids == [answer_source("q-delivery_date")]
    assert "2개월 이내" in delivery.text
    assert not any(q.question_id in {"q-cancellation", "q-clarify_action", "q-budget", "q-delivery_date"}
                   for q in result.questions)


@pytest.mark.parametrize("clause", [
    "취소는 5분 후부터", "취소는 1시간 전까지 불가", "취소는 2일 전까지 가능할지 미정",
    "신청은 2일 전까지 또는 4시간 전까지", "접수는 1일 전까지 관리자만", "마감은 2시간 전까지",
    "취소는 2시간 전까지...", "취소 수수료는 1일 전까지", "변경은 2일 전까지가 아니에요",
])
def test_only_complete_unqualified_cutoffs_are_reworded(clause):
    assert short_cutoff(clause) is None


def test_cutoff_choices_are_not_silently_resolved():
    req = make_wire("공연 취소는 5시간 전까지. 취소는 90분 전까지만 가능합니다.")
    model = Local({"tags": "FC", "question": ""})
    model.open_dialogue = True
    result = invoke(model, req).result
    assert not result.suggested_items
    question, = [q for q in result.questions if q.question_id == "q-cancellation"]
    assert "5시간 전" in question.question and "90분 전" in question.question


@pytest.mark.parametrize("ending", ["?", "..."])
def test_unfinished_cutoff_stays_unconfirmed(ending):
    model = Local({"tags": "FC", "question": ""})
    model.open_dialogue = True
    result = invoke(model, make_wire("예약 신청이 필요해요. 취소는 2시간 전까지" + ending)).result
    assert not any("2시간" in r.text and r.state == "KNOWN" for r in result.suggested_items)
