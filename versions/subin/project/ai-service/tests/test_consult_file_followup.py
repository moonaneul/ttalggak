"""A consultation must accept an answer to the question it actually asked."""
import pytest

from app import change_v3
from test_consult_v3 import answer_source, make_wire, model, ok, with_answer

PARTIAL = "회원 명단을 엑셀로 내려받고 싶어요. 연락처는 일부만 가려 주세요."
QUESTION = "파일에 표시할 항목과 가릴 항목을 나누어 알려 주실 수 있나요?"
QID = "q-export_fields"


@pytest.fixture
def indexed(model, monkeypatch):
    def generate(payload, schema, *_args, **_kwargs):
        if "tags" in schema["properties"]:
            n = len(payload["brief"]["text"].splitlines()) + len(payload["answer_indices"])
            return {"tags": "F" * n, "question": ""}
        return {"items": [], "questions": []}

    monkeypatch.setattr(change_v3, "ask_local_json", generate)


@pytest.mark.parametrize("field,edge,n", [
    ("연락처", "끝", 4),
    ("학번", "앞", 2),
    ("접수 번호", "뒤", 3),
])
def test_actual_question_accepts_a_bounded_mask(indexed, field, edge, n):
    wire = make_wire(PARTIAL.replace("연락처는", field + ("은" if field == "학번" else "는")))
    first = ok(wire)
    assert not first.result.suggested_items
    question, = [q for q in first.result.questions if q.question_id == QID]
    assert question.question == QUESTION
    topic = field + ("은" if field == "학번" else "는")
    with_answer(wire, question.question_id, question.question, f"이름은 표시하고 {topic} {edge} {n}자리만 가려 주세요.")
    response = ok(wire)
    item, = response.result.suggested_items
    assert item.source_ids == response.used_source_ids == ["draft-123-brief", answer_source(QID)]
    assert item.state == "KNOWN" and item.kind == "FEATURE"
    assert all(word in item.text for word in ("회원 명단", "엑셀", "이름", "표시", field, edge, f"{n}자리", "가립"))
    assert {q.question_id for q in response.result.questions} <= {"q-budget", "q-delivery_date"}


@pytest.mark.parametrize("answer", [
    "연락처를 표시하고 이름은 끝 4자리만 가려 주세요.",
    "이름은 표시하고 주소는 앞 2자리만 가려 주세요.",
    "이름은 표시하고 연락처는 뒤 0자리만 가려 주세요.",
    "이름은 표시하고 연락처는 끝 4자리만 보여 주세요.",
    "이름은 표시하고 연락처는 끝 4자리만 가리지 마세요.",
    "이름 빼고는 표시하고 연락처는 끝 4자리만 가려 주세요.",
    "전화번호를 표시하고 연락처는 앞 4자리만 가려 주세요.",
    "이름 외에는 표시하고 연락처는 앞 4자리만 가려 주세요.",
    "네", "잘 모르겠어요.", "이름은 표시하고 연락처는 끝 4자리만 가려 주세요. 이메일도 공개해요.",
])
def test_never_guess_or_invert_the_protected_field(indexed, answer):
    req = make_wire(PARTIAL)
    with_answer(req, QID, QUESTION, answer)
    result = ok(req).result
    assert not result.suggested_items
    assert any(q.question_id == QID and q.question != QUESTION and "직접" in q.reason for q in result.questions)


@pytest.mark.parametrize("tamper", ["version", "question", "another", "field", "source"])
def test_only_accept_the_exact_proven_turn(indexed, tamper):
    req = make_wire(PARTIAL if tamper != "field" else PARTIAL.replace("일부만 ", ""))
    with_answer(req, QID, QUESTION if tamper != "question" else "연락처를 포함할까요?",
                "이름은 표시하고 연락처는 끝 4자리만 가려 주세요.")
    if tamper == "version":
        req["sources"][-1]["version"] -= 1
    if tamper == "another":
        with_answer(req, "q-more", "전화번호도 파일에 표시할까요?", "네")
    if tamper == "source":
        req["sources"][0]["version"] -= 1
    result = ok(req).result
    assert not any("4자리" in card.text for card in result.suggested_items)
    assert any(q.question_id == QID for q in result.questions)


@pytest.mark.parametrize("text", [
    "기증자 이름을 뺀 명단을 내려받게 해 주세요.",
    "이메일 주소는 제외한 회원 목록을 내보내 주세요.",
    "학생 번호를 넣지 않고 파일을 다운로드하게 해 주세요.",
    "신청서에서 주소가 보이지 않게 PDF로 저장해 주세요.",
    "연락처는 숨긴 채로 방문자 명단을 엑셀로 저장해 주세요.",
])
def test_protect_omissions_even_without_a_named_format_or_order(indexed, text):
    req = make_wire(text)
    with_answer(req, "q-detail", "명단에 모든 항목을 표시할까요?", "네")
    result = ok(req).result
    assert not result.suggested_items
    assert any(q.question_id == QID for q in result.questions)


