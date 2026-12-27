"""Conflicts and protected exports must retain independent verified evidence."""
import pytest
from types import SimpleNamespace

from app.consult_answers import Reviewed, merge_replies
from app.consult_v3 import build_questions
from contracts.v3.adapters.models import Item
from test_consult_v3 import answer_source, indexed_reply, make_wire, model, ok, with_answer

BRIEF = "draft-123-brief"
ANSWER = answer_source("q-detail")
EXPORT = "강의 명단을 CSV로 저장할 때 휴대폰 번호를 제외해 주세요."
PARTIAL = "강의 명단을 엑셀로 내려받고 싶어요. 연락처는 일부만 가려 주세요."


@pytest.mark.parametrize("question,answer,conflict", [
    ("휴대폰 번호를 파일에 표시할까요?", "네", True),
    ("강의 정원은 최대 몇 명인가요?", "최대 16명", False),
])
def test_successful_prose_cannot_bypass_the_export_guard(question, answer, conflict):
    from test_consult_requirements import Local, invoke, item

    wire = make_wire(EXPORT)
    with_answer(wire, "q-detail", question, answer)

    class Model(Local):
        open_dialogue = True

        def generate(self, payload, schema, *args, **kwargs):
            if "items" in schema["properties"]:
                return {"items": [item("강의 명단 내보내기", "강의 명단을 CSV로 저장할 때 휴대폰 번호를 제외합니다.")]}
            if "tags" in schema["properties"]:
                return {"tags": "F" * (1 + len(payload["answer_indices"])), "question": ""}
            return dict(state="KNOWN", quote=answer)

    response = invoke(Model(), wire)
    if conflict:
        assert not response.result.suggested_items
        assert any(q.question_id == "q-export_fields" for q in response.result.questions)
    else:
        assert len(response.result.suggested_items) == 2
        assert any("16명" in i.text for i in response.result.suggested_items)
        assert any("휴대폰 번호를 제외합니다" in i.text for i in response.result.suggested_items)


def feature(key, text, sid, state="KNOWN"):
    return Item(item_key=key, item_id="item-" + key, title="작업 기록 수정", text=text,
                kind="FEATURE", state=state, source_ids=[sid])


@pytest.mark.parametrize("saved", [False, True])
def test_same_feature_name_cannot_override_a_different_permission(saved):
    original = feature("updates", "작성자만 작업 기록을 수정할 수 있습니다.", BRIEF)
    reply = feature("fresh", "관리자만 작업 기록을 수정할 수 있습니다.", ANSWER)
    existing = {"updates": original}
    selected = {} if saved else existing
    current = existing if saved else {}
    conflicts = {}
    review = Reviewed(items=[reply])
    merge_replies(review, selected, current, {}, conflicts, set())
    assert not selected and conflicts == {"updates": [BRIEF, ANSWER]}
    assert not saved or current["updates"] is original
    assert original.source_ids == [BRIEF]
    questions = build_questions(SimpleNamespace(questions=[]), current, selected, {}, set(),
                                conflicts, {}, set(), set(), {})
    assert any(q.question_id == "q-updates" and "어느 내용" in q.question for q in questions)


def test_later_reply_cannot_silently_restore_a_disputed_feature():
    original = feature("updates", "작성자만 작업 기록을 수정할 수 있습니다.", BRIEF)
    first = feature("fresh", "관리자만 작업 기록을 수정할 수 있습니다.", ANSWER)
    second = feature("updates", "누구나 작업 기록을 수정할 수 있습니다.", answer_source("q-other"))
    selected, conflicts = {"updates": original}, {}
    merge_replies(Reviewed(items=[first, second]), selected, {}, {}, conflicts, set())
    assert not selected and conflicts == {"updates": [BRIEF, ANSWER, answer_source("q-other")]}


