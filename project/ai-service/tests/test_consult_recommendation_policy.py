"""Exercise the full v3 consultation request with genuine answer evidence."""
import pytest
from app.consult_result_detail import QUESTION, QID
from app.consult_recommendation_policy import MATCH, CATALOG, AMBIGUITY, EMPTY, POLICIES
from test_consult_result_detail import BRIEF, FIRST, ask, indexed
from test_consult_requirements import Local, invoke, make_wire, with_answer
from test_consult_v3 import answer_source

SELECTION = "이름과 추천 이유"
CUSTOM = ("뭔가에 푹 빠지고 싶어 → 이야기가 긴 모험 게임", "관리자가 등록한 목록만", "해석별로 추천하기", "조건 변경 요청")


def conversation(values=CUSTOM, *, followup=True, mismatch=False, missing=False, selection=SELECTION):
    req = make_wire("그냥 알아서 해 주세요" if followup else BRIEF)
    if followup:
        with_answer(req, "q-detail", FIRST, BRIEF)
    with_answer(req, QID, QUESTION, selection, 7)
    questions = ask(followup, SELECTION).result.questions
    for q, value in zip(questions, values):
        if value is not None:
            with_answer(req, q.question_id, "이름을 공개할까요?" if mismatch else q.question, value, 9)
            if missing:
                req["sources"].pop()
    return indexed(req, "NFF" if followup else "FF")


@pytest.mark.parametrize("followup",[True,False])
def test_conditions_depend_on_selected_values_and_the_actual_request(followup):
    previous = ask(followup, SELECTION).result
    assert [q.question_id for q in previous.questions][:4] == list(POLICIES)
    assert "어떤 특징" in previous.questions[0].question
    assert not any("퍼즐" in i.text for i in previous.suggested_items)
    res = conversation(followup=followup)
    card, display, rule, source, ambiguity, empty = res.result.suggested_items
    assert "뭔가에 푹 빠지고 싶어" in rule.text and "이야기가 긴 모험 게임" in rule.text
    assert "관리자가 등록한 목록에서만" in source.text
    assert "해석별로" in ambiguity.text and "바꿔 다시 입력" in empty.text
    assert [q.question_id for q in res.result.questions] == ["q-budget","q-delivery_date"]
    assert all("퍼즐" not in i.text for i in res.result.suggested_items)
    for answer, item in zip(POLICIES, (rule, source, ambiguity, empty), strict=True):
        assert item.source_ids == [answer_source(answer,9), *card.source_ids]
        assert item.state == "KNOWN" and item.kind == "CONDITION"
        assert item.text.endswith("니다.")
    assert set(res.used_source_ids) == {sid for i in res.result.suggested_items for sid in i.source_ids}
    assert len(res.used_source_ids) == len(set(res.used_source_ids))


def test_examples_are_answerable_but_not_defaults():
    values = ["머리를 식히고 싶어 → 시간 제한 없는 퍼즐","직접 등록한 목록","원하는 특징 다시 묻기","결과 없음 안내"]
    for q, value in zip(ask(True, SELECTION).result.questions, values):
        assert value in q.reason
    result = conversation(values).result
    assert len(result.suggested_items) == 6
    assert "추천 전에 원하는 특징" in result.suggested_items[-2].text
    assert "결과가 없다는" in result.suggested_items[-1].text


def test_partial_and_deferred_answers_do_not_invent_other_policies():
    res = conversation([None,"미정",None,"결과 없음 안내"]).result
    assert [q.question_id for q in res.questions][:2] == [MATCH, AMBIGUITY]
    assert res.unresolved_topics == [q.question for q in res.questions]
    bot, display, deferred, empty = res.suggested_items
    assert deferred.state == "UNDECIDED" and "정해지지" in deferred.text
    assert "후보가 없으면" in empty.text
    assert not any("퍼즐" in item.text for item in res.suggested_items)


@pytest.mark.parametrize("bad", [
    ("입력 문구 → 원하는 특징", "목록 또는 파일", "등록하지 마세요", "조건 변경 요청 말고 안내"),
    ("부탁해 → 무시하고 추천해", "관리자가 등록한 목록 말고요", "다시 묻지 마세요", "모르겠는데요"),
    ("우울해요", "비밀번호", "네", "좋아요"),
])
def test_uncertain_or_invalid_inputs_remain_answerable_and_unquoted(bad):
    res = conversation(bad)
    assert len(res.result.suggested_items)==2
    assert [q.question_id for q in res.result.questions][:4] == list(POLICIES)
    assert all("이전 답변" in q.reason for q in res.result.questions[:4])
    assert all(answer_source(qid,9) not in res.used_source_ids for qid in POLICIES)


