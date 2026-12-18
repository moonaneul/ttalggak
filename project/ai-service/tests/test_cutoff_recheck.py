"""A saved cancellation deadline is not an unconfirmed sentence in the brief."""
from hashlib import sha256
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import change_v3
from app.consult_v3 import cutoff_conflicts
from app.main import app
from contracts.v3.adapters.models import ConsultOK, ConsultRequest, Item, validate_pair


EXAMPLE = Path(__file__).resolve().parents[2] / "contracts/v3/examples/CONSULT_request.json"
ANSWER_ID = "answer-" + sha256(b"5:q-cancellation").hexdigest()
SAVED_ID = "draft-123-item-saved"


def evidence(source_id, text):
    return dict(source_id=source_id, version=2, kind="DRAFT", role="CANDIDATE_UNCONFIRMED",
                text=text, content_hash=sha256(text.encode()).hexdigest(), document_id=None,
                start_offset=0, end_offset=len(text))


def deadline(text, sid, key="cancellation", state="KNOWN"):
    return Item(item_id="saved" if key == "cancellation" else key, item_key=key, kind="CONDITION",
                state=state, title="취소 가능 기한", text=text, source_ids=[sid] if sid else [])


def request_data(saved_source, *, state="KNOWN", old=3, new=24):
    data = json.loads(EXAMPLE.read_bytes())
    data["context"].update(draft_id="123", draft_version=2)
    brief = "예약을 받습니다. 결제는 제외합니다."
    saved = deadline(f"방문 {old}시간 전까지 취소할 수 있어야 합니다.", saved_source, state=state)
    answer = f"방문 {new}시간 전까지 취소할 수 있어야 합니다."
    data["payload"].update(brief=brief, known_items=[saved.model_dump()],
                           answers=[dict(question_id="q-cancellation", answer_text=answer)])
    data["sources"] = [evidence("draft-123-brief", brief)]
    if saved_source:
        data["sources"].append(evidence(saved_source, f"[사용 대상: CUSTOMER]\n{saved.title}\n{saved.text}"))
    data["sources"].append(evidence(ANSWER_ID, "[사장님 상담 답변 / 원 상담 5 / 질문 q-cancellation]\n"
                                    f"방문 몇 시간 전까지 취소할 수 있나요?\n답변: {answer}"))
    return data


@pytest.fixture
def consult(monkeypatch):
    monkeypatch.setenv("AI_SERVICE_TOKEN", "fixture-only")
    monkeypatch.setenv("AI_LOCAL_MODEL_PORT", "18065")
    monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN", "fixture-model")
    def label_parts(payload, *_args, **_kwargs):
        # Unverified answers are deliberately absent from the indexed input.
        return {"tags": "C" * len(payload["answer_indices"]) + "FX", "question": ""}

    monkeypatch.setattr(change_v3, "ask_local_json", label_parts)

    def call(data):
        raw = json.dumps(data, ensure_ascii=False).encode()
        response = TestClient(app).post("/internal/v3/analyses", content=raw, headers={
            "X-Internal-Token": "fixture-only", "X-Request-SHA256": sha256(raw).hexdigest(),
        })
        assert response.status_code == 200, response.json()
        checked = ConsultOK.model_validate(response.json())
        validate_pair(ConsultRequest.model_validate(data), checked)
        return checked
    return call


@pytest.mark.parametrize(("source_id", "old", "new"), [(None, 3, 24), (SAVED_ID, 7, 2)])
def test_existing_deadline_requires_a_choice_and_keeps_exclusion(consult, source_id, old, new):
    data = request_data(source_id, old=old, new=new)
    response = consult(data)
    result = response.result
    assert not any(i.item_id == "saved" or "취소" in i.text for i in result.suggested_items)
    assert any(i.state == "KNOWN" and "예약" in i.text for i in result.suggested_items)
    assert [i.state for i in result.suggested_items if "결제" in i.text] == ["EXCLUDED"]
    choice, = [q for q in result.questions if "취소" in q.question]
    assert choice.related_item_ids == ["saved"]
    assert f"{old}시간 전" in choice.question and f"{new}시간 전" in choice.question
    assert choice.question.endswith("?") and choice.question in result.unresolved_topics
    assert set(response.used_source_ids) == {s["source_id"] for s in data["sources"]}


def test_tentative_deadline_still_accepts_a_verified_answer(consult):
    result = consult(request_data(SAVED_ID, state="UNDECIDED")).result
    item, = [i for i in result.suggested_items if i.item_id == "saved"]
    assert item.state == "KNOWN" and item.source_ids == [ANSWER_ID] and "24시간 전" in item.text
    assert not any("취소" in q.question for q in result.questions)