def test_identical_proposals_keep_both_origins_without_changing_the_saved_item():
    body = "작성자만 작업 기록을 수정할 수 있습니다."
    original = feature("updates", body, BRIEF)
    reply = feature("fresh", body, ANSWER)
    selected = {"updates": original}
    conflicts = {}
    merge_replies(Reviewed(items=[reply]), selected, {}, {}, conflicts, set())
    assert not conflicts and list(selected) == ["updates"]
    assert selected["updates"].source_ids == [BRIEF, ANSWER]
    assert original.source_ids == [BRIEF]
    selected = {}
    merge_replies(Reviewed(items=[reply]), selected, {"updates": original}, {}, conflicts, set())
    assert not selected and original.source_ids == [BRIEF]


def test_manual_exclusion_still_blocks_an_affirmative_answer():
    original = feature("updates", "작업 기록 수정 기능은 제외합니다.", BRIEF, "EXCLUDED")
    reply = feature("fresh", "관리자가 작업 기록을 수정합니다.", ANSWER)
    selected, conflicts, warnings = {}, {}, set()
    merge_replies(Reviewed(items=[reply]), selected, {"updates": original}, {}, conflicts, warnings)
    assert not selected and not conflicts and "DRAFT_EXCLUSION_REQUIRES_EDIT" in warnings


@pytest.mark.parametrize("brief,tags", [(EXPORT, "FF"), (PARTIAL, "FFF")])
def test_unrelated_capacity_survives_redaction_review(model, brief, tags):
    wire = make_wire(brief)
    with_answer(wire, "q-detail", "강의 정원은 최대 몇 명인가요?", "최대 16명")
    indexed_reply(model, tags)
    response = ok(wire)
    cards = response.result.suggested_items
    capacity, = [i for i in cards if i.source_ids == [ANSWER]]
    assert "16명" in capacity.text and capacity.state == "KNOWN"
    if brief == EXPORT:
        export, = [i for i in cards if i.source_ids == [BRIEF]]
        assert "휴대폰 번호를 제외합니다." in export.text
        assert set(response.used_source_ids) == {BRIEF, ANSWER}
        assert not any("가릴 항목" in q.question for q in response.result.questions)
    else:
        assert cards == [capacity] and response.used_source_ids == [ANSWER]
        assert any("가릴 항목" in q.question for q in response.result.questions)


def test_conflicting_export_answer_does_not_drop_a_separate_time_limit(model):
    wire = make_wire(EXPORT)
    with_answer(wire, "q-detail", "수업 몇 시간 전까지 취소할 수 있나요?", "4시간 전까지")
    with_answer(wire, "q-shown", "휴대폰 번호도 파일에 표시할까요?", "네")
    indexed_reply(model, "FF")
    response = ok(wire)
    card, = response.result.suggested_items
    assert card.source_ids == response.used_source_ids == [ANSWER]
    assert "수업 4시간 전까지" in card.text and "취소" in card.text
    assert any(q.question_id == "q-export_fields" for q in response.result.questions)


def test_unverified_answer_cannot_supply_a_standalone_limit(model):
    wire = make_wire(PARTIAL)
    with_answer(wire, "q-detail", "강의 정원은 최대 몇 명인가요?", "최대 16명")
    wire["sources"][-1]["version"] -= 1
    indexed_reply(model, "FF")
    response = ok(wire)
    assert not response.result.suggested_items and not response.used_source_ids
    assert any(q.question_id == "q-export_fields" for q in response.result.questions)


@pytest.mark.parametrize("question,value", [
    ("휴대폰 번호를 파일에 표시할까요?", "네"),
    ("내려받을 파일에 몇 명까지 표시할까요?", "최대 16명"),
    ("강의 정원은 최대 몇 명인가요?", "16명까지. 휴대폰 번호도 공개해 주세요."),
])
def test_redaction_cannot_be_relaxed_by_an_answer(model, question, value):
    wire = make_wire(EXPORT)
    with_answer(wire, "q-detail", question, value)
    indexed_reply(model, "F" if len(value) == 1 else "FFF" if ". " in value else "FF")
    result = ok(wire).result
    assert all(i.source_ids == [BRIEF] and "휴대폰 번호를 제외합니다." in i.text
               for i in result.suggested_items)
    assert any("가릴 항목" in q.question for q in result.questions)