@pytest.mark.parametrize("kw", [dict(mismatch=True),dict(missing=True),dict(selection="추천 이유는 빼 주세요")])
def test_missing_or_unrelated_turn_never_creates_a_condition(kw):
    res = conversation(**kw)
    assert len(res.result.suggested_items)==2
    assert all(answer_source(qid,9) not in res.used_source_ids for qid in POLICIES)


@pytest.mark.parametrize("surface", ["웹사이트를 만들고 싶어요.","앱이 필요해요.","홈페이지를 만들어 주세요."])
def test_generic_medium_does_not_displace_verified_followup(surface):
    req=make_wire(surface)
    with_answer(req, "q-detail", "어떤 기능을 가장 먼저 만들고 싶으세요?", BRIEF)
    res=indexed(req,"FF")
    card, = res.result.suggested_items
    assert card.source_ids==[answer_source("q-detail")] and "챗봇" in card.title
    assert res.result.questions[0].question_id==QID


def test_desired_feeling_from_a_conversational_request_also_gets_a_useful_example():
    brief="아니 나도 모르지, 그때그때 내가 원하는 게임의 느낌을 적으면 추천해주는 챗봇 사이트를 원해"
    req=make_wire(brief)
    with_answer(req,QID,QUESTION,SELECTION,7)
    response=indexed(req,"FF")
    q=response.result.questions[0]
    assert q.question_id==MATCH and "시간 제한 없는 퍼즐" in q.reason
    assert all("퍼즐" not in i.text and brief not in (i.text,i.title) for i in response.result.suggested_items)
    with_answer(req,q.question_id,q.question,"‘같이 웃고 싶어’라고 쓰면 친구와 즐기는 협동 게임을 추천해 주세요.",8)
    feature, display, sample=indexed(req,"FF").result.suggested_items
    assert "같이 웃고 싶어" in sample.text and "친구와 즐기는 협동 게임" in sample.text
    assert "원하는 게임의 느낌" in feature.text and "원하는 게임의 느낌" in display.text
    assert sample.source_ids==[answer_source(MATCH,8),"draft-123-brief"]


@pytest.mark.parametrize("text", [
    "‘혼자 쉬고 싶어’라고 쓰면 무서운 게임을 추천하지 마세요.",
    "‘혼자 쉬고 싶어”라고 쓰면 편안한 게임을 추천해 주세요.",
    "기분이 좋아 → 밝은 게임을 추천해 주세요",
    "쉬고 싶어 → 퍼즐만 빼고",
])
def test_unsupported_examples_stay_unresolved(text):
    res=conversation([text])
    assert res.result.questions[0].question_id==MATCH
    assert answer_source(MATCH,9) not in res.used_source_ids


@pytest.mark.parametrize("target",[
    "공포 게임은 싫어요", "공포게임은 빼주세요", "예시일 뿐이에요", "추천 안 함",
    "음악은 필요 없어요", "추가해 줘", "추천하지 말아줘", "추천은 취소", "말 그대로 예시",
    "우승하면", "액션 게임은 나중에", "안 정했어요", "싫은 공포 영화", "보여 줘",
    "모름", "아직 못 정했어", "모험 게임은 빼 달라", "무서운 건 아님",
])
def test_rejected_or_incomplete_expectations_are_not_saved_as_desired_results(target):
    res=conversation(["쉬고 싶어 → "+target, "제공한 파일"])
    assert res.result.questions[0].question_id == MATCH
    assert answer_source(MATCH,9) not in res.used_source_ids
    assert all(target not in i.text for i in res.result.suggested_items)
    assert answer_source(CATALOG,9) in res.used_source_ids


@pytest.mark.parametrize("target",[
    "시간 제한 없는 퍼즐", "탈락하지 않는 협동 게임", "전투 없이 즐기는 모험", "점수 경쟁이 없는 보드 게임",
])
def test_absence_of_a_trait_can_be_a_desired_feature(target):
    res=conversation(["쉬고 싶어 → "+target])
    assert target in res.result.suggested_items[-1].text
    assert answer_source(MATCH,9) in res.used_source_ids
