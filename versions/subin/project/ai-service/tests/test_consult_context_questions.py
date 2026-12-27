"""FR-27. Ask about the client's decision, not the customer's runtime data."""
import pytest

from app.consult_clarification import clarification
from app.consult_language import clarify_detail, missing_detail, repeated_permission
from app.consult_v3 import intake_units
from test_consult_v3 import indexed_reply, make_wire, model, ok


@pytest.mark.parametrize("brief,words", [
    ("입장할 때 쓰는 비밀번호를 손님이 잊어버리는 경우가 많아서요. 홈페이지에서 이걸 어떻게 하면 좋을지 모르겠어요.",
     ("손님이", "비밀번호를 잊어버리면", "홈페이지", "안내")),
    ("방문객들이 접수증을 자주 잃어버리세요. 앱에서 어떻게 해결해야 할지 아직 못 정했어요.",
     ("방문객들이", "접수증을 잃어버리면", "앱", "확인")),
    ("작업 순서를 자꾸 헷갈리는 경우가 많아요. 어떻게 해야 할지 잘 모르겠습니다.",
     ("작업 순서를 헷갈리면", "안내")),
    ("손님들이 예약 번호를 자주 잊어버리세요. 어떻게 하면 좋을지 잘 모르겠어요.",
     ("손님들이", "예약 번호를", "잊어버리면")),
    ("다 읽은 책을 이웃에게 나눠 주고 싶거든요. 어디까지 사이트에서 처리할지 아직 감이 안 와요.",
     ("다 읽은 책을", "이웃에게 나눠 주는", "어디까지", "사이트")),
    ("재료를 동료들과 교환하고 싶어요. 앱에서 어느 단계까지 지원할지 모르겠어요.",
     ("재료를", "동료들과 교환하는", "어디까지", "앱")),
    ("주말마다 처음 오신 분들이 이용 방법을 헷갈려 하셔서요. 사이트에서 어떻게 안내할지는 아직 얘기해 본 게 없어요.",
     ("처음", "이용 방법을", "안내")),
    ("공방 작품을 소개하려고요. 어떻게 보여 줄지는 아직 못 정했어요.",
     ("작품을", "누구에게", "보여")),
])
@pytest.mark.parametrize("tags", ["FF", "NU"])
def test_anchor_the_question_to_the_reported_pain_before_deciding_a_solution(model, brief, words, tags):
    indexed_reply(model, tags, "문자 발송을 추가할까요?")
    result = ok(make_wire(brief)).result
    assert not result.suggested_items
    detail, = [q for q in result.questions if q.question_id not in {"q-budget", "q-delivery_date"}]
    assert detail.question.endswith("?") and len(detail.question) <= 52
    assert all(word in detail.question for word in words)
    assert not any(word in detail.question for word in ("발송", "문자", "재설정", "배송", "판매", "예약할"))
    assert not detail.related_item_ids and detail.question in result.unresolved_topics


@pytest.mark.parametrize("brief", [
    "입장 코드를 잊어버리는 경우가 많아요. 홈페이지에서 본인 인증을 해 주세요.",
    "티켓을 자주 잃어버리세요. 다시 받을 수 있는 화면이 필요해요. 어떻게 해야 할지 모르겠어요.",
    "책을 이웃에게 나누고 싶어요. 택배는 제외해 주세요. 어디까지 사이트에서 처리할지 모르겠어요.",
    "앱에서 도면을 공유하고 싶어요. 앱에서 어디까지 처리할지 모르겠어요.",
    "자료를 자동 발송하고 싶어요. 앱에서 어디까지 처리할지 아직 모르겠습니다.",
    "고객이 비밀번호를 잊어버리면 전화로 알려 주세요. 홈페이지에서 어떻게 할지 아직 모르겠어요.",
    "상담 기록을 남기고 싶어요. 어디까지 사이트에서 처리할지 모르겠어요.",
    "사진을 업로드하고 싶어요. 어디까지 사이트에서 처리할지 모르겠어요.",
    "작품을 온라인으로 교환하고 싶어요. 앱에서 어디까지 지원할지 모르겠어요.",
])
def test_open_question_does_not_erase_a_commitment(brief):
    assert not clarification(brief, intake_units({"brief": (brief, "s")}))


@pytest.mark.parametrize("known,question", [
    ("아직 등록하지 않은 사람도 강의 일정을 조회할 수 있어야 합니다.", "강의 일정을 볼 수 있는 권한을 누구에게 주시겠어요?"),
    ("회원 가입을 하지 않은 분들도 자료를 열람합니다.", "누가 자료를 조회하나요?"),
    ("신청한 사람만 신청을 취소할 수 있습니다.", "누가 취소할 수 있어야 하나요?"),
    ("예약자가 예약을 변경합니다.", "누가 변경할 수 있나요?"),
    ("신청자가 자료를 제출합니다.", "자료를 제출할 사람은 누구인가요?"),
])
def test_actor_qualification_or_prerequisite_does_not_hide_a_known_actor(known, question):
    assert repeated_permission(question, known)
    revised = clarify_detail(question, known)
    assert not any(term in revised for term in ("권한", "누가", "누구"))


