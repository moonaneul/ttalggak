"""FR-27 상담 / 반영, 의뢰인이 구어체 초안을 검토하는 합성 회귀.

원문에서 근거를 찾을 수 있어야 하며, 미정·제외·필수는 구분한다.
종전 결과에는 막연한 고민이 기능이 되거나 미정과 제외가 합쳐지고
신청과 파일 출력이 사라지거나 완료일을 다시 묻는 문제가 있었다.
"""
import pytest

from app.consult_terms import classify, polish, split_decisions
from contracts.v3.adapters.models import Item


def rewrite(text, state="KNOWN", key="scope_test", kind="FEATURE"):
    source = Item(item_key=key, item_id="draft-1", text=text, title=text, kind=kind,
                  state=state, source_ids=["brief-1"])
    result = polish(source)
    assert result.model_copy(update={"text": text, "title": text}) == source
    assert source.text == text
    assert result.text.endswith(".") and result.title != result.text
    return result


@pytest.mark.parametrize("text", [
    "아직 뭐가 필요한지",
    "아직 뭐가 필요한지도 모르겠어요.",
    "어떤 기능이 필요한지 잘 모르겠습니다.",
    "일단 사람들이 덜 헤맸으면 좋겠는데요.",
    "처음에는 주소도 넣으려 했는데요.",
])
def test_generic_wishes_do_not_create_features(text):
    assert classify(text, "F") == "N"


def test_independent_predicates_and_source_alignment():
    source = "사진은 미정이고, 댓글은 이번엔 안 넣을게요. "
    left, right = split_decisions(source)
    assert left in source and right in source
    assert classify(left, "X") == "U" and classify(right, "U") == "X"
    assert rewrite(left, "UNDECIDED").title == "사진"
    assert rewrite(right, "EXCLUDED").title == "댓글"


@pytest.mark.parametrize("action", ["신청", "예약", "주문"])
def test_intended_intake_action_is_not_an_open_choice(action):
    text = f"홈페이지에서 단체 방문 {action}을 받으려고 해요."
    assert classify(text, "U") == "F"
    item = rewrite(text)
    assert item.title == f"단체 방문 {action} 접수"
    assert item.text == f"홈페이지에서 단체 방문 {action}을 받을 수 있어야 합니다."


def test_three_independent_decisions_and_pending_name():
    text = "신청은 필수이고 채팅 기능을 넣을지는 미정인데, 자동 발송은 안 넣겠습니다."
    mandatory, pending, excluded = split_decisions(text)
    assert [classify(t, "N") for t in (mandatory, pending, excluded)] == ["F", "U", "X"]
    assert "필수" in rewrite(mandatory).text
    assert rewrite(pending, "UNDECIDED").title == "채팅"
    assert rewrite(excluded, "EXCLUDED").title == "자동 발송"


def test_connective_with_change_of_scope():
    source = "게시 여부는 아직 고민 중인데, 문자로 통지를 받는 건 필요 없어요."
    left, right = split_decisions(source)
    assert left in source and right in source
    assert "게시 여부" in rewrite(left, "UNDECIDED").text
    denial = rewrite(right, "EXCLUDED")
    assert "문자" in denial.title and "통지" in denial.text and "제외" in denial.text
    assert "게시" not in denial.text


def test_mandatory_capabilities_have_a_subject_and_predicate():
    text = "견학을 원하는 학급이 시간을 골라 신청하는 게 필수예요."
    assert classify(text, "N") == "F"
    action = rewrite(text)
    assert "시간" in action.title and "신청" in action.title
    assert action.text == "견학을 원하는 학급이 시간을 선택해 신청할 수 있어야 합니다."
    action = rewrite("참가자가 의견을 남기는 건 꼭 필요해요.")
    assert action.text == "참가자가 의견을 남길 수 있어야 합니다."
    assert "의견" in action.title and "꼭" not in action.title


def test_explicit_correction_excludes_only_the_named_field():
    text = "아니, 주소는 빼고 이름이랑 연령만 엑셀로 뽑게 해 주세요."
    omit, export = split_decisions(text)
    assert omit in text and export in text
    assert classify(omit, "F") == "X" and classify(export, "X") == "F"
    assert rewrite(omit, "EXCLUDED").title == "주소"
    item = rewrite(export)
    assert "주소" not in item.text and "이름과 연령만" in item.text
    assert "엑셀" in item.title and "내보낼 수" in item.text


def test_request_with_amount_and_due_date():
    search = "활동 지역으로 강사를 찾는 기능이요."
    assert classify(search, "N") == "F"
    assert rewrite(search).text == "활동 지역으로 강사를 검색할 수 있어야 합니다."
    text = "예산은 1,200,000원이고 2028년 8월 12일까지 부탁해요."
    amount, deadline = split_decisions(text)
    assert amount in text and deadline in text
    price = rewrite(amount, key="budget", kind="CONDITION")
    due = rewrite(deadline, key="delivery_date", kind="CONDITION")
    assert "1,200,000원" in price.text and "2028" not in price.text
    assert "2028년 8월 12일" in due.text and "원" not in due.text


@pytest.mark.parametrize("text", [
    "신청자는 이름, 전화번호를 입력하고 날짜를 골라 신청합니다.",
    "금액이 20만 원이고 30만 원인 상품을 비교합니다.",
    "비밀번호를 안 넣어도 신청할 수 있어야 합니다.",
    "예산은 50만 원이고 추가로 10만 원까지 가능합니다.",
    "공개 여부는 미정이고 아직 확정하지 않았어요.",
])
def test_preserve_lists_rules_and_qualifiers(text):
    assert split_decisions(text) == [text]
    assert classify(text, "C") != "X"


def test_input_with_omitted_particle_and_scope_reversal():
    assert split_decisions("가입은 미정인데, 간편 결제 안 넣을게요.") == [
        "가입은 미정인데", "간편 결제 안 넣을게요."]
    assert classify("간편 결제 안 넣을게요.", "F") == "X"
    assert rewrite("간편 결제 안 넣을게요.", "EXCLUDED").title == "간편 결제"
    assert classify("간편 결제는 넣을지 아직 고민 중입니다.", "U") == "U"
    assert classify("비밀번호를 안 넣어도 신청할 수 있어야 해요.", "C") == "C"


def test_reverse_order_and_operating_dates():
    text = "완료일은 2028-10-02이고 개발비는 120만 원입니다."
    due, budget = split_decisions(text)
    assert "2028-10-02" in due and "120만 원" not in due
    assert "120만 원" in budget and "2028-10-02" not in budget
    other = "예산은 120만 원이고 2028년 10월 2일까지 회원 가입을 받습니다."
    assert split_decisions(other) == [other]


def test_does_not_rewrite_a_saved_title_or_a_long_source():
    item = Item(item_id="old1", item_key="prior", kind="FEATURE", state="KNOWN",
                title="원래 이름", text="신청을 받으려고 해요.", source_ids=["draft-3"])
    assert polish(item) is item
    long_text = ("추가 의견, " * 80) + "주문은 미정인데 결제는 제외합니다."
    assert split_decisions(long_text) == [long_text]
    long_item = item.model_copy(update={"item_key": "scope_backlog", "text": long_text})
    assert polish(long_item) is long_item
