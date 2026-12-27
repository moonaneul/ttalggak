"""Exercise the first question that actually leads to the next request."""
import pytest

from test_consult_requirements import Local, make_wire, invoke, with_answer, item
from test_consult_result_detail import BRIEF, QID
from test_consult_v3 import source, answer_source


def submit(req, tags):
    model = Local({"tags":tags,"question":"방문자에게 어떤 정보를 공개할까요?"})
    model.open_dialogue = True
    response = invoke(model, req)
    assert len(model.inputs) == 1 and "의뢰" not in model.inputs[0]
    return response


@pytest.mark.parametrize("brief", [
    "웹사이트를 만들고 싶어요.", "앱이 필요해요.", "홈페이지를 만들어 주세요.",
    "웹 사이트가 필요합니다.", "사이트를 원합니다.", "동아리를 위한 홈페이지가 필요해요.",
])
@pytest.mark.parametrize("tag", list("FNUCX"))
@pytest.mark.parametrize("fixed", [False, True])
def test_ask_first_then_submit_that_exact_question(brief, tag, fixed):
    req = make_wire(brief)
    if fixed:
        req["sources"].append(source("draft-123-budget", "예산: 3000000원", 2))
    first = submit(req, tag)
    assert not first.result.suggested_items
    question, = first.result.questions
    assert question.question_id == "q-detail" and "기능" in question.question
    assert all(x in question.reason for x in ("누가", "결과", "예를 들어"))
    assert first.result.unresolved_topics == [question.question]
    with_answer(req, question.question_id, question.question, BRIEF, 52)
    next_reply = submit(req, "FF")
    proposal, = next_reply.result.suggested_items
    assert "게임" in proposal.title and "추천" in proposal.text and "기분" in proposal.text
    assert proposal.source_ids == [answer_source("q-detail", 52)]
    assert all(x not in proposal.text for x in ("운영", "빈자리", "손님", "장르"))
    assert next_reply.result.questions[0].question_id == QID


def test_concrete_action_still_uses_the_draft_path():
    model = Local({"items":[item("부품 이력 조회","기사가 부품 이력을 조회할 수 있습니다.")]})
    model.open_dialogue = True
    answer = invoke(model, make_wire("기사가 부품 이력을 조회할 수 있게 해 주세요."))
    assert "조회" in answer.result.suggested_items[0].text
    assert all("가장 먼저" not in q.question for q in answer.result.questions)
