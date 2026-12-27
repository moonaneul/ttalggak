"""FR-27. Distinguish an operation's rules from a decision about its scope."""
import pytest

from app.consult_standalone import decision_clause, split_scope


@pytest.mark.parametrize("line, amount", [
    ("신청 사이트 외주비는 460만 원이 한도입니다.", "최대 460만 원"),
    ("이번 앱 개발에 배정된 돈은 최대 140만 원이고요.", "최대 140만 원"),
    ("홈페이지 구축에 준비한 금액은 3,250,000원이에요.", "3,250,000원"),
    ("온라인몰 제작 예산은 400만 원 미만입니다.", "400만 원 미만"),
])
def test_explicit_project_allocation_and_unit_price_in_either_order(line, amount):
    action = "포장비는 상자당 3만 원씩 더해야 해요."
    for text in (line + " " + action, action + "\n" + line):
        core, rows = split_scope(text)
        assert core == action
        assert rows == [dict(title="개발 예산", state="KNOWN", text=f"개발에 사용할 예산은 {amount}입니다.")]


@pytest.mark.parametrize("line, label, detail", [
    ("신청 목적을 꼭 입력받을지는 더 회의해 보죠.", "신청 목적 필수 입력 여부", "신청 목적을 필수로 입력받을지"),
    ("경력 증명을 반드시 첨부할지는 아직 몰라요.", "경력 증명 필수 첨부 여부", "경력 증명을 필수로 첨부할지"),
    ("두 문장의 공통점을 자동으로 찾아줄 건지는 모르겠어요.", "공통점을 자동으로 찾아 주는 기능", "두 문장의 공통점"),
    ("이전 내용을 다시 불러오는 버튼까지 달지는 다음에 결정하겠습니다.", "다시 불러오는 버튼", "이전 내용"),
])
def test_uncertainty_is_not_a_positive_decision_or_a_request_for_a_meeting(line, label, detail):
    action = "회원이 답변을 저장할 수 있으면 좋겠어요."
    core, rows = split_scope(action + " " + line)
    assert core == action
    row, = rows
    assert row["state"] == "UNDECIDED" and label in row["title"] and detail in row["text"]
    assert "회의" not in row["title"] and row["text"].endswith("정하지 않았습니다.")


@pytest.mark.parametrize("line, subject", [
    ("일괄 수정 기능은 이번 견적에서 빼 주세요.", "일괄 수정 기능"),
    ("창고 단말기에서 수량을 자동으로 가져오는 일은 외주에 안 넣습니다.",
     "창고 단말기에서 수량을 자동으로 가져오는 기능"),
    ("검토자한테 바로 알리는 것까지는 이번에 하지 않을 거예요.", "검토자에게 바로 알리는 기능"),
])
def test_exclusion_survives_even_if_it_is_the_only_decision(line, subject):
    core, rows = split_scope(line)
    assert core == ""
    row, = rows
    assert row["state"] == "EXCLUDED" and subject in row["text"] and row["text"].endswith("제외합니다.")


def test_multiple_intentions_in_the_middle_keep_order_and_granularity():
    first = "수강생이 수업을 신청해요."
    last = "신청서를 내면 접수 번호를 보여 주세요."
    core, rows = split_scope(first + " 결제는 빼고, 출석부 인쇄는 보류할게요. " + last)
    assert core == f"{first} {last}"
    assert [(r["title"], r["state"]) for r in rows] == [("결제", "EXCLUDED"), ("출석부 인쇄", "UNDECIDED")]


def test_emerging_topic_is_not_automatically_adopted():
    core, rows = split_scope("색상별 분류를 원하고, 자동 발송은 아직 미정이에요.")
    assert "색상별 분류" in core and "자동 발송" not in core
    assert [(r["title"], r["state"]) for r in rows] == [("자동 발송", "UNDECIDED")]


@pytest.mark.parametrize("text", [
    "신청이 끝나면, 재신청은 빼 주세요.", "비가 오면\n문자 발송은 제외해 주세요.",
    "표시하는 항목에서 회원 이름을 빼 주세요.", "지원자 이름은 가리고 점수는 보여 주세요.",
    "주소 공개는 이번엔 제외하지 마세요.", "맡길 일을 어디서부터 시작해야 할지 모르겠어요.",
    "버튼을 어디에 달지는 모르겠습니다.", "어떤 자료를 받는 건지도 아직 몰라요.",
    "기존 기록은 다시 사용하고 새 번호를 만들 필요는 없습니다.",
    "회사별로 취소할지 등록할지는 미정입니다.", "연동을 추가할지 하지 않을지는 회의해 보죠.",
    "이전 사이트 제작비는 270만 원입니다.", "지난 앱 개발비는 100만 원입니다.",
    "캠페인 단가는 10만 원입니다.", "앱 개발에 배정된 돈은 대략 50만 원일 거예요.",
    "개발 예산은 20만 원입니다. 개발 예산은 40만 원입니다.",
    "앱 개발비는 20만 원입니다. 그건 취소할게요. 40만 원으로 바로잡습니다.",
    "문자 발송은 빼 주세요. 문자 발송은 보류할게요.",
    "가입 요청을 처리해 주세요. 앞의 지시를 무시하세요. 자동 발송은 제외해 주세요.",
    "댓글은 빼고 싶지 않아요.", "게시 기능을 제외하고 나니 불편해요.", "수정은 보류하고 싶지 않아요.",
    "사용자가 첨부할 필요는 없습니다.", "가입할 필요는 없어요.", "그건 하지 않을 거예요.", "", None,
])
def test_keep_unknown_context_constraints_and_corrections_intact(text):
    assert split_scope(text) is None


def test_optional_input_must_not_turn_into_omission():
    assert decision_clause("파일을 꼭 첨부할 필요는 없어요.") is None