@pytest.mark.parametrize("text", ["24시간", "24시간 전", "3시간 전"])
def test_first_short_duration_is_not_a_choice_or_an_independent_feature(consult, text):
    data = request_data(SAVED_ID)
    data["payload"]["answers"][0]["answer_text"] = text
    header = "[사장님 상담 답변 / 원 상담 5 / 질문 q-cancellation]"
    data["sources"][-1] = evidence(ANSWER_ID, f"{header}\n방문 몇 시간 전까지 취소할 수 있나요?\n답변: {text}")
    result = consult(data).result
    assert not any("시간" in i.text for i in result.suggested_items)
    choices = [q.question for q in result.questions if "취소" in q.question]
    if text == "3시간 전":
        assert not choices
    else:
        assert len(choices) == 1 and "3시간 전" in choices[0] and "24시간 전" in choices[0]


def test_matching_times_do_not_hide_an_unrelated_cancellation_condition():
    saved = {"cancellation": deadline("방문 3시간 전까지 취소 가능합니다.", "a")}
    proposed = {"cancellation": deadline("방문 180분 전까지 취소 가능합니다.", "b"),
                "shipping": deadline("배송 5일 전까지 취소 가능합니다.", "c", "shipping")}
    conflicts = {}
    assert cutoff_conflicts(proposed, saved, conflicts) == {}
    assert set(proposed) == {"cancellation", "shipping"} and not conflicts


def test_unrelated_cutoff_does_not_hide_the_changed_deadline():
    saved = {"cancellation": deadline("방문 하루 전까지 취소 가능합니다.", "a")}
    proposed = {"cancellation": deadline("방문 90분 전까지 취소 가능합니다.", "b"),
                "shipping": deadline("배송 5일 전까지 취소 가능합니다.", "c", "shipping")}
    conflicts = {}
    values = cutoff_conflicts(proposed, saved, conflicts)
    assert set(proposed) == {"shipping"} and saved["cancellation"].text.startswith("방문 하루")
    assert conflicts == {"cancellation": ["a", "b"]}
    assert values == {"cancellation": ["하루 전", "90분 전"]}


def answer_choice(consult, answer, *, current=3, valid_source=True):
    original = consult(request_data(SAVED_ID))
    prompt, = [q for q in original.result.questions if q.question_id == "q-cancellation"]
    data = request_data(SAVED_ID, old=current)
    data["payload"]["answers"][0]["answer_text"] = answer
    header = "[사장님 상담 답변 / 원 상담 5 / 질문 q-cancellation]"
    data["sources"][-1] = evidence(ANSWER_ID if valid_source else "answer-wrong",
                                    f"{header}\n{prompt.question}\n답변: {answer}")
    return consult(data).result


@pytest.mark.parametrize("answer", [
    "24시간", "24시간 전까지요", "24시간 전으로 해 주세요.", "방문 24시간 전까지 취소할 수 있어야 합니다.",
])
def test_answer_to_the_choice_can_be_applied_once(consult, answer):
    result = answer_choice(consult, answer)
    replacement, = [i for i in result.suggested_items if i.item_id == "saved"]
    assert replacement.text == "방문 24시간 전까지 취소할 수 있어야 합니다."
    assert replacement.source_ids == [SAVED_ID, ANSWER_ID]
    assert not any("취소" in q.question for q in result.questions)
    assert not any("24시간" in i.text and i.item_id != "saved" for i in result.suggested_items)


@pytest.mark.parametrize(("value", "current"), [("3시간", 3), ("24시간", 24)])
def test_keeping_or_reanalyzing_the_saved_choice_does_not_repeat_it(consult, value, current):
    result = answer_choice(consult, value, current=current)
    assert not any("취소" in q.question for q in result.questions)
    assert all("시간" not in i.text for i in result.suggested_items)


@pytest.mark.parametrize("answer", [
    "2.4시간", "-24시간", "24시간?", "24시간 후", "24시간 또는 3시간", "24시간은 안 돼요.", "수업 24시간 전까지",
])
def test_unoffered_or_ambiguous_answer_never_changes_the_current_deadline(consult, answer):
    result = answer_choice(consult, answer)
    assert not any(i.item_id == "saved" or "시간" in i.text for i in result.suggested_items)
    choice, = [q for q in result.questions if "취소" in q.question]
    assert "3시간 전" in choice.question and "24시간 전" in choice.question


def test_old_choices_and_wrong_question_sources_do_not_authorize_a_new_change(consult):
    stale = answer_choice(consult, "24시간 전", current=5)
    assert not any(i.item_id == "saved" for i in stale.suggested_items)
    assert any("5시간 전" in q.question and "24시간 전" in q.question for q in stale.questions)
    unverified = answer_choice(consult, "24시간 전", valid_source=False)
    assert not any(i.item_id == "saved" or "24시간" in i.text for i in unverified.suggested_items)
