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


# FR-27. A reply may qualify only one grounded question, never the entire brief.
@pytest.mark.parametrize(("question", "answer", "terms"), [
    ("휴대폰에서 번호를 누르면 바로 전화를 걸 수 있게 할까요?", "네, 바로 걸리게요.", ("번호를 누르면", "바로 전화")),
    ("제목을 선택하면 문서를 열 수 있게 할까요?", "네, 즉시 열리게요.", ("제목을 선택하면", "즉시", "문서")),
    ("미리 보기에서 글씨체도 바꿔 볼 수 있게 할까요?", "네, 두 가지 중에서요.", ("미리 보기에서", "글씨체", "두 가지", "선택")),
    ("설정에서 배경색을 선택할 수 있게 할까요?", "예, 세 종류 중에서요.", ("설정에서", "배경색", "세 종류", "선택")),
    ("이미 빌려준 공구는 목록에서 숨길까요?", "아뇨, 대여 중이라고만요.", ("공구는 목록에서 숨기지 않고", "대여 중", "표시")),
    ("마감한 행사는 화면에서 숨길까요?", "아니요, 마감이라고만요.", ("행사는 화면에서 숨기지 않고", "마감", "표시")),
    ("이 홈페이지 안에서 결제도 받으실 건가요?", "아뇨, 서점으로 연결만요.", ("홈페이지 안에서", "결제", "않고", "서점으로만 연결")),
    ("앱에서 신청도 받으실 건가요?", "아니요, 접수처로 연결만요.", ("앱에서", "신청", "않고", "접수처로만 연결")),
])
def test_verified_modified_replies(question, answer, terms):
    result = reply(question, answer)
    assert result and result.kind == "CONDITION" and result.state == "KNOWN"
    assert result.text.endswith(".") and all(t in result.text for t in terms)


@pytest.mark.parametrize("subject", ["이름 옆에 당일 참석 여부", "사진 밑에 촬영 날짜"])
def test_postponed_display_has_a_subject_without_confirming_it(subject):
    result = reply(subject + "도 표시할까요?", "그건 일단 보류요.")
    assert result and result.state == "UNDECIDED" and result.kind == "FEATURE"
    assert subject in result.text and "표시" in result.text and "정해지지" in result.text


@pytest.mark.parametrize(("question", "answer"), [
    ("이름을 누르면 문서를 열 수 있게 할까요?", "네, 바로 걸리게요."),
    ("이름과 연락처를 표시할까요?", "일단 보류요."),
    ("색상도 바꿔 볼 수 있게 할까요?", "네, 한 가지 중에서요."),
    ("색상도 바꿔 볼 수 있게 할까요?", "아뇨, 두 가지 중에서요."),
    ("글씨체도 바꿔 볼 수 있게 할까요?", "네, 두 개까지요."),
    ("기존 항목은 목록에서 지울까요?", "아뇨, 대여 중이라고만요."),
    ("화면에서 금액을 공개할까요?", "아뇨, 서점으로 연결만요."),
    ("알림을 숨기지 않을까요?", "아뇨, 필요 없다고만요."),
    ("양식을 제출하거나 저장할까요?", "그건 일단 보류요."),
])
def test_modified_response_is_not_an_unconditional_yes(question, answer):
    assert reply(question, answer) is None


@pytest.mark.parametrize(("subject", "action"), [
    ("남은 만큼만", "배정"), ("빈 좌석에", "할당"), ("신청 인원만큼", "배분"),
    ("전체 기간에", "적용"), ("하루 한 번으로", "제한"),
])
def test_assignment_and_limits_qualify_an_existing_operation(subject, action):
    q = f"신청이 완료되면 {subject} 자동으로 {action}할까요?"
    result = reply(q, "네, 그렇게요.")
    assert result.kind == "CONDITION" and result.state == "KNOWN"
    assert subject in result.text and action in result.text


@pytest.mark.parametrize("action", ["저장", "등록", "전송"])
def test_independent_operation_remains_a_feature(action):
    q = f"접수되면 신청서를 {action}할까요?"
    assert reply(q, "네", yes=True).kind == "FEATURE"
    assert reply(q, "아니요", no=True).state == "EXCLUDED"


def test_short_replies_need_the_original_operand_and_explicit_alternative():
    assert reply("그것을 숨길까요?", "아뇨, 대기 중이라고만요.") is None
    assert reply("색상을 바꿀 수 있게 할까요?", "네, 두 가지 중에서요. 다른 기능도 넣어 주세요.") is None
    assert reply("휴대폰에서 번호를 누르면 전화를 걸 수 있게 할까요?", "네", yes=True) is None
    q = "남은 수량보다 많이 신청하면 남은 만큼만 자동으로 배정할까요?"
    again = reply(q, "아뇨, 다시 고르게요.")
    assert "자동으로 배정하지 않고 다시 선택하도록 합니다." in again.text
    move = reply("마지막 장을 넘기면 자동으로 첫 장으로 돌아가게 할까요?", "그건 아직 생각 중이에요.")
    assert (move.kind, move.state) == ("FEATURE", "UNDECIDED")