@pytest.mark.parametrize("known,question", [
    ("미반납 회원만 따로 조회합니다.", "누가 조회할 수 있어야 하나요?"),
    ("등록하지 않은 사람도 일정을 조회할 수 있습니다.", "일정은 누가 변경할 수 있나요?"),
    ("회원이 올린 신청서를 승인합니다.", "신청서를 누가 승인할까요?"),
    ("예매 취소는 공연 시작 3시간 전까지만 허용합니다.", "누가 취소할 수 있어야 하나요?"),
    ("사진을 조회합니다.", "다른 사람의 사진도 누가 조회할 수 있나요?"),
])
def test_an_unknown_permission_is_still_open(known, question):
    assert not repeated_permission(question, known)
    assert clarify_detail(question, known) == question


def test_primary_action_for_a_known_cancellation_actor_does_not_repeat_the_actor(model):
    indexed_reply(model, "CC", "")
    result = ok(make_wire("공연 한 회당 관람객을 최대 40명까지만 받아요. "
                          "예매한 사람은 공연 시작 3시간 전까지 예매를 취소할 수 있습니다.")).result
    assert any("40명" in i.text for i in result.suggested_items)
    assert any("예매한 사람" in i.text and "3시간 전" in i.text for i in result.suggested_items)
    assert all("누가" not in q.question and "누구" not in q.question for q in result.questions)


@pytest.mark.parametrize("known,question", [
    ("작업자가 사진을 등록하고 손님은 사진을 조회할 수 있습니다.", "조회 결과에 어떤 정보를 표시할까요?"),
    ("사용자는 원본 영상을 열람합니다.", "어떤 항목을 표시해야 할까요?"),
    ("신청 상태를 확인합니다.", "어떤 정보를 보여 줄까요?"),
    ("재고가 없는 치즈는 상품 목록에 그대로 두고 품절이라고 표시합니다.", "치즈가 품절일 때 어떻게 표시하나요?"),
    ("비어 있는 칸은 ‘미입력’이라고 표시합니다.", "어떤 문구로 표시할까요?"),
    ("단원별 의상 대여일을 기록하고, 아직 돌려주지 않은 단원만 따로 조회합니다.", "단원별 의상 대여일을 어떻게 기록하나요?"),
    ("수강 신청할 때 필요한 장비가 있는지 없는지 고르게 합니다.", "수강 신청 시 필요한 장비는 무엇인가요?"),
    ("응모 시 재료 보유 여부를 선택합니다.", "무슨 재료가 필요한가요?"),
    ("수강생이 실험 준비물 목록을 한눈에 확인할 수 있어야 합니다.", "어떤 기능을 어떻게 사용하고 싶으세요?"),
])
def test_named_output_or_binary_choice_does_not_need_a_generic_prompt(known, question):
    assert not clarify_detail(question, known)
    assert not missing_detail(known)


@pytest.mark.parametrize("known,question", [
    ("작품 이미지를 조회합니다.", "이미지는 어떤 순서로 보여 줄까요?"),
    ("비어 있는 칸은 ‘미입력’이라고 표시합니다.", "표시할 문구의 색상은 무엇인가요?"),
    ("항목에 상태를 표시합니다.", "미완료일 때 어떻게 표시하나요?"),
    ("미납일 때 연체라고 표시합니다.", "완납일 때 어떻게 표시하나요?"),
    ("응모 시 재료 보유 여부를 선택합니다.", "재료가 없으면 어떤 안내를 표시할까요?"),
    ("사진을 등록합니다.", "사진과 함께 어떤 정보를 입력하면 좋을까요?"),
    ("회원별 등록일을 기록합니다.", "기록은 누가 수정할 수 있나요?"),
    ("사용자가 내역을 조회합니다.", "내역에 어떤 정보를 표시할까요?"),
])
def test_preserve_questions_about_distinct_missing_attributes(known, question):
    assert clarify_detail(question, known) == question


def test_a_photo_and_an_unresolved_record_do_not_share_the_same_output():
    known = "학생은 원본 사진을 조회합니다. 관리자는 활동 내역을 조회합니다."
    question = "활동 내역에 어떤 정보를 표시할까요?"
    assert clarify_detail(question, known) == question
    assert "내역" in missing_detail(known)


def test_long_noun_phrase_retains_a_complete_question():
    brief = "입장할 때 사용하는 개인확인용 비밀번호를 관람객들이 잊어버리는 경우가 많아요. 홈페이지에서 어떻게 하면 좋을지 모르겠어요."
    question = clarification(brief, intake_units({"brief": (brief, "s")}))
    assert "비밀번호를 잊어버리면" in question and len(question) <= 52 and question.endswith("필요할까요?")
