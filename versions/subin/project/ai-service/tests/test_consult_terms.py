"""FR-27 상담 / 반영, 의뢰인이 구어체 초안을 검토하는 합성 회귀.

원문에서 근거를 찾을 수 있어야 하며, 미정·제외·필수는 구분한다.
종전 결과에는 막연한 고민이 기능이 되거나 미정과 제외가 합쳐지고
신청과 파일 출력이 사라지거나 완료일을 다시 묻는 문제가 있었다.
"""
import pytest

from app.consult_terms import classify, decision_clauses, is_context, polish, split_decisions
from contracts.v3.adapters.models import Item


def rewrite(text, state="KNOWN", key="scope_test", kind="FEATURE", *, evidence=""):
    source = Item(item_key=key, item_id="draft-1", text=text, title=text, kind=kind,
                  state=state, source_ids=["brief-1"])
    result = polish(source, evidence)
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


# FR-27. A clerk reviewing a draft must not lose fields in a list or turn
# a rejected alternative, an illustration or a prior problem into a feature.
def test_noun_coordination_keeps_one_predicate_and_exact_evidence():
    text = "지난달 예약에서 이름하고  연락처만 새 신청서로 복사해 주세요."
    assert decision_clauses(text) == [text]
    item = rewrite(text)
    assert "이름과 연락처" in item.title and "복사" in item.title
    assert item.text == "지난달 예약에서 이름과 연락처만 새 신청서로 복사합니다."
    assert "이름합니다" not in item.text


def test_real_predicates_and_different_scope_stay_separate():
    text = "회원이 일정을 등록하고 담당자가 내역을 조회하고 싶습니다."
    assert decision_clauses(text) == ["회원이 일정을 등록하고", "담당자가 내역을 조회하고 싶습니다."]
    text = "이름하고 주소를 복사하는 건 필수이고 결제는 안 넣을게요."
    parts = decision_clauses(text)
    assert [classify(t, "X") for t in parts] == ["F", "X"]
    assert "이름" in parts[0] and "주소" in parts[0]


@pytest.mark.parametrize("text", [
    "열 명까지 할인할까 했는데, 아니요.",
    "처음 열면 뭐가 어디 있는지 못 찾겠어요.",
    "얼마나 상세히 적어야 할지는 저도 모르겠네요.",
    "누가 처음 들어온 건지 잘 모르겠더라고요.",
    "일일이 안 하고 한꺼번에 되는 거요.",
    "그걸로 해 주세요.",
    "오후 3시부터 저녁 7시면 4시간이잖아요.",
    "예를 들면 두 명이 오면 한 명이 부족하다고 보여 주는 식이에요.",
])
def test_explanation_is_not_an_independent_decision(text):
    assert is_context(text)
    assert classify(text, "C") == "N"


@pytest.mark.parametrize("text", [
    "하루 최대 4시간까지만 예약할 수 있어야 합니다.",
    "신청 결과를 공개할지는 아직 미정입니다.",
    "날짜와 메모를 입력하는 기능은 반드시 필요합니다.",
    "이미지가 보이면 안 됩니다.",
    "하루에 3시간씩 조회할 수 있도록 해 주세요.",
])
def test_fixed_rule_or_choice_is_not_an_example(text):
    assert not is_context(text)


@pytest.mark.parametrize(("text", "required"), [
    ("분기마다 담당자 명단을 만들 수 있게 해 주세요.", "담당자 명단을 만들 수 있어야 합니다."),
    ("교실마다 상태 사진을 두 장 남길 수 있어야 해요.", "사진을 두 장 남길 수 있어야 합니다."),
    ("자료함에서 보고서를 받고 싶어요.", "보고서를 받을 수 있어야 합니다."),
    ("방문 이력은 꼭 남겨야 해요.", "이력은 꼭 남겨야 합니다."),
    ("매주 교육 과정에 투표할 수 있게 해 주세요.", "교육 과정에 투표할 수 있어야 합니다."),
])
def test_ability_and_obligation_beat_an_uncertain_guess(text, required):
    assert classify(text, "U") == "F"
    assert required in rewrite(text).text


