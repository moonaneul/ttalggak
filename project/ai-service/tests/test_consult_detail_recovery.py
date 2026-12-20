"""A poor brief rewrite must not erase a supported later decision."""
import pytest

from app.consult_answers import Reviewed
from app.consult_v3 import _preserve_detail
from test_consult_requirements import Local


def preserved(question, text, response, attempted=False, proof=True, prior_item=False):
    model = Local(response)
    model.open_dialogue = True
    ref = "answer:q-detail"
    replies = [dict(ref=ref,question_id="q-detail",question=question,text=text)]
    quotes = {ref: (text,"answer-91" if proof else None)}
    review = Reviewed()
    if prior_item:
        review.items.append("preserve")
    _preserve_detail(model,review,replies,quotes,123,{ref} if attempted else set())
    return review,model.inputs


QUESTION = "도착 소식을 문자와 이메일로 모두 보낼까요?"
ANSWER = "이메일은 됐고 문자만 보내면 돼요."


@pytest.mark.parametrize("rejected",[False,True])
def test_closed_decisions_are_atomic_on_the_indexed_path(rejected):
    votes = {"items":[dict(quote="이메일은 됐고",state="EXCLUDED"),
                     dict(quote="문자만 보내면 돼요.",state="AMBIGUOUS" if rejected else "KNOWN")]}
    review,inputs = preserved(QUESTION,ANSWER,votes)
    assert len(inputs)==1 and "answer:q-detail" in review.handled
    if rejected:
        assert not review.items and review.questions
    else:
        assert [i.state for i in review.items]==["EXCLUDED","KNOWN"]
        assert all(i.source_ids == ["answer-91"] for i in review.items)
        assert not review.questions


@pytest.mark.parametrize("opts",[{"attempted":True},{"proof":False},{"prior_item":True}])
def test_no_second_vote_or_unverified_decision(opts):
    review,inputs=preserved(QUESTION,ANSWER,{},**opts)
    assert not inputs and not review.handled
    assert review.items == (["preserve"] if opts.get("prior_item") else [])


@pytest.mark.parametrize("question,text",[
    ("얼마까지 개발에 쓸 수 있나요?", "한 120만 원이면 돼요. 넘으면 안 돼요."),
    ("어떤 동작을 원하시나요?", "안 해도 될 것 같아요."),
    (QUESTION, "이메일은 됐고 다른 건 잘 모르겠어요."),
])
def test_no_unrelated_or_incomplete_decisions(question,text):
    review,inputs=preserved(question,text,{})
    assert not inputs and not review.handled and not review.items
