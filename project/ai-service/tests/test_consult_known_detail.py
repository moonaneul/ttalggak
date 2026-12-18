"""Do not treat an already supplied output field, unit or viewer as a gap."""
import pytest

from app.consult_language import clarify_detail, missing_detail
from test_consult_v3 import indexed_reply, make_wire, model, ok


@pytest.mark.parametrize("known,repeated", [
    ("한 사람당 증명서 파일은 최대 2개까지 받습니다.", "증명서는 한 사람당 몇 개까지 가능해요?"),
    ("응모자는 사진을 최대 세 장까지 올립니다.", "사진은 몇 장까지 올릴까요?"),
    ("한 건당 최대 10개를 받습니다.", "개수 제한이 있나요?"),
    ("로그인한 사람만 다음 모임 장소를 확인할 수 있어야 합니다.", "확인 권한은 누구에게 주나요?"),
    ("강사만 자료를 열람할 수 있습니다.", "누가 자료를 열람하나요?"),
    ("월별 출석률을 조회할 수 있어야 합니다.", "조회 결과에 어떤 정보를 표시할까요?"),
    ("품종별 출하량을 조회합니다.", "어떤 데이터를 보여 줄까요?"),
    ("시간별 가동률을 조회합니다.", "조회 결과에는 무엇을 표시하면 좋을까요?"),
])
def test_repeated_detail_is_not_requested(known, repeated):
    assert not clarify_detail(repeated, known)
    assert not missing_detail(known)


@pytest.mark.parametrize("known,unanswered", [
    ("인원은 최대 4명입니다.", "사진은 몇 장까지 받으면 될까요?"),
    ("사진을 최대 5장까지 올립니다.", "최소 몇 장이 필요한지 정해졌나요?"),
    ("사진을 최대 5장까지 올립니다.", "파일 크기 제한은 얼마인가요?"),
    ("회원이 문서를 올립니다.", "열람 권한은 누구에게 주나요?"),
    ("품종별 출하량을 조회합니다.", "출하량은 누가 확인할 수 있나요?"),
    ("주문 내역을 조회합니다.", "조회 결과에 어떤 정보를 표시할까요?"),
    ("차량을 조회합니다.", "조회 결과에 어떤 정보를 표시할까요?"),
])
def test_do_not_remove_distinct_details(known, unanswered):
    assert clarify_detail(unanswered, known) == unanswered


@pytest.mark.parametrize("brief,tags,word", [
    ("메뉴만 보여 주세요. 예약은 빼 주세요.", "FX", "메뉴"),
    ("예약만 받아요. 한 번에 최대 4명입니다.", "FC", "시간대"),
    ("메뉴도 보여 주고 예약도 받아요.", "F", "시간대"),
])
def test_incomplete_detail_falls_back_to_an_open_field(model, brief, tags, word):
    indexed_reply(model, tags, "")
    result = ok(make_wire(brief)).result
    assert any(q.question_id == "q-detail" and word in q.question for q in result.questions)
    assert all("몇 명" not in q.question for q in result.questions)