def test_a_forbidden_outcome_is_a_rule_not_an_exclusion():
    text = "목록을 열자마자 조회수가 늘어나면 곤란해요."
    assert classify(text, "X") == "C"
    rendered = rewrite(text, kind="CONDITION")
    assert rendered.text.endswith("늘어나면 안 됩니다.")
    assert "제외" not in rendered.text
    waiver = "시간을 안 적어도 제출은 꼭 돼야 하고요."
    assert classify(waiver, "X") == "C"
    assert rewrite(waiver, kind="CONDITION").text == "시간을 안 적어도 제출은 꼭 가능해야 합니다."
    assert classify("추가 설명은 안 넣을게요.", "F") == "X"


def test_role_lists_do_not_lose_only_or_the_timing_of_access():
    limited = "고객 정보는 담당자랑 팀장만 미리 조회할 수 있고요."
    allowed = "팀장이 검토하고 나서야 다른 부서에도 보여야 해요."
    assert [classify(s, "U") for s in (limited, allowed)] == ["C", "C"]
    assert rewrite(limited, kind="CONDITION").text == "고객 정보는 담당자와 팀장만 미리 조회할 수 있습니다."
    assert rewrite(allowed, kind="CONDITION").text == "팀장이 검토한 후에만 다른 부서에도 보여야 합니다."


def test_display_fields_keep_view_and_visible_subset_separate():
    public = "방문 목록을 대기실에 띄울 건데 이름이랑 접수 번호만 보여 주세요."
    private = "내부 화면에서는 본명 전체가 보여야 합니다."
    assert "이름과 접수 번호만" in rewrite(public).text
    assert "대기실" in rewrite(public).text and "본명" not in rewrite(public).text
    assert "내부 화면" in rewrite(private).text and "본명 전체" in rewrite(private).text


def test_a_list_and_a_button_do_not_grant_automatic_submission():
    text = "기존 명단에서 이름하고 학년하고 반만 새 명단으로 복사해 주세요."
    assert decision_clauses(text) == [text]
    assert "이름과 학년과 반만" in rewrite(text).text
    gate = "참가자가 신청을 눌러야 제출되게요."
    assert classify(gate, "U") == "C"
    assert rewrite(gate, kind="CONDITION").text == "참가자가 신청을 눌러야 제출됩니다."


def test_removing_disfluency_preserves_resume_and_undo():
    resume = "신고서를 다시 열면 전에 적던 곳에서 이어서 쓸 수 있게 해 주세요."
    assert rewrite(resume).title == "신고서 이어서 작성"
    assert "다시 열면" in rewrite(resume).text
    undo = "수정한 문장만 노란색으로 표시하고 최근 수정은 한 번 되돌릴 수 있게 해 주세요."
    assert "한 번 되돌릴 수" in rewrite(undo).text
    assert "노란색으로 표시" in rewrite(undo).text


@pytest.mark.parametrize("text", ["대출 연장은 보류입니다.", "대출 연장은 좀 더 생각해 볼게요."])
def test_explicit_pending_topic_is_not_background_or_a_commitment(text):
    assert classify(text, "F") == "U"
    assert rewrite(text, "UNDECIDED").title == "대출 연장"


@pytest.mark.parametrize("waiver", ["첨부를 안 해도", "파일을 고르지 않아도", "정보를 입력하지 않아도"])
def test_optional_prerequisite_does_not_reverse_the_required_outcome(waiver):
    text = f"{waiver} 신청은 꼭 가능해야 해요."
    assert classify(text, "X") == "C"
    assert rewrite(text, kind="CONDITION").text == f"{waiver} 신청은 꼭 가능해야 합니다."


