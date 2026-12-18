"""FR-27. Preserve the client's scope when only the goal or problem is known."""
import pytest

from app.consult_clarification import clarification
from app.consult_v3 import intake_units
from test_consult_v3 import make_wire, ok, indexed_reply, model


@pytest.mark.parametrize("brief,tags,words", [
    ("주말마다 처음 오신 분들이 이용 방법을 헷갈려 하셔서요. 사이트에서 어떻게 안내할지는 아직 얘기해 본 게 없어요.",
     "FF", ("처음", "안내", "방식")),
    ("제가 만든 지갑들 좀 예쁘게 보여 주려고요. 사진은 갖고 있거든요. 근데 어떤 식으로 보여 줘야 할지 통 감이 안 와요.",
     "FFF", ("어떤", "보여")),
    ("왜, 그거 있잖아요. 일일이 안 하고 한꺼번에 쫙 되는 거요. 그걸로 해 주세요.",
     "FFF", ("한꺼번에", "무엇", "어떻게")),
    ("사용자들이 입장 순서를 헷갈려 해요. 어떻게 설명할지 아직 모르겠어요.",
     "FF", ("안내", "방식")),
    ("공방 작품을 소개하려고요. 어떻게 보여 줄지는 아직 못 정했어요.",
     "FN", ("어떤", "보여")),
])
def test_defer_unselected_solution_even_with_assertive_model(model, brief, tags, words):
    indexed_reply(model, tags, "주말에만 이 기능을 이용하게 할까요?")
    result = ok(make_wire(brief)).result
    assert not result.suggested_items
    detail, = [q for q in result.questions if q.question_id not in {"q-budget", "q-delivery_date"}]
    assert detail.question.endswith("?") and all(s in detail.question for s in words)
    assert not detail.related_item_ids and "주말" not in detail.question


@pytest.mark.parametrize("brief", [
    "이용 방법을 헷갈려 해요. 어떻게 안내할지는 아직 모르겠어요. 운영자가 글을 저장할 수 있어야 합니다.",
    "어떻게 보여 줄지 아직 못 정했어요. 이름과 주소는 나란히 보여 주세요.",
    "사진을 한꺼번에 지우게 해 주세요.",
    "사람들이 장비를 헷갈려 해요. 사용법은 영상으로 안내할게요.",
    "처음에는 어떻게 보여 줄지 몰랐어요. 화면에는 이름만 나오게요.",
    "제 글을 모아서 한 화면에 보여 주려고요. 어떻게 보여 줄지 모르겠어요.",
    "이용 방법을 헷갈려 해서 주의사항은 꼭 넣어야 하는데 어떻게 안내할지 모르겠어요.",
    "처음 온 손님이 헷갈려 해요. 어떻게 안내할지 모르겠어요. 예산은 30만원이에요.",
])
def test_never_erase_committed_scope(brief):
    assert not clarification(brief, intake_units({"brief": (brief, "s")}))


@pytest.mark.parametrize("brief,words,forbidden", [
    ("제가 한 분장 사진을 보러 오신 분들이 자꾸 어디로 가냐고 물으세요. 저도 뭐가 불편한지는 잘 모르겠어요.",
     ("분장 사진", "어느", "안내"), ("지도", "화면", "길찾기")),
    ("수정할 곳을 매번 말로 설명하니까 서로 다른 장면을 보고 있더라고요. 어떻게 해야 덜 헷갈릴까요?",
     ("장면", "불편", "정보"), ("자막", "영상", "채팅")),
    ("저녁마다 새로 오시는 분들이 준비물을 많이 물어보세요. 사이트에 뭘 어떻게 알려 드려야 할지 아직 모르겠습니다.",
     ("처음", "준비물", "안내"), ("저녁", "목록")),
    ("손님들이 출입구를 찾으러 와서 헤매세요. 어떤 게 불편한지 저도 잘 모르겠어요.",
     ("출입구", "어느", "안내"), ("지도", "메뉴")),
    ("설명해도 서로 다른 표를 보고 있어요. 어떻게 해야 덜 헷갈릴까요?",
     ("표", "불편", "정보"), ("공유", "자동")),
    ("방문객들이 운영 시간을 매번 물어봐요. 어떻게 안내할지는 아직 못 정했어요.",
     ("운영 시간", "안내"), ("처음", "문자")),
    ("이용자들이 자주 보관 장소를 문의합니다. 어떤 방식으로 설명할지 아직 계획이 없어요.",
     ("보관 장소", "안내"), ("처음", "지도", "자주")),
    ("수강생들이 자꾸 사용 순서를 물어봅니다. 어떤 식으로 알려 줄지 아직 정하지 못했습니다.",
     ("사용 순서", "안내"), ("자꾸", "자동")),
])
@pytest.mark.parametrize("tag", ["F", "N"])
def test_ask_about_the_unresolved_process_without_deciding_the_solution(model, brief, words, forbidden, tag):
    indexed_reply(model, tag * 2, "새 기능을 추가할까요?")
    result = ok(make_wire(brief)).result
    assert result.suggested_items == []
    detail, = [q for q in result.questions if q.question_id not in {"q-budget", "q-delivery_date"}]
    assert detail.question.endswith("?") and all(s in detail.question for s in words)
    assert not any(s in detail.question for s in forbidden)
    assert detail.related_item_ids == [] and detail.question in result.unresolved_topics


@pytest.mark.parametrize("brief", [
    "손님들이 출입구를 찾으러 와서 헤매세요. 지도를 표시해 주세요.",
    "서로 다른 사진을 보고 있어요. 사진 아래에 번호를 붙여 주세요. 어떻게 해야 덜 헷갈릴까요?",
    "이용자가 준비물을 매번 물어봐요. 안내 문구는 관리자만 볼 수 있게 해 주세요. 어떻게 안내할지는 아직 모르겠어요.",
    "매번 참여자에게 사용 기한을 물어보세요. 어떻게 안내할지는 잘 모르겠어요.",
    "고객이 운영 시간을 매번 물어봐요. 운영 시간은 첫 화면에 항상 보여 주세요.",
])
def test_actual_request_wins_over_reports_of_difficulty(brief):
    assert not clarification(brief, intake_units({"brief": (brief, "s")}))
