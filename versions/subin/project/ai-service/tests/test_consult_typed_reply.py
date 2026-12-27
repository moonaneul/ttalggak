"""FR-27. Typed decisions still need exact evidence and an independent state vote."""
import pytest

from app.consult_reply_binding import bind
from app.consult_response_link import linked_decision
from test_reply_binding import Model


DECISIONS = [
    ("출고가 끝나면 담당자에게 메일을 보내나요?", "메일까지는 안 해도 될 것 같아요.",
     [("메일까지는 안 해도 될 것 같아요.", "EXCLUDED", ["출고가 끝나면", "담당자에게", "메일", "제외"])]),
    ("결과표에 영상을 첨부하는 기능을 추가할까요?", "좋습니다. 다만 필수는 아닙니다.",
     [("좋습니다. 다만 필수는 아닙니다.", "KNOWN", ["결과표에 영상", "선택 사항"])]),
    ("안내 문자는 누가 보내면 될까요?", "현장에 있는 총무가 직접 눌러요.",
     [("현장에 있는 총무가 직접 눌러요.", "KNOWN", ["현장에 있는 총무가", "직접 눌러", "안내 문자", "보냅니다"])]),
    ("수강 안내는 우편과 문자로 모두 보낼까요?", "문자는 됐고 우편만 보내면 됩니다.",
     [("문자는 됐고", "EXCLUDED", ["수강 안내", "문자로", "제외"]),
      ("우편만 보내면 됩니다.", "KNOWN", ["수강 안내", "우편으로만", "보냅니다"])]),
    ("배송 소식을 메일과 알림톡으로 모두 보낼까요?", "메일만 보내고 알림톡은 빼 주세요.",
     [("메일만 보내고", "KNOWN", ["배송 소식", "메일로만", "보냅니다"]),
      ("알림톡은 빼 주세요.", "EXCLUDED", ["배송 소식", "알림톡으로", "제외"])]),
    ("얼마까지 제작에 쓸 수 있나요?", "한 95만 원이면 됩니다. 넘으면 안 됩니다.",
     [("한 95만 원이면 됩니다. 넘으면 안 됩니다.", "KNOWN", ["개발 예산", "최대 95만 원"])]),
    ("담당자가 게시물을 삭제할 수 있어도 되나요?", "아니요. 가릴 수만 있게 해 주세요.",
     [("아니요.", "EXCLUDED", ["담당자", "게시물", "삭제", "제외"]),
      ("가릴 수만 있게 해 주세요.", "KNOWN", ["담당자", "게시물", "가릴 수만"])]),
]


@pytest.mark.parametrize("question, reply, rows", DECISIONS)
def test_whole_vote_and_order_are_required(question, reply, rows):
    votes = [dict(quote=q, state=s) for q, s, _ in rows]
    def run(alternative):
        model = Model(alternative[0] if len(rows) == 1 else dict(items=alternative))
        assert linked_decision(model, question, reply) is None
        assert model.calls == 0
        result = bind(model, question, reply)
        assert model.calls == 1
        return result
    cards = run(votes)
    assert len(cards) == len(rows)
    for (_, text, state, _), (_, expected, parts) in zip(cards, rows, strict=True):
        assert state == expected and all(p in text for p in parts)
        assert text.endswith("다.")
    for i in range(len(votes)):
        for changed in [dict(quote="다른 답변"), dict(state="AMBIGUOUS"), dict(state="UNDECIDED"),
                        dict(state="EXCLUDED" if votes[i]["state"] == "KNOWN" else "KNOWN"), dict(text="덧붙임")]:
            assert not run([*votes[:i], {**votes[i], **changed}, *votes[i+1:]])
    if len(rows) > 1:
        assert not run(votes[::-1])
        assert not run(votes[:1])


