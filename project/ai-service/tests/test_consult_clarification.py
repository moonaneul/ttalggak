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
