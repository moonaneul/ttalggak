"""Only user data can justify a requirement. Keep editing rules in the guide."""
import pytest

from app.consult_requirements import grounded, source_overlap
from test_consult_requirements import Local, item, invoke, make_wire


class Dialogue(Local):
    open_dialogue = True

    def generate(self, payload, schema, guide, *args, **kwargs):
        assert not {"서술 원칙", "확인", "수량 표기", "교정 기준", "상태 확인"} & payload.keys()
        if "의뢰" in payload:
            assert "한글로 적힌 수량" in guide
        return super().generate(payload, schema, guide, *args, **kwargs)


BRIEF = "예약만 받아요. 한 번에 최대 4명입니다."
BOOKING = item("예약 인원 제한", "예약은 한 번에 최대 4명까지 받습니다.")
NOTE = item("수량의 한글 표기와 기준 도달 구분",
            "한글로 쓰인 수량을 그대로 유지하며, 기준에 도달한 순간과 그 기준을 넘어선 순간을 구분하여 표시합니다.")


def test_honorific_is_not_evidence():
    assert not source_overlap(NOTE["text"], BRIEF)
    assert not grounded([BOOKING, NOTE], BRIEF)


@pytest.mark.parametrize("rows", [[BOOKING, NOTE], [NOTE, BOOKING], [BOOKING]])
def test_independent_valid_booking_does_not_carry_editorial_note(rows):
    model = Dialogue({"items": rows}, {"items": [BOOKING]})
    result = invoke(model, make_wire(BRIEF))
    only, = result.result.suggested_items
    assert only.state == "KNOWN" and "4명" in only.text and "한 번" in only.text
    assert only.source_ids == ["draft-123-brief"]
    assert model.inputs[0] == {"의뢰": BRIEF}


def test_dropping_an_untrusted_row_cannot_drop_a_limit():
    incomplete = item("예약 접수", "예약을 접수합니다.")
    model = Dialogue({"items": [incomplete, NOTE]}, {"items": [BOOKING]})
    result = invoke(model, make_wire(BRIEF))
    only, = result.result.suggested_items
    assert "4명" in only.text and len(model.inputs) >= 2


def test_intentional_language_requirement_is_not_an_editorial_note():
    assert grounded([item("수량 한글 표기", "수량을 한글로 표시합니다.")],
                    "수량 한글 표기 기능이 필요해요. 수량을 한글로 보여 주세요.")


def test_quote_and_duration_are_not_features_or_repeated_questions():
    model = Local({"items": [item("수업 예약 취소 기한", "수업 3시간 전까지만 예약을 취소할 수 있습니다.")]})
    model.open_dialogue = True
    req = make_wire("예약 취소는 수업 3시간 전까지만 받아요. 개발 예산은 견적을 받아 보고 싶어요. 제작 기간은 3개월입니다.")
    result = invoke(model, req).result
    condition, budget, duration = result.suggested_items
    assert "수업 3시간 전까지만" in condition.text
    assert budget.kind == duration.kind == "CONDITION"
    assert budget.item_key == "budget" and budget.state == "UNDECIDED" and "견적" in budget.text
    assert duration.item_key == "delivery_date" and duration.state == "KNOWN" and "3개월" in duration.text
    assert not any(q.question_id in {"q-budget", "q-delivery_date"} for q in result.questions)


@pytest.mark.parametrize("text", [
    "고객이 견적을 받아 보고 싶어요", "무료 사용 기간은 3개월입니다",
    "개발 기간은 3개월이 아니라 4개월입니다", "개발비를 입력하면 견적을 받아 보고 싶어요",
])
def test_unverified_terms_are_not_fixed_project_conditions(text):
    from app.consult_standalone import _commercial
    assert _commercial(text) is None