def test_non_specific_deferral_and_retracted_limit_are_not_decisions():
    assert is_context("그건 더 생각해 볼게요.")
    assert is_context("최대 열 팀까지 받을까 했는데, 아니요.")


# FR-27. Keep the initial action even when a follow-up about a separate
# decision has a different tag. Do not infer a time, a writer or permissions.
@pytest.mark.parametrize("tag", list("FCXUN"))
def test_saved_work_and_publishing_are_separate(tag):
    text = "교육 안내문을 미리 써서 보관하고 싶어요."
    assert classify(text, tag) == "F"
    item = rewrite(text)
    assert item.title == "교육 안내문 작성 및 보관"
    assert item.text == "교육 안내문을 미리 작성해 보관할 수 있어야 합니다."
    assert "게시" not in item.text


def test_collection_keeps_owner_and_destination_without_an_invented_sort_order():
    text = "제가 다녀온 여행들 기록을 제 홈페이지에 모으고 싶어요."
    assert classify(text, "U") == "F"
    item = rewrite(text)
    assert "여행 기록" in item.title and "홈페이지에 모을 수" in item.text
    assert "다녀온" in item.text and "순서" not in item.text


@pytest.mark.parametrize("medium", ["사이트", "홈페이지", "게시판"])
def test_repeated_upload_is_a_user_action_not_an_undecided_site(medium):
    text = f"제 그림을 한 장씩 올릴 {medium}{'이' if medium=='게시판' else '가'} 필요해요."
    assert classify(text, "U") == "F"
    item = rewrite(text)
    assert "그림" in item.title and "한 장씩" in item.text and medium in item.text
    assert "올릴 수 있어야 합니다." in item.text and "사이트 기능" not in item.text


def test_photo_submission_remains_available_without_imposing_a_requirement():
    text = "방문객이 불편한 곳을 사진으로 찍어서 웹에 개선 의견을 남길 수 있으면 합니다."
    assert classify(text, "X") == "F"
    item = rewrite(text)
    assert all(s in item.text for s in ["방문객", "불편한 곳", "개선 의견", "사진", "웹", "첨부할 수"])
    assert "필수" not in item.text and "반드시" not in item.text


def test_deferred_addition_does_not_displace_a_concrete_view():
    context = "조용히 책을 읽기 좋은 장소를 아는 분들이 좀 있거든요."
    view = "그런 장소를 새로 온 분들도 온라인에서 볼 수 있으면 좋겠어요."
    option = "평점까지 있어야 할지는 모르겠고요."
    brief = " ".join([context, view, option])
    assert [classify(s, "F") for s in (context, view, option)] == ["N", "F", "U"]
    assert classify(view, "N") == "F"
    item = rewrite(view, evidence=brief)
    assert "조용히 책을 읽기 좋은 장소" in item.text
    assert "새로 온 분들도" in item.text and "온라인" in item.text
    assert "입력" not in item.text and "작성" not in item.text
    choice = rewrite(option, "UNDECIDED", evidence=brief)
    assert choice.title == "평점" and "정해지지" in choice.text


@pytest.mark.parametrize("text", [
    "교육 안내문은 보관하지 않을래요.", "낙서를 한 장씩 올릴지는 잘 모르겠어요.",
    "공개 자료를 모으고 싶지 않아요.", "기록을 모으려 했는데 그건 취소할게요.",
])
def test_nonaffirmative_statements_are_not_new_capabilities(text):
    assert classify(text, "U") != "F"


@pytest.mark.parametrize(("text", "expected"), [
    ("안내문을 보관하고 싶은데, 댓글까지 있어야 할지는 모르겠어요.", ["F", "U"]),
    ("댓글이 필요할지는 모르겠고 안내문을 보관하고 싶어요.", ["U", "F"]),
])
def test_joined_positive_and_pending_clauses_keep_their_decisions(text, expected):
    parts = decision_clauses(text)
    assert [classify(s, "X") for s in parts] == expected
    assert all(s in text for s in parts)
    assert rewrite(parts[expected.index("U")], "UNDECIDED").title == "댓글"
    assert rewrite(parts[expected.index("F")]).title == "안내문 보관"


