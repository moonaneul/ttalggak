"""A pending transport is not a decision about the whole notification."""
import pytest

from app.consult_delivery_choice import split_choice
from test_consult_requirements import Local, make_wire, with_answer, invoke, item
from test_consult_v3 import answer_source

BRIEF = "수리 신청을 받아요. 접수할 때 담당자에게 문자로 알려줄지 이메일로 알려줄지 아직 모르겠어요."


def call(value="",vote=None,source=BRIEF):
    req=make_wire(source)
    if value:
        _,choice=split_choice(source)
        with_answer(req,"q-"+choice.key,choice.question,value,run_id=7)
    model=Local({"items":[item("수리 신청 접수","수리 신청을 접수합니다.")]},vote)
    model.open_dialogue=True
    response=invoke(model,req)
    return response,model


def test_ask_about_delivery_not_inclusion():
    response,model=call()
    base,decision=response.result.suggested_items
    assert decision.state=="UNDECIDED" and decision.kind=="CONDITION"
    assert decision.title=="접수 안내 방식"
    assert base.title=="수리 신청 접수" and "담당자에게" in decision.text
    first=response.result.questions[0]
    assert first.question=="접수할 때 담당자에게 어떤 방식으로 알릴까요?"
    assert first.related_item_ids==[decision.item_id] and first.question_id=="q-"+decision.item_key
    assert all(s in first.reason for s in ("문자","이메일","미정"))
    assert len(model.inputs)==1


@pytest.mark.parametrize("text,channel",[("문자로요","문자"),("이메일","이메일"),("문자로 알려 주세요","문자")])
def test_selected_method_uses_exact_reply(text,channel):
    response,model=call(text,dict(channel=channel,quote=text))
    base,decision=response.result.suggested_items
    assert decision.state=="KNOWN" and channel+"로 알립니다." in decision.text
    assert decision.source_ids==["draft-123-brief",answer_source("q-"+decision.item_key,7)]
    assert base.source_ids==["draft-123-brief"] and len(model.inputs)==2
    assert not any(q.question_id=="q-"+decision.item_key for q in response.result.questions)


@pytest.mark.parametrize("text,vote",[("네",None),("둘 다요",None),("다른 건 몰라요",None),
    ("문자",dict(channel="이메일",quote="문자")),("이메일",dict(channel="이메일",quote="다른 응답"))])
def test_unsupported_choice_never_becomes_accepted(text,vote):
    r,_=call(text,vote)
    decision=r.result.suggested_items[-1]
    assert decision.state=="UNDECIDED" and decision.source_ids==["draft-123-brief"]
    assert r.result.questions[0].question_id=="q-"+decision.item_key


def test_explicit_hold_keeps_one_condition_without_repeating_the_question():
    r,_=call("미정")
    base,decision=r.result.suggested_items
    assert decision.state=="UNDECIDED" and len(decision.source_ids)==2
    assert not any(q.question_id=="q-"+decision.item_key for q in r.result.questions)


@pytest.mark.parametrize("text",[
    BRIEF.replace("이메일로","문자로"),BRIEF.replace("문자로","메일로"),
    BRIEF.replace("담당자에게","대신 담당자에게"),BRIEF.replace("알려줄지 아직 모르겠어요","알리지 마세요"),
    "기존 전화는 제외합니다. "+BRIEF,
])
def test_unrelated_and_contradictory_requests_do_not_match(text):
    assert split_choice(text)==(text,None)


def test_unresolved_answer_changes_one_feature_not_two():
    req=make_wire("예약 문자 발송 기능을 넣을지는 아직 미정입니다.")
    from app.consult_sentences import scope_key
    qid="q-"+scope_key("예약 문자 발송")
    with_answer(req,qid,"이번 범위에 ‘예약 문자 발송’ 기능을 포함할까요?","아직 모르겠어요",run_id=7)
    model=Local({"tags":"UU","question":""})
    model.open_dialogue=True
    response=invoke(model,req)
    only,=response.result.suggested_items
    assert only.state=="UNDECIDED" and only.title=="예약 문자 발송"
    assert only.source_ids==[answer_source(qid,7)]
    assert not any(q.question_id==qid for q in response.result.questions)
