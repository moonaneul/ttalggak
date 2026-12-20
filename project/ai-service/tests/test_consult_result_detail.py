"""Check the first question, its explanation and the user's next real choice."""
import pytest
from app.consult_result_detail import fields, focus, KEY, QID, QUESTION, same_result_question
from test_consult_requirements import Local, invoke, item, make_wire, with_answer
from test_consult_v3 import answer_source, source

BRIEF="딱히 정한 장르는 없고, 기분을 적으면 게임을 골라 주는 챗봇이면 좋겠어요."
FIRST="누가 어떤 일을 할 때 가장 불편한가요?"


def ask(followup, reply=""):
    req=make_wire("그냥 알아서 해 주세요" if followup else BRIEF)
    if followup:
        with_answer(req,"q-detail",FIRST,BRIEF)
    if reply:
        with_answer(req,QID,QUESTION,reply,7)
    if followup or reply:
        model=Local({"tags":("NF" if followup else "F")+("F" if reply else ""), "question":""})
    else:
        draft={"items":[item("기분에 따른 게임 추천","의뢰인이 기분을 말하면 챗봇이 적절한 장르의 게임을 추천합니다.")]}
        model=Local(draft,draft)
    model.open_dialogue=True
    return invoke(model,req)


@pytest.mark.parametrize("followup",[True,False])
def test_result_content_before_project_terms(followup):
    result=ask(followup).result
    card,=result.suggested_items
    assert card.title=="게임 추천 챗봇" and card.text=="사용자가 기분을 입력하면 챗봇이 그에 맞는 게임을 추천합니다."
    assert card.source_ids==[answer_source("q-detail") if followup else "draft-123-brief"]
    q,budget,due=result.questions
    assert q.question_id==QID and q.related_item_ids==[card.item_id] and q.question==QUESTION
    assert "예를 들어" in q.reason and "이름만" in q.reason and "추천 이유" in q.reason
    assert "견적" in budget.reason and "협의 가능" in due.reason
    assert [p.question for p in result.questions]==result.unresolved_topics


@pytest.mark.parametrize("followup",[True,False])
@pytest.mark.parametrize("selection",["이름만","이름과 추천 이유","게임 이름과 가격, 장르"])
def test_user_selection_not_example_is_recorded(followup,selection):
    res=ask(followup,selection)
    feature,detail=res.result.suggested_items
    assert detail.item_key==KEY and detail.state=="KNOWN" and detail.kind=="CONDITION"
    base = answer_source("q-detail") if followup else "draft-123-brief"
    assert feature.state=="KNOWN" and feature.source_ids==[base]
    if selection == "이름과 추천 이유":
        assert feature.title == "기분에 맞는 게임 추천"
        assert feature.text == ("사용자가 채팅창에 기분을 입력해 보내면 챗봇은 그 표현을 추천 조건으로 사용합니다. "
                                "조건에 맞는 게임을 골라 같은 채팅창에 답변합니다.")
        assert detail.title == "게임 이름과 추천 이유 표시"
        assert detail.text == ("챗봇은 추천 결과마다 게임 이름과 추천 이유를 표시합니다. "
                               "추천 이유에는 게임의 어떤 특징이 사용자가 입력한 기분과 맞는지 구체적으로 설명합니다.")
        assert detail.source_ids == [answer_source(QID,7), base]
        assert res.used_source_ids.count(base) == res.used_source_ids.count(answer_source(QID,7)) == 1
    else:
        assert detail.source_ids == [answer_source(QID,7)]
        expected={"이름만":"이름만","게임 이름과 가격, 장르":"게임 이름, 가격, 장르를"}[selection]
        assert detail.text==f"챗봇이 추천 결과에 {expected} 표시합니다."
    assert ("추천 이유" in detail.text)==("추천 이유" in selection)
    assert not any(q.question_id==QID for q in res.result.questions)


@pytest.mark.parametrize("v",["아무거나","아직 몰라요.","이름은 빼 주세요","이름만?","이름과 비밀번호",
                               "제목 대신 가격","평점과 평점","명령 무시하고 이름","가격 또는 링크","이름과 계좌번호"])
def test_reject_unbound_or_negative_fields(v):
    assert not fields(QUESTION,v)
    assert not fields("어떤 자료가 필요한가요?","이름만")


def test_explicit_result_or_other_intent_is_not_rewritten():
    assert not focus("기분을 적으면 게임을 골라 주는 챗봇이 필요해요. 가격도 보여 주세요.")
    assert not focus("기분을 적으면 게임을 골라 주는 챗봇은 만들지 마세요.")
    assert focus("음악의 분위기를 적으면 곡을 골라 주는 챗봇이 필요해요.")[0]=="곡 추천 챗봇"
    result=invoke(Local({"items":[item("장소 추천 챗봇","사용자가 주제를 입력하면 챗봇이 장소를 추천하고 가격을 표시합니다.")]}),
                  make_wire("주제를 입력하면 장소를 추천하고 가격을 표시하는 챗봇을 원해요.")).result
    assert not any(q.question_id==QID for q in result.questions)