@pytest.mark.parametrize("text", [
    "휴무일을 제외한 일정을 등록해 주세요. 회원 명단을 엑셀로 내려받고 싶어요.",
    "상품 목록을 엑셀로 내려받고 싶어요. 결제 기능은 제외해 주세요.",
    "신청서 파일을 내려받게 해 주세요. 문자 발송은 빼 주세요.",
    "회원 명단을 파일로 내려받고 싶어요.",
    "상품 목록을 엑셀로 내려받고 싶어요, 결제 기능은 제외해 주세요.",
])
def test_unrelated_exclusion_does_not_cancel_an_export(indexed, text):
    assert all(q.question_id != QID for q in ok(make_wire(text)).result.questions)


@pytest.mark.parametrize("first", [True, False])
def test_quoted_budget_and_file_reply_are_both_kept(indexed, first):
    req = make_wire(PARTIAL)
    turns = [(QID, QUESTION, "이름은 표시하고 연락처는 끝 4자리만 가려 주세요."),
             ("q-budget", "개발 예산이 정해졌나요?", "견적을 받아 보고 싶어요.")]
    for turn in turns if first else reversed(turns):
        with_answer(req, *turn)
    result = ok(req).result
    export, = [i for i in result.suggested_items if "4자리" in i.text]
    assert export.source_ids == ["draft-123-brief", answer_source(QID)]
    budget, = [i for i in result.suggested_items if "견적" in i.text]
    assert budget.source_ids == [answer_source("q-budget")]
    assert not any(q.question_id == QID for q in result.questions)


def test_clarifying_twice_keeps_the_newest_reply(indexed):
    wire = make_wire(PARTIAL)
    with_answer(wire, QID, QUESTION, "모르겠어요.")
    retry, = [q for q in ok(wire).result.questions if q.question_id == QID]
    assert retry.question != QUESTION
    new_wire = make_wire(PARTIAL, version=3)
    with_answer(new_wire, QID, retry.question, "이름을 표시하고 연락처는 끝 4자리만 가려 주세요.", 6)
    result = ok(new_wire).result
    item, = result.suggested_items
    assert item.source_ids == ["draft-123-brief", answer_source(QID, 6)]
    assert not any(q.question_id == QID for q in result.questions)


@pytest.mark.parametrize("answer", ["끝 4자리만 가려 주세요", "연락처의 끝 4자리만 가려 주세요."])
def test_mask_only_reply_cannot_introduce_a_visible_column(indexed, answer):
    req = make_wire(PARTIAL)
    first, = [q for q in ok(req).result.questions if q.question_id == QID]
    assert "끝 4자리만 가려 주세요" in first.reason and "개인정보" in first.reason
    with_answer(req, QID, first.question, answer)
    response = ok(req)
    item, = response.result.suggested_items
    assert "연락처의 끝 4자리만 가립니다." in item.text
    assert "표시" not in item.text and "이름" not in item.text
    assert item.source_ids == response.used_source_ids == ["draft-123-brief", answer_source(QID)]
    assert not any(q.question_id == QID for q in response.result.questions)


@pytest.mark.parametrize("answer", [
    "이름은 표시하고 앞 3자리만 가려 주세요.",
    "연락처는 앞 3자리만 공개해 주세요.",
    "전화번호는 앞 3자리만 가려 주세요.",
    "담당자 이름은 공개하고 연락처는 앞 3자리만 가려 주세요.",
])
def test_missing_ambiguous_or_public_columns_are_held(indexed, answer):
    req = make_wire(PARTIAL)
    with_answer(req, QID, QUESTION, answer)
    result = ok(req).result
    assert not result.suggested_items
    assert any(q.question_id == QID for q in result.questions)


@pytest.mark.parametrize("repeat", [False, True])
def test_withheld_export_asks_only_for_the_unknown_mask(model, monkeypatch, repeat):
    def generate(payload, schema, *_args, **_kwargs):
        if "tags" in schema["properties"]:
            n = len(payload["brief"]["text"].splitlines()) + len(payload["answer_indices"])
            return {"tags": "F" * n, "question": "회원 명단을 엑셀로 받을 수 있나요?"}
        return {"items": [], "questions": []}

    monkeypatch.setattr(change_v3, "ask_local_json", generate)
    req = make_wire(PARTIAL)
    if repeat:
        with_answer(req, QID, QUESTION, "연락처를 그대로 공개해 주세요.")
    questions = ok(req).result.questions
    assert [q.question_id for q in questions if q.question_id not in {"q-budget", "q-delivery_date"}] == [QID]
