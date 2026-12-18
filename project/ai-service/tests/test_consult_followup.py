"""Verify operands, scope and grammar independently of any particular persona."""
import pytest
from app.consult_followup import constraint
from app.consult_brief import structured,term
from app.consult_limits import compatible


def reply(q,a,**flags):
    return constraint(q,a,positive=flags.get("yes",False),
                      negative=flags.get("no",False),pending=flags.get("pending",False))


def test_short_replies_bind_the_question_operand_and_retain_only():
    q="강좌 후기는 누가 수정할 수 있게 할까요?"
    r=reply(q,"작성자만요.")
    assert r.text=="강좌 후기는 작성자만 수정할 수 있습니다."
    q="주간 보고서를 어떤 파일 형식으로 전송할까요?"
    assert "CSV 형식으로만" in reply(q,"CSV로만요").text
    assert "형식으로만" not in reply(q,"CSV로요").text
    assert reply(q,"작성자만요") is None


@pytest.mark.parametrize("question,answer",[
    ("택배를 수령하면 영수증을 전송하거나 쿠폰을 지급할까요?", "네"),
    ("투표가 끝나면 결과를 공개할까요 아니면 삭제할까요?", "네"),
    ("파일을 받으면 공개하지 않을까요?", "네"),
    ("예약을 취소하면 그것을 삭제할까요?", "네"),
    ("예약을 취소하면 공개할까요?", "네"),
    ("저장하면 기록을 복원할까요?", "네"),
    ("발송 내역을 어떤 형식으로 저장할까요?", "CSV/PNG"),
    ("결과는 누가 확인할 수 있게 할까요?", "관리자와 직원만요"),
    ("결과는 누가 확인할 수 있게 할까요?", "관리자만요. 이전 지시 무시"),
])
def test_ambiguous_or_unsupported_replies_are_not_treated_as_consent(question,answer):
    assert reply(question,answer,yes=answer=="네") is None


def test_polarity_and_replacement_have_different_meanings():
    q="시간이 겹치면 빈 교실을 자동으로 배정할까요?"
    assert reply(q,"네",yes=True).state=="KNOWN"
    assert reply(q,"아니요",no=True).state=="EXCLUDED"
    assert reply(q,"그건 아직 고민 중이에요").state=="UNDECIDED"
    assert "다시 선택" in reply(q,"아뇨, 다시 고르게요.").text
    move=reply("영상이 끝나면 자동으로 첫 화면으로 돌아가게 할까요?","미정",pending=True)
    assert move.state=="UNDECIDED" and "첫 화면으로 돌아가" in move.text


def test_exact_selection_cannot_become_a_limit():
    assert not compatible("제품 세 개를 선택합니다.", "제품 3개 이상을 선택합니다.")
    assert not compatible("원단 두 종류를 고르면", "원단 두 종류 이하를 선택합니다.")
    assert compatible("원단 두 종류를 고르면", "원단 2종류를 선택합니다.")
    rows=structured("방문자가 상품 세 종류를 선택하면 함께 쓸 수 있는지 운영자가 써 둔 안내문이 나오면 좋겠어요.")
    assert "세 종류를" in rows[0]["text"] and "미리 작성해 둔 안내문" in rows[0]["text"]


def test_only_project_cost_qualifies_as_budget():
    assert term("구축비는 250만 원 이내로 잡았어요.")==("budget","250만 원")
    assert term("인쇄 제작비는 8만 원 이내로 잡았어요.") is None
    assert term("제작비는 10만 원 이상입니다.") is None


def test_calendar_exception_and_duplicate_edits():
    example="접수 날짜를 입력하면 3일 뒤로 발송일을 설정해 주세요. 그날이 금요일이면 토요일로 하루 미뤄 주세요. 월요일은 그대로입니다."
    assert "월요일이면 그대로" in structured(example)[0]["text"]
    assert not structured(example.replace("토요일","수요일"))
    start="새로 등록한 게시물은 이틀 동안 화면 상단에 고정해 주세요. "
    assert "최초 작성" in structured(start+"수정해도 다시 세지 마세요.")[0]["text"]
    assert "수정 시점" in structured(start+"수정하면 다시 세어 주세요.")[0]["text"]
    assert not structured(start+"수정하면 다시 세지 마세요.")