@pytest.mark.parametrize("question, answer", [
    ("출고가 끝나면 담당자에게 메일을 보내나요?", "문자까지는 안 해도 될 것 같아요."),
    ("수신자에게 메일을 보내지 않을까요?", "메일까지는 안 해도 될 것 같아요."),
    ("메일과 문자를 같이 보내나요?", "문자까지는 안 해도 될 것 같아요."),
    ("동영상을 첨부하는 기능을 추가할까요?", "좋습니다. 다만 필수인지 모르겠습니다."),
    ("안내 문자는 누가 보내면 될까요?", "자동으로 직접 눌러요."),
    ("안내 문자는 누가 보내면 될까요?", "담당자나 총무가 직접 눌러요."),
    ("안내 문자는 누가 보내면 될까요?", "아무도 직접 누르지 않아요."),
    ("배송 결과를 메일과 알림톡으로 모두 보낼까요?", "메일은 됐고 문자만 보내면 돼요."),
    ("배송 결과를 메일과 알림톡으로 모두 보낼까요?", "메일은 됐고 메일만 보내면 돼요."),
    ("얼마까지 구매에 쓸 수 있나요?", "한 95만 원이면 돼요. 넘으면 안 돼요."),
    ("얼마까지 개발에 쓸 수 있나요?", "한 95만 원이면 돼요. 넘을 수도 있습니다."),
    ("얼마까지 개발에 쓸 수 있나요?", "한 95만 원이면 돼요. 세금은 따로예요."),
    ("담당자가 게시물을 삭제할 수 있어도 되나요?", "아뇨. 관리자가 가릴 수만 있게 해 주세요."),
    ("담당자가 게시물을 삭제할 수 있어도 되나요?", "아뇨. 삭제할 수만 있게 해 주세요."),
    ("담당자가 게시물을 삭제할 수 있어도 되나요?", "아뇨. 가릴 수만 있게 할지는 미정입니다."),
])
def test_conflicting_and_unsupported_replies_are_not_closed_decisions(question, answer):
    from app.consult_explicit_decision import has_explicit_decision
    assert not has_explicit_decision(question.rstrip("?"), answer)
    for state in ("KNOWN", "EXCLUDED"):
        assert bind(Model(dict(quote=answer, state=state)), question, answer) == []


@pytest.mark.parametrize("question, reply, rows", DECISIONS)
@pytest.mark.parametrize("disagree", [False, True])
def test_reviewed_reply_keeps_its_own_source_and_never_retries_a_disagreement(question, reply, rows, disagree):
    from test_consult_requirements import Local, invoke, item, make_wire, with_answer
    from test_consult_v3 import answer_source

    req = make_wire("제품의 바코드를 입력하면 수리 이력을 보여 주세요.")
    with_answer(req, "q-detail", question, reply, run_id=9)
    votes = [dict(quote=phrase, state=state) for phrase, state, _ in rows]
    if disagree:
        votes[-1]["state"] = "AMBIGUOUS"
    initial = {"items": [item("바코드별 수리 이력 조회", "제품의 바코드를 입력하면 수리 이력을 표시합니다.")]}
    model = Local(initial, votes[0] if len(votes) == 1 else dict(items=votes))
    model.open_dialogue = True
    response = invoke(model, req)
    assert len(model.inputs) == 2
    assert model.inputs[1] == {"question": question, "answer": reply, "근거 구절": [v["quote"] for v in votes]}
    primary, *details = response.result.suggested_items
    assert primary.source_ids == ["draft-123-brief"] and primary.state == "KNOWN"
    proof = answer_source("q-detail", 9)
    if disagree:
        assert not details and proof not in response.used_source_ids
        assert any(q.question_id == "q-confirm-detail" for q in response.result.questions)
    else:
        assert [i.state for i in details] == [v["state"] for v in votes]
        assert all(i.source_ids == [proof] for i in details)
        assert proof in response.used_source_ids
        assert not any(q.question_id == "q-confirm-detail" for q in response.result.questions)