def test_no_antecedent_is_invented_for_a_different_or_distant_noun():
    text = "그런 자료를 방문객도 웹에서 볼 수 있으면 좋겠어요."
    original = Item(item_id="1", item_key="scope_verify", title=text, text=text, state="KNOWN",
                    kind="FEATURE", source_ids=["brief"])
    for prior in ["노래를 아는 사람이 있어요.", "참고 자료를 아는 사람이 있어요. 잠깐만요."]:
        assert polish(original, prior + " " + text) is original


def test_ownership_rewording_does_not_corrupt_a_word_ending_in_je():
    item = rewrite("영수증을 결제 직후 보관하고 싶어요.")
    assert item.text == "영수증을 결제 직후 보관할 수 있어야 합니다."


# FR-27. The client's original action must survive any inferred label from
# the next exchange. Decisions about removal, limits and formats come later.
@pytest.mark.parametrize("tag", list("FCXUN"))
@pytest.mark.parametrize(("brief", "facts"), [
    ("찾아볼 자료를 팀원끼리 한 목록에 담고 싶어요.", ("자료", "팀원끼리", "한 목록에 담을 수")),
    ("배포할 수량을 올려 두고 참여자가 몇 권 받을지 적어 신청하는 페이지예요.",
     ("배포할 수량", "게시", "참여자", "몇 권 받을지", "입력해 신청")),
    ("제 삽화를 한 장씩 넘겨 보는 웹페이지를 만들려고 해요.", ("삽화", "한 장씩", "넘겨 볼 수", "웹페이지")),
    ("사이트에서 만든 출석부를 파일로 저장하려고 합니다.", ("사이트에서 만든", "출석부", "파일로 저장")),
    ("회사가 공지를 게시하고 직원들이 소속을 입력해 등록하는 사이트입니다.", ("회사", "공지", "게시", "직원들", "소속", "등록")),
])
def test_initial_request_is_not_the_followup_decision(brief, facts, tag):
    assert classify(brief, tag) == "F"
    result = rewrite(brief)
    assert all(fact in result.text for fact in facts)
    assert all(token not in result.text for token in ("삭제", "자동", "PDF", "제외"))
    assert "싶어" not in result.title and "려고" not in result.title


@pytest.mark.parametrize("brief", [
    "안내문을 목록에 담을지 아직 모르겠어요.",
    "정원은 올리지 않고 참가 신청을 받는 페이지예요.",
    "작품을 넘겨 보는 기능은 이번에 안 넣을게요.",
    "서류를 파일로 저장하려고 했는데, 아니요.",
])
def test_mixed_negative_is_not_a_confirmed_positive(brief):
    assert classify(brief, "U") != "F"


def test_lookup_can_be_required_without_accepting_applications():
    manage = "참여하는 업체를 제가 명단에 넣고 뺄 수 있게 해 주세요."
    query = "사용자가 업체명을 치면 참여가 가능한지 알려 주세요."
    omit = "지금은 정보만 안내할 거라 방문 예약은 안 받습니다."
    assert [classify(s, "U") for s in [manage, query, omit]] == ["F", "F", "X"]
    assert "업체를 추가하거나 삭제" in rewrite(manage).text
    assert "참여 가능 여부" in rewrite(query).text
    assert rewrite(omit, "EXCLUDED").title == "방문 예약"


@pytest.mark.parametrize("text", ["주말에는 방문 예약을 안 받습니다.", "배송비는 받지 않습니다.", "비회원에게 주문을 안 받아요."])
def test_conditional_refusal_does_not_exclude_the_entire_feature(text):
    assert classify(text, "X") == "C"
    assert "받지 않습니다." in rewrite(text, kind="CONDITION").text
