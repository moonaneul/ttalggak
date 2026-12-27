"""Commercial pairs keep their own evidence without swallowing requested actions."""
import pytest

from app.consult_brief import commercial_parts, separate, term
from app.consult_v3 import commercial_proposals
from test_consult_v3 import make_wire, model, ok


@pytest.mark.parametrize("terms, day, price", [
    ("마감은 2027년 5월 12일이고 제작비는 80만원입니다.", "2027년 5월 12일", "80만원"),
    ("개발비는 55만 원이며 완료일은 2027-04-03입니다.", "2027-04-03", "55만 원"),
    ("마감일은 2027-04-18, 제작비는 550,000원입니다.", "2027-04-18", "550,000원"),
])
def test_dates_and_prices_from_one_span_are_preserved(model, terms, day, price):
    action = "담당자만 수업 자료를 수정할 수 있어야 합니다."
    req = make_wire(action + " " + terms)
    proposals = commercial_proposals({"brief": (req["payload"]["brief"], "draft-123-brief")})
    assert len(proposals) == 2 and all(p.quote in terms and p.title in p.quote for p in proposals)
    assert separate(req["payload"]["brief"]) == action
    model[0].clear()
    model[0].update(tags="FF", question="")
    result = ok(req).result
    items = {item.item_key: item for item in result.suggested_items}
    assert len(items) == 3
    assert items["budget"].text == f"개발 예산은 {price}입니다."
    assert items["delivery_date"].text == f"희망 완료일은 {day}입니다."
    assert all(i.source_ids == ["draft-123-brief"] for i in items.values())
    assert any("담당자만" in i.text and "수정" in i.text for i in items.values())
    assert not any(q.question_id in ("q-budget", "q-delivery_date") for q in result.questions)


@pytest.mark.parametrize("text", [
    "예약 마감은 2027년 4월 18일이고 참가비는 7만원입니다.",
    "등록 마감은 2027년 4월 18일이고 제작비는 90만원입니다.",
    "마감은 2027년 4월 18일이고 제작비는 90만원인지 모르겠어요.",
    "기한을 넘기면 검색을 제한하고 제작비는 90만원입니다.",
    "마감은 2027년 4월 18일입니다.",
])
def test_unrelated_or_partial_clauses_must_not_be_consumed(text):
    assert not commercial_parts(text)
    assert separate(text) == text
    assert term(text) is None
