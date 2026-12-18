"""Check the topic of each follow-up against the already requested operation."""
import pytest

from app.consult_language import clarify_detail, missing_detail
from test_consult_v3 import indexed_reply, make_wire, model, ok


@pytest.mark.parametrize("known,question", [
    ("검토자만 번역문을 수정할 수 있어야 합니다. 개발 예산은 90만원입니다.", "번역문을 수정할 수 있는 사람은 누구인가요?"),
    ("공지 사항은 담당자만 편집할 수 있습니다.", "수정 권한은 누구에게 주나요?"),
    ("관리자가 자료를 승인합니다.", "누가 자료를 승인해야 하나요?"),
    ("직원만 근무표를 등록할 수 있습니다.", "근무표를 누가 등록할까요?"),
    ("누구나 상품권 사용 내역을 조회합니다.", "상품권 사용 내역을 누구가 조회할 수 있나요?"),
    ("누구든 목록을 볼 수 있습니다.", "열람 권한은 누구에게 줄까요?"),
])
def test_do_not_reconfirm_actor_for_the_same_action(known, question):
    revised = clarify_detail(question, known)
    assert "누구" not in revised and "누가" not in revised and "권한" not in revised


@pytest.mark.parametrize("known,question", [
    ("검토자만 번역문을 수정할 수 있습니다.", "번역문은 누가 열람할 수 있나요?"),
    ("회원만 글을 조회할 수 있습니다.", "글을 수정할 권한은 누구에게 줄까요?"),
    ("누구나 일정을 확인할 수 있습니다.", "신청은 누가 승인하나요?"),
    ("관리자만 문의를 수정합니다.", "누가 공지를 수정하나요?"),
    ("담당자가 올린 서류를 수정합니다.", "서류를 수정할 수 있는 사람은 누구인가요?"),
    ("검토자는 번역문을 수정하지 않습니다.", "누가 번역문을 수정하나요?"),
    ("사용자가 파일을 등록합니다.", "기존 파일도 누가 등록할 수 있나요?"),
    ("승인 권한은 아직 정하지 않았습니다.", "누가 승인해야 하나요?"),
    ("누구나 상품권 사용 내역을 조회합니다.", "사용 내역은 누구에게 전송하나요?"),
])
def test_preserve_different_or_unresolved_permissions(known, question):
    assert clarify_detail(question, known) == question


def test_clean_unknown_actor_and_avoid_runtime_site_request():
    assert clarify_detail("누구가 사진을 올릴까요?", "사진을 올립니다.") == "누가 사진을 올릴까요?"
    question = clarify_detail("공실을 확인할 수 있는 사이트는 어디인가요?", "공실 목록을 표시합니다.")
    assert "어디" not in question and "사이트" not in question


def test_distinct_questions_for_one_or_two_requested_features():
    menu = "메뉴를 조회할 수 있어야 합니다."
    booking = "좌석을 예약할 수 있어야 합니다."
    labels = [missing_detail(text) for text in [menu, booking, menu + " " + booking]]
    assert len(set(labels)) == 3 and all(q.endswith("?") for q in labels)
    assert "메뉴" in labels[0] and "예약" not in labels[0]
    assert "예약" in labels[1] and "메뉴" not in labels[1]
    assert all(topic in labels[2] for topic in ("메뉴", "예약", "시간대"))
    assert "시간대" not in missing_detail(menu + " 예약 가능 시간대는 오후 3시부터 7시입니다.")


@pytest.mark.parametrize("known", [
    "물건 이름을 검색하면 해당 물건이 든 상자 번호와 위치를 표시합니다.",
    "이용자가 주문 번호를 검색하면, 해당 주문의 배송 상태를 보여 줍니다.",
    "작품 제목을 검색하면 전시 기간과 참여 작가를 확인할 수 있습니다.",
])
def test_keep_search_operand_and_named_output(known):
    assert not missing_detail(known)
    assert not clarify_detail("어떤 정보를 기준으로 검색할 수 있어야 하나요?", known)
    assert not clarify_detail("검색 결과에 어떤 정보를 표시할까요?", known)
    assert clarify_detail("검색은 누가 할 수 있나요?", known) == "검색은 누가 할 수 있나요?"


def test_object_to_be_found_does_not_identify_search_field():
    assert "기준" in missing_detail("대여 용품을 검색하면 용품의 상태를 표시합니다.")


@pytest.mark.parametrize("known,question", [
    ("고객이 신청서를 제출합니다.", "첨부 파일은 누가 제출하나요?"),
    ("관리자만 성적을 수정할 수 있어야 합니다.", "성적 수정 권한을 누가 부여할까요?"),
    ("로그인한 사람만 글을 조회합니다.", "글은 누가 삭제할 수 있나요?"),
    ("고객이 입력한 주소를 편집합니다.", "주소를 누가 편집할 수 있나요?"),
    ("회원만 자료를 조회합니다.", "자료를 내보낼 권한은 누구에게 줄까요?"),
    ("직원이 자료를 승인합니다.", "직원 중 누가 승인해야 하나요?"),
])
def test_other_principal_or_another_object_is_still_open(known, question):
    assert clarify_detail(question, known) == question


@pytest.mark.parametrize("brief,actor", [
    ("처음 참여하는 분들만 자꾸 헤매세요. 모임 홈페이지에 뭔가 있으면 좀 낫지 않을까 싶어요.", "처음 참여"),
    ("새로 오신 분들이 매번 헤매요. 사이트에 뭐라도 있으면 좋겠어요.", "새로 오신"),
])
def test_ask_which_step_before_choosing_a_solution(model, brief, actor):
    indexed_reply(model, "FF", "지도를 만들까요?")
    response = ok(make_wire(brief)).result
    assert response.suggested_items == []
    q = response.questions[0].question
    assert actor in q and "어느" in q and "지도" not in q and "가입" not in q


@pytest.mark.parametrize("brief,tags,goal,issue", [
    ("방 사진을 제 홈페이지에 올리고 싶은데요. 세로 사진이 자꾸 이상해요. 뭐부터 손을 봐야 할까요?", "FUN", "방 사진", "세로 사진"),
    ("제품 이미지를 사이트에 올리고 싶어요. 작은 이미지가 가끔 이상합니다.", "FF", "제품 이미지", "작은 이미지"),
])
def test_preserve_the_request_and_only_clarify_the_problem(model, brief, tags, goal, issue):
    indexed_reply(model, tags, "비율을 조정할까요?")
    response = ok(make_wire(brief)).result
    action, = response.suggested_items
    assert goal in action.text and "업로드" in action.text and action.state == "KNOWN"
    assert action.source_ids == ["draft-123-brief"] and action.title != action.text
    detail = response.questions[0].question
    assert issue in detail and "어떤" in detail and detail.endswith("?")
    assert not any(s in action.text + detail for s in ("회전", "비율", "잘림", "조정"))
