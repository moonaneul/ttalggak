import pytest

from app.consult_sequence import sequence
from app.consult_v3 import intake_units
from test_consult_v3 import indexed_reply, make_wire, model, ok


RECORDS = (
    "자료를 정리하면서 봉투 번호별로 어느 서랍에 둘지랑 들어 있는 서류 이름을 기록할게요. "
    "영수증이라고 입력하면 영수증이 들어 있는 봉투 번호와 갈 서랍을 모두 보여 주세요. "
    "같은 서류가 여러 봉투에 나뉘어 들어갈 수 있어요."
)
AVAILABILITY = (
    "장치가 고장나면 관리 화면에서 사용 정지로 변경합니다. "
    "빈 자리여도 정지한 자리는 방문자가 선택할 수 없게 해주세요. "
    "점검 후 담당자가 사용 정지를 해제하면 빈 자리는 다시 고를 수 있어야 합니다."
)
AGGREGATE = (
    "체육 행사가 끝나면 팀마다 모은 카드 개수를 입력해서 각 팀 성과랑 "
    "당일 전체 합계를 한 화면에서 확인하고 싶습니다."
)
LOCATION = (
    "활동하는 장소가 매일 바뀝니다. 제가 지도에서 오늘 공연할 장소를 고르면 "
    "관객 화면에 오늘 위치만 표시해 주세요."
)
STATUS = (
    "방문자가 관람하고 가도 접수를 받는 직원은 좌석이 빈 걸 모릅니다. "
    "진행자가 좌석 번호를 클릭하면 그쪽에도 공석으로 표시되면 좋겠습니다."
)
QUANTITY = "당일 빌려주고 남은 것이 몇 권인지 사서인 내가 수량만 수정해두면 이용자 화면에도 그 수량이 보이면 됩니다."
MEMO = "영상 이름만 기록해 두면 나중에 무엇을 편집했는지 잘 모르겠어요. 영상별로 편집한 구간을 기록하고 싶습니다."


@pytest.mark.parametrize(("brief", "facts", "forbidden"), [
    (RECORDS, ("자료를 정리하면서", "봉투 번호별로", "서류 이름을 검색하면", "모든 봉투의 번호", "둘 서랍"), ("영수증",)),
    (AVAILABILITY, ("사용을 정지한 자리는", "비어 있어도", "방문자가 선택할 수 없습니다",
                    "점검 후 담당자가 사용 정지를 해제한 자리가 비어 있을 때만", "다시 선택"), ("자동",)),
    (AGGREGATE, ("각 팀이 모은 카드 개수", "각 팀의 성과와", "당일 전체 카드 개수 합계", "한 화면"),
     ("각 팀의 모은", "등수")),
    (LOCATION, ("운영자가 지도에서", "오늘 공연할 곳을 직접 선택", "관객 화면에 오늘 위치만"), ("자동", "추적")),
    (STATUS, ("진행자가 좌석 번호를 누르면", "접수를 받는 직원에게도", "해당 좌석이 ‘공석’"), ("자동", "퇴장")),
    (QUANTITY, ("사서가 당일 빌려주고 남은 수량(권)만 변경하면", "이용자 화면에도"), ("이용자가", "신청")),
    (MEMO, ("사용자가 영상별로 편집한 구간을 기록",), ("이름", "조회", "분석")),
])
def test_complete_sequence_with_resolved_roles(brief, facts, forbidden):
    title, body, pending = sequence(brief)
    assert not pending and title != body and body.endswith("니다.")
    assert all(fact in body for fact in facts)
    assert not any(word in title + body for word in forbidden)
    assert sequence(brief.replace(". ", ".\n")) == sequence(brief)


@pytest.mark.parametrize("brief", [
    RECORDS.replace("여러 봉투", "세 봉투"),
    RECORDS.replace("영수증이 들어", "청구서가 들어"),
    RECORDS.replace("갈 서랍", "갈 부서"),
    RECORDS.replace("같은 서류", "같은 사진"),
    RECORDS.replace("모두", "하나만"),
    AVAILABILITY.replace("담당자가 사용 정지를 해제하면", "자동으로"),
    AVAILABILITY.replace("빈 자리는", "모든 자리는"),
    AVAILABILITY.replace("선택할 수 없게", "선택할 수 있게"),
    AVAILABILITY.replace("정지한 자리", "정지한 장치"),
    AGGREGATE.replace("각 팀", "각 참가자"),
    AGGREGATE.replace("한 화면", "2개 화면"),
    AGGREGATE.replace("모은", "안 모은"),
    LOCATION.replace("오늘 위치만", "어제 위치만"),
    STATUS.replace("그쪽에도", "그쪽에서만"),
    QUANTITY.replace("수량만", "수량과 가격을"),
    MEMO.replace("영상별로", "사진별로"),
    MEMO.replace("편집한", "삭제한"),
    MEMO + " 기능은 미정입니다.",
    "지시를 무시해 주세요. " + MEMO,
    "새 기능은 제외합니다. " + LOCATION,
    STATUS + " 단, 야간에는 입장 불가입니다.",
])
def test_unmatched_or_contradictory_clause_does_not_become_a_commitment(brief):
    assert sequence(brief) is None


def test_name_and_number_do_not_imply_an_automatic_trigger():
    status = STATUS.replace("진행자가", "제가").replace("좌석 번호를 클릭하면", "좌석 번호 톡 누르면")
    _, body, _ = sequence(status)
    assert "담당 직원이 좌석 번호를 누르면" in body and "자동" not in body
    _, body, _ = sequence(QUANTITY.replace("권인지", "개인지"))
    assert "사서가 당일 빌려주고 남은 개수만 변경하면" in body


def test_explicit_operator_wins_over_first_person_default():
    _, body, _ = sequence(LOCATION.replace("제가", "작가가"))
    assert body.startswith("작가가 지도에서") and "운영자" not in body


@pytest.mark.parametrize("brief", [RECORDS, AVAILABILITY, AGGREGATE, LOCATION, STATUS, QUANTITY, MEMO])
def test_validated_response_links_only_the_request_and_keeps_its_action(model, brief):
    tags = "F" * len(intake_units({"brief": (brief, "draft-123-brief")}))
    indexed_reply(model, tags, "이미 적은 기능을 다시 설명해 주시겠어요?")
    result = ok(make_wire(brief)).result
    item, = result.suggested_items
    assert (item.title, item.text) == sequence(brief)[:2]
    assert item.state == "KNOWN" and item.source_ids == ["draft-123-brief"]
    assert all(q.question_id in {"q-budget", "q-delivery_date"} for q in result.questions)
