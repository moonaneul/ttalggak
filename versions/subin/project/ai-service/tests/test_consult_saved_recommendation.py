"""An applied recommendation stays in the draft across subsequent turns."""
import pytest

from app.consult_result_detail import QUESTION, QID, KEY
from app.consult_recommendation_policy import POLICIES
from test_consult_recommendation_policy import SELECTION, CUSTOM
from test_consult_result_detail import BRIEF, FIRST, ask, indexed
from test_consult_requirements import make_wire, with_answer
from test_consult_v3 import answer_source, source


def retry(saved, *, followup=False, replies=(), selection=SELECTION, mismatch=False):
    req = make_wire("그냥 알아서 해 주세요" if followup else BRIEF)
    if followup:
        with_answer(req, "q-detail", FIRST, BRIEF)
    if selection:
        with_answer(req, QID, QUESTION, selection, 7)
    for q, value in zip(ask(followup, SELECTION).result.questions, replies):
        with_answer(req, q.question_id, q.question, value, 9)
    for idx, item in enumerate(saved):
        key = "itm" + str(idx)
        sid = "draft-123-item-" + key
        label = "다른 항목" if mismatch else item.title
        req["sources"].append(source(sid, f"[사용 대상: COMMON]\n{label}\n{item.text}", 2))
        req["payload"]["known_items"].append(item.model_copy(update={
            "item_id": key, "source_ids": [sid]}).model_dump())
    return indexed(req, ("N" if followup else "") + ("FF" if selection else "F"))


@pytest.mark.parametrize("followup", [True, False])
def test_applied_results_continue_without_replacing_saved_items(followup):
    previous = ask(followup, SELECTION).result.suggested_items
    resumed = retry(previous, followup=followup).result
    assert not resumed.suggested_items
    assert [q.question_id for q in resumed.questions][:4] == list(POLICIES)
    assert all(q.related_item_ids == ["itm0"] for q in resumed.questions[:4])
    res = retry(previous, followup=followup, replies=CUSTOM)
    assert [q.question_id for q in res.result.questions] == ["q-budget", "q-delivery_date"]
    base = answer_source("q-detail") if followup else "draft-123-brief"
    for qid, item in zip(POLICIES, res.result.suggested_items, strict=True):
        assert item.source_ids == [answer_source(qid, 9), base]
    assert set(res.used_source_ids) == {sid for i in res.result.suggested_items for sid in i.source_ids}


@pytest.mark.parametrize("idx", [0, 1])
def test_only_unapplied_items_can_be_proposed_again(idx):
    previous = ask(False, SELECTION).result.suggested_items
    result = retry([previous[idx]]).result
    fresh, = result.suggested_items
    assert fresh.text == previous[1-idx].text
    assert result.questions[0].question_id == next(iter(POLICIES))


@pytest.mark.parametrize("changes", [{"text": "이용자가 결정한 기준으로 추천합니다."},
                                     {"state": "EXCLUDED"}, {"state": "UNDECIDED"}])
@pytest.mark.parametrize("idx", [0, 1])
def test_edited_or_nonfinal_items_do_not_authorize_new_policies(changes, idx):
    previous = ask(False, SELECTION).result.suggested_items
    previous[idx] = previous[idx].model_copy(update=changes)
    result = retry(previous, replies=CUSTOM).result
    assert not result.suggested_items
    assert not any(q.question_id in (*POLICIES, QID) for q in result.questions)


def test_mismatched_evidence_does_not_authorize_new_policies():
    previous = ask(False, SELECTION).result.suggested_items
    assert not retry(previous, replies=CUSTOM, mismatch=True).result.suggested_items
    assert not retry(previous, replies=CUSTOM, selection="이름만").result.suggested_items


def test_applied_before_display_answer_can_still_choose_fields():
    previous = ask(False).result.suggested_items
    resumed = retry(previous, selection=None).result
    assert not resumed.suggested_items
    assert resumed.questions[0].question_id == QID
    display, = retry(previous).result.suggested_items
    assert display.item_key == KEY
    assert display.source_ids == [answer_source(QID, 7), "draft-123-brief"]