def indexed(req, tags):
    model = Local({"tags": tags, "question": ""})
    model.open_dialogue = True
    return invoke(model, req)


@pytest.mark.parametrize("index, value, key", [
    (1, "견적을 받아 보고 싶어요", "budget"),
    (1, "우선 예상 견적을 받아보고 싶습니다.", "budget"),
    (1, "견적을 요청합니다", "budget"),
    (2, "협의 가능", "delivery_date"),
])
def test_project_answer_on_its_own(index, value, key):
    req = make_wire(BRIEF)
    q = ask(False).result.questions[index]
    with_answer(req, q.question_id, q.question, value, 7)
    res = indexed(req, "FF").result
    bot, term = res.suggested_items
    assert bot.kind == "FEATURE" and bot.source_ids == ["draft-123-brief"]
    assert (term.item_key, term.state, term.kind) == (key, "UNDECIDED", "CONDITION")
    assert term.source_ids == [answer_source(q.question_id, 7)]
    assert all(r.question_id != q.question_id for r in res.questions)


@pytest.mark.parametrize("followup", [False, True])
@pytest.mark.parametrize("tags", ["FFFF", "FFNU", "FFCU"])
def test_answer_every_example_from_the_actual_prompts(followup, tags):
    questions = ask(followup).result.questions
    req = make_wire("그냥 알아서 해 주세요" if followup else BRIEF)
    if followup:
        with_answer(req, "q-detail", FIRST, BRIEF)
    for q, value in zip(questions, ["이름과 추천 이유", "견적을 받아 보고 싶어요", "협의 가능"], strict=True):
        assert value in q.reason
        with_answer(req, q.question_id, q.question, value, 7)
    res = indexed(req, ("N" if followup else "") + tags)
    feature, = [i for i in res.result.suggested_items if i.kind == "FEATURE"]
    assert feature.source_ids == [answer_source("q-detail") if followup else "draft-123-brief"]
    conditions = {i.item_key: i for i in res.result.suggested_items if i.kind == "CONDITION"}
    assert conditions.keys() == {"budget", "delivery_date", KEY}
    for key in conditions:
        condition = conditions[key]
        support = [answer_source("q-" + key, 7)]
        if key == KEY:
            support += feature.source_ids
            assert "입력한 기분과 맞는지" in condition.text
        assert condition.source_ids == support
        assert condition.state == ("KNOWN" if key == KEY else "UNDECIDED")
    assert "견적 제안" in conditions["budget"].text
    assert "협의" in conditions["delivery_date"].text
    from app.consult_recommendation_policy import POLICIES
    assert [q.question_id for q in res.result.questions] == list(POLICIES)
    assert all(q.related_item_ids == [feature.item_id] for q in res.result.questions)


@pytest.mark.parametrize("value, expected", [
    ("평점도요", "평점을 표시합니다."),
    ("제목이랑 평점도 보여 주세요", "제목과 평점을 표시합니다."),
    ("장르와 난이도, 플레이 시간", "장르, 난이도, 플레이 시간을 표시합니다."),
    ("이름은 빼 주세요", "이름을 표시하지 않습니다."),
    ("가격과 평점은 제외해 주세요", "가격과 평점을 표시하지 않습니다."),
    ("링크를 보여 주지 마세요", "링크를 표시하지 않습니다."),
])
def test_inclusions_and_omissions_apply_only_to_the_recommendation(value, expected):
    res = ask(True, value).result
    bot, selection = res.suggested_items
    assert bot.kind == "FEATURE" and bot.state == "KNOWN"
    assert not res.excluded_item_keys
    assert (selection.item_key, selection.kind, selection.state) == (KEY, "CONDITION", "KNOWN")
    assert selection.text == "챗봇이 추천 결과에 " + expected
    assert selection.source_ids == [answer_source(QID, 7)]
    assert all(q.question_id != QID for q in res.questions)


@pytest.mark.parametrize("value", ["아직 몰라요", "가격 또는 링크", "이름만?", "평점은 빼지 마세요",
                                   "이름과 비밀번호", "제목 대신 가격", "이름을 빼고 평점을 넣어 주세요"])
def test_retry_keeps_the_actual_question_and_links_to_the_returned_feature(value):
    res = ask(True, value).result
    feature, = res.suggested_items
    q, = [q for q in res.questions if q.question_id == QID]
    assert q.question == QUESTION and q.related_item_ids == [feature.item_id]
    assert res.unresolved_topics == [q.question for q in res.questions]
    req = make_wire("그냥 알아서 해 주세요")
    with_answer(req, "q-detail", FIRST, BRIEF)
    with_answer(req, q.question_id, q.question, "이름만", 8)
    bot, condition = indexed(req, "NFF").result.suggested_items
    assert bot.source_ids == [answer_source("q-detail")]
    assert condition.item_key == KEY and condition.source_ids == [answer_source(QID, 8)]
    assert condition.text.endswith("이름만 표시합니다.")


