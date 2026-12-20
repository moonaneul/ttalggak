"""Generated scope names must be complete in the title, body and next question."""
import pytest
from app.consult_surface_check import readable, readable_question, usable_title
from test_consult_requirements import Local, invoke, make_wire


@pytest.mark.parametrize("source,state,expected", [
    ("결과물을 첨부하는 건 좀 더 생각해 볼게요.", "UNDECIDED", "결과물 첨부하기"),
    ("사진을 올리는 건 이번에 빼 주세요.", "EXCLUDED", "사진 올리기"),
])
def test_spoken_nominalization_is_not_a_label(source, state, expected):
    model = Local({"tags": "U" if state == "UNDECIDED" else "X", "question": ""})
    result = invoke(model, make_wire(source)).result
    card, = result.suggested_items
    assert (card.title, card.state) == (expected, state)
    assert card.source_ids == ["draft-123-brief"]
    assert expected in card.text and "는 건" not in card.text
    assert not any("는 건" in q.question for q in result.questions)
    if state == "UNDECIDED":
        assert any(expected in q.question for q in result.questions)
    else:
        assert card.item_key in result.excluded_item_keys


@pytest.mark.parametrize("fragment", [
    "예약 사진을 올리는 건", "내역을 확인하는 걸", "참가 신청을 받는 것은",
    "의뢰자가 직접 고르는 거는", "영수증을 다시 받는 건 이번에",
    "파일을 보내는 게", "모든 사람이 조회할 수 있는 건", "신청 결과를 변경하려면",
    "그동안 처리했는데", "이전에 따로 모았던", "요청을 받고 나서",
])
def test_incomplete_text_inside_a_template_is_still_incomplete(fragment):
    assert not usable_title(fragment)
    assert not readable("제외 항목", f"이번 작업 범위에서 ‘{fragment}’ 항목을 제외합니다.", "")
    assert not readable("선택 항목", f"‘{fragment}’ 항목의 포함 여부는 아직 정해지지 않았습니다.", "")
    assert not readable_question(f"이번 범위에 ‘{fragment}’ 기능을 포함할까요?")


@pytest.mark.parametrize("name", ["미처리 건", "접수 건", "하루 한 건", "사용자 요청 건", "보류한 주문", "삭제한 내역", "학교 행사 참여 여부", "마지막으로 본 항목", "기록 불러오기"])
def test_concrete_scope_names_are_retained(name):
    assert usable_title(name)
    assert readable(name, f"이번 작업 범위에서 ‘{name}’ 항목을 제외합니다.", "")


def test_literal_copy_for_a_screen_does_not_become_a_scope_label():
    assert readable("도움말 표시", "화면에 ‘가입하려면’ 문구를 표시합니다.", "")


@pytest.mark.parametrize("reply,expected", [
    ("네, 포함해 주세요.", "KNOWN"),
    ("아니요, 제외해 주세요.", "EXCLUDED"),
    ("미정이에요.", "UNDECIDED"),
])
def test_use_the_question_actually_generated_by_the_previous_turn(reply, expected):
    from test_consult_requirements import with_answer
    from test_consult_v3 import answer_source

    source = "결과물을 첨부하는 건 좀 더 생각해 볼게요."
    model = Local({"tags": "U", "question": ""}, {"tags": "UF", "question": ""})
    model.open_dialogue = True
    request = make_wire(source)
    before = invoke(model, request).result
    card, = before.suggested_items
    question = next(q for q in before.questions if card.item_id in q.related_item_ids)
    with_answer(request, question.question_id, question.question, reply, run_id=7)
    result = invoke(model, request).result
    after, = result.suggested_items
    assert after.state == expected
    assert (after.title, after.item_key) == (card.title, card.item_key)
    assert after.source_ids == [answer_source(question.question_id, 7)]
    assert question.question_id not in {q.question_id for q in result.questions}


@pytest.mark.parametrize("source,tag,title,state", [
    ("사진을 올리는 건 이번에 빼 주세요.", "F", "사진 올리기", "EXCLUDED"),
    ("역할을 바꾸는 건 이번엔 빼 주세요.", "F", "역할 바꾸기", "EXCLUDED"),
    ("방문 기록을 보는 건 좀 더 생각해 볼게요.", "F", "방문 기록 보기", "UNDECIDED"),
    ("영상을 등록하는 건 아직 고민 중이에요.", "U", "영상 등록하기", "UNDECIDED"),
    ("서류를 첨부하는 건 나중에 고민해 볼게요.", "F", "서류 첨부하기", "UNDECIDED"),
])
def test_direct_scope_and_answer_do_not_depend_on_a_fluent_paraphrase(source, tag, title, state):
    model = Local({"tags": tag, "question": ""})
    model.open_dialogue = True
    result = invoke(model, make_wire(source)).result
    assert len(model.inputs) == 1 and "answer_indices" in model.inputs[0]
    card, = result.suggested_items
    assert (card.title,card.state,card.source_ids) == (title,state,["draft-123-brief"])
    assert result.excluded_item_keys == ([card.item_key] if state == "EXCLUDED" else [])
    if state == "EXCLUDED":
        assert "제외합니다." in card.text
    else:
        assert any(title in q.question for q in result.questions)


@pytest.mark.parametrize("text", [
    "명단에 주소를 넣는 건 이번에 빼 주세요.", "게시물을 삭제하고 수정하는 건 빼 주세요.",
    "사진을 올리는 건 빼 주세요. 주소는 남겨 주세요.", "문서를 안 보내는 건 생각해 볼게요.",
    "열람을 차단하는 건 나중에 생각해 볼게요.", "회원만 사진을 보는 건 빼 주세요.",
    "요청을 보내는 건 금요일까지 빼 주세요.", "계좌 번호를 가리는 건 빼 주세요.",
    "거기에 올리는 건 고민해 볼게요.", "회원 사진을 공개하는 건 일단 빼 주세요.",
])
def test_single_action_scope_does_not_decide_roles_fields_or_exceptions(text):
    from app.consult_language import single_scope
    assert single_scope(text) is None
