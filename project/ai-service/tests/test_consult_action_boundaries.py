"""Verify what a developer can infer from the cards, even with poor classifier labels."""
import pytest

from app.consult_narration import direct_action, restore_workflow, workflow
from app.consult_reply_scope import scoped_condition
from test_consult_v3 import answer_source, indexed_reply, make_wire, model, ok, with_answer


def _turn(model, brief, question, reply, tags="FF"):
    request = make_wire(brief)
    with_answer(request, "q-detail", question, reply)
    indexed_reply(model, tags)
    result = ok(request).result
    assert not any(q.question_id in {"q-detail", "q-clarify_action"} for q in result.questions)
    assert len(result.suggested_items) == 2
    cards = {tuple(i.source_ids): i for i in result.suggested_items}
    parent, detail = cards[("draft-123-brief",)], cards[(answer_source("q-detail"),)]
    assert parent.state == "KNOWN" and parent.kind == "FEATURE"
    assert all(i.title != i.text and i.text.endswith("니다.") for i in (parent, detail))
    return parent, detail


@pytest.mark.parametrize("reply,state", [("네, 그렇게 해 주세요.", "KNOWN"), ("아니요, 그건 빼 주세요.", "EXCLUDED")])
@pytest.mark.parametrize("tags", ["FF", "FN"])
def test_selection_has_no_implicit_price_or_inventory_rule(model, reply, state, tags):
    parent, detail = _turn(model, "주문자가 선물 상자 구성을 직접 고를 수 있게 해 주세요.",
                           "선택한 구성의 합계 금액도 표시할까요?", reply, tags)
    assert parent.title == "선물 상자 구성 선택"
    assert parent.text == "주문자가 선물 상자 구성을 직접 선택할 수 있습니다."
    assert detail.state == state and "합계 금액" in detail.text
    assert ("제외" in detail.text) == (state == "EXCLUDED")
    assert len(model[1]) == 1


def test_pause_and_proportional_extension_are_distinct(model):
    parent, detail = _turn(model, "정기 배송을 받는 회원이 우유를 쉬고 싶은 날짜를 미리 지정하게 해 주세요.",
                           "쉬는 일수만큼 정기 배송 기간도 늘려 드릴까요?", "네, 딱 그만큼만요.")
    assert all(word in parent.text for word in ("회원이", "미리 지정", "지정한 날", "우유 배송을 건너뜁니다"))
    assert detail.kind == "CONDITION" and detail.state == "KNOWN"
    assert "쉬는 일수만큼만 연장" in detail.text and "기간" in detail.text


@pytest.mark.parametrize("brief,expected", [
    ("같은 부품을 여러 개 담아도 배송비는 주문당 딱 한 번만 붙었으면 해요.",
     "같은 부품을 여러 개 담아도 배송비를 주문당 한 번만 부과합니다."),
    ("서로 다른 강의를 여러 건 신청해도 수수료는 신청당 1회만 부과해 주세요.",
     "서로 다른 강의를 여러 건 신청해도 수수료를 신청당 한 번만 부과합니다."),
    ("관람객이 관람 날짜를 선택할 수 있어야 합니다.", "관람객이 관람 날짜를 선택할 수 있습니다."),
])
def test_single_action_does_not_assume_an_extra_rule(brief, expected):
    title, text, pending = workflow(brief)
    assert title != text and text == expected and not pending


@pytest.mark.parametrize("brief", [
    "관람객이 좌석을 선택할 수 있게 해 주세요. 가격도 보여 주세요.",
    "회원이 옵션을 선택할 수 없게 해 주세요.",
    "누군가 그걸 선택할 수 있게 해 주세요.",
    "회원이 옵션을 선택할 수 있게 할지는 아직 미정입니다.",
    "같은 책을 여러 권 담아도 배송비는 주문당 두 번 부과해 주세요.",
    "같은 책을 여러 개 담아도 배송비는 주문당 한 번만 부과하되 도서 지역은 달라요.",
    "회원이 배송 날짜를 표시만 하게 해 주세요.",
])
def test_unhandled_negations_exceptions_and_related_actions_are_not_consumed(brief):
    assert not direct_action(brief)


def test_alternative_display_modes_stay_examples():
    brief = ("강좌별로 남은 자리가 몇 석인지 회원이 볼 수 있어야 합니다. "
             "정확한 숫자 대신 충분, 부족 같은 문구가 나을 수도 있어서 표시 방법은 아직 못 정했어요.")
    selected = {}
    assert restore_workflow(None, (brief, "brief"), "case", selected, set())
    main, pending = selected.values()
    assert main.state == "KNOWN" and "남은 자리" in main.text
    assert pending.state == "UNDECIDED"
    assert all(s in pending.text and s not in main.text for s in ("정확한 숫자", "충분", "부족"))
    assert not any(c.isdigit() for c in pending.text)


@pytest.mark.parametrize("reply,state", [("네.", "KNOWN"), ("아니요.", "EXCLUDED")])
def test_download_is_distinct_from_viewing(model, reply, state):
    main, download = _turn(model, "학생이 수업 자료를 확인할 수 있어야 해요.",
                           "학생이 수업 파일을 내려받을 수도 있게 할까요?", reply)
    assert "확인" in main.text and "내려받" not in main.text
    assert download.state == state and "학생이 수업 파일을 내려받을 수" in download.text
    assert ("제외" in download.text) == (state == "EXCLUDED")


@pytest.mark.parametrize("brief,question,reply,expected,terms", [
    ("회원이 사진을 등록할 수 있어야 합니다.", "다른 동료에게도 사진을 공개할까요?", "그건 조원들이랑 상의하고 정할게요.", "UNDECIDED",
     ("다른 동료에게도", "사진을 공개", "아직 정해지지")),
    ("손님이 객실을 예약할 수 있어야 합니다.", "예약할 때 도착 시간을 꼭 입력해야 하나요?", "아뇨, 선택으로 할게요.", "KNOWN",
     ("예약할 때", "도착 시간을 선택적으로 입력", "입력하지 않아도")),
    ("고객이 강좌를 예약할 수 있어야 합니다.", "한 번에 몇 명까지 예약할 수 있게 할까요?", "6명이요. 아니, 2명까지만요.", "KNOWN",
     ("한 번에", "최대 2명까지", "예약")),
    ("학생이 파일을 등록할 수 있어야 합니다.", "파일을 몇 개까지 등록할까요?", "6개입니다. 정정합니다. 2개까지요.", "KNOWN",
     ("파일을", "최대 2개까지", "등록")),
])
def test_scoped_decision_neither_drops_parent_nor_retains_replaced_count(model, brief, question, reply, expected, terms):
    tags = "F" + "C" * reply.count(". ") + "F"
    _, detail = _turn(model, brief, question, reply, tags)
    assert detail.state == expected and all(term in detail.text for term in terms)
    assert "6" not in detail.text and "정원" not in detail.text


@pytest.mark.parametrize("answer", [
    "5명이요. 아니, 7팀까지요.", "3명이나 4명이요.", "0명", "4명. 아니 3명. 아니 7명.",
    "주말에는 5명, 아니 3명까지요.", "3명부터요.", "4명, 5명까지요.",
])
def test_neither_conflicting_nor_qualified_numbers_may_become_a_limit(answer):
    assert scoped_condition("한 번에 몇 명까지 신청할 수 있게 할까요?", answer) is None


def test_choosing_a_value_does_not_specify_an_optional_field():
    assert scoped_condition("예약할 때 도착 시간을 꼭 입력해야 하나요?", "선택할게요.") is None