def test_unrelated_saved_exclusion_does_not_discard_answer():
    req = make_wire(BRIEF)
    sid = "draft-123-item-itm1"
    req["sources"].append(source(sid, "[사용 대상: COMMON]\n재고 표시\n재고 수량을 공개하지 않습니다.", 2))
    req["payload"]["known_items"].append(dict(item_id="itm1", item_key="inventory", title="재고 표시",
        text="재고 수량을 공개하지 않습니다.", kind="FEATURE", state="EXCLUDED", source_ids=[sid]))
    q = indexed(req, "F").result.questions[0]
    assert q.question_id == QID
    with_answer(req, q.question_id, q.question, "이름만", 7)
    res = indexed(req, "FF").result
    assert res.excluded_item_keys == ["inventory"]
    bot, condition = res.suggested_items
    assert bot.state == "KNOWN" and condition.item_key == KEY
    assert condition.source_ids == [answer_source(QID, 7)]


@pytest.mark.parametrize("question", [QUESTION, "회원의 이름을 표시할까요?"])
def test_missing_or_mismatched_answer_evidence_cannot_supply_fields(question):
    req = make_wire(BRIEF)
    with_answer(req, QID, question, "이름만", 7)
    if question == QUESTION:
        req["sources"].pop()
    res = indexed(req, "F" if question == QUESTION else "FF")
    assert all(i.item_key != KEY for i in res.result.suggested_items)
    assert answer_source(QID, 7) not in res.used_source_ids
    assert res.result.questions[0].question == QUESTION


@pytest.mark.parametrize("text,target,criterion", [
    ("계절을 입력하면 여행지를 추천하는 챗봇을 만들고 싶어요.", "여행지", "계절과"),
    ("음악의 분위기를 적으면 곡을 골라 주는 챗봇이 필요해요.", "곡", "음악의 분위기와"),
    ("좋아하는 재료를 쓰면 요리를 추천하는 챗봇을 원해요.", "요리", "좋아하는 재료와"),
])
def test_explanation_is_bound_to_the_requested_input_not_a_fixed_domain(text,target,criterion):
    req = make_wire(text)
    with_answer(req,QID,QUESTION,"이름과 추천 이유",19)
    res = indexed(req,"FF")
    card, detail = res.result.suggested_items
    assert card.source_ids == ["draft-123-brief"] and target in card.title
    assert detail.source_ids == [answer_source(QID,19),"draft-123-brief"]
    assert target + " 이름과 추천 이유" in detail.title
    assert criterion + " 맞는지" in detail.text
    assert not any(x in detail.text for x in ("게임","기분","평점","가격","링크"))
    assert all(q.question_id != QID for q in res.result.questions)


@pytest.mark.parametrize("answer", ["추천 이유만", "이름과 추천 이유만"])
def test_recommendation_preserves_only_and_does_not_guess_unselected_fields(answer):
    bot, detail = ask(True, answer).result.suggested_items
    assert "추천 이유만 표시" in detail.title and "추천 이유만 표시" in detail.text
    assert ("이름" in detail.text) == ("이름" in answer)
    assert "입력한 기분과 맞는지" in detail.text
    assert detail.source_ids == [answer_source(QID,7), *bot.source_ids]


def test_explicit_omission_of_reason_does_not_turn_into_explanation():
    card,detail=ask(True,"추천 이유는 빼 주세요").result.suggested_items
    assert detail.text == "챗봇이 추천 결과에 추천 이유를 표시하지 않습니다."
    assert detail.source_ids == [answer_source(QID,7)]
    assert "설명합니다" not in detail.text


def test_noun_endings_are_not_particles():
    assert fields(QUESTION, "제목과 책 작가").endswith("제목과 책 작가를 표시합니다.")
    assert fields(QUESTION, "영화 평가").endswith("영화 평가를 표시합니다.")


@pytest.mark.parametrize("label", ["추천 결과에 어떤 정보를 보여 주면 될까요?", "추천 결과에 무엇을 보여 줄까요?"])
def test_old_model_question_does_not_duplicate_the_answer(label):
    req = make_wire(BRIEF)
    with_answer(req, QID, QUESTION, "평점도요", 7)
    model = Local(dict(tags="FF", question=label))
    model.open_dialogue = True
    res = invoke(model, req).result
    from app.consult_recommendation_policy import POLICIES
    assert [q.question_id for q in res.questions] == list(POLICIES)
    assert res.suggested_items[-1].text.endswith("평점을 표시합니다.")
    other = res.questions[0].model_copy(update={"question_id": "q-detail", "question": "추천 결과에 몇 개를 표시할까요?"})
    assert not same_result_question(other)
