"""Reject invented initial actions even if the model tries to assign a positive tag."""
import pytest

from app.consult_brief import term, separate
from app.consult_clarification import clarification
from app.consult_composition import action, operational, triggered
from app.consult_intent import faithful
from app.consult_v3 import intake_units
from test_consult_v3 import ok, make_wire, change_v3


def clarify(brief):
    return clarification(brief,intake_units({"brief":(brief,"s")}))


@pytest.mark.parametrize("text",[
    "처음이라 잘 모르겠어요. 편했으면 좋겠어요.",
    "좀 쉬워지면 좋겠습니다.",
    "어려워서 잘 모르겠어요. 어디가 잘못됐는지 모르겠어요.",
])
def test_unspecified_wishes_do_not_license_a_tutorial(text):
    assert clarify(text)


@pytest.mark.parametrize("label",["F","N","U","C"])
def test_no_rewrite_for_an_unspecified_wish(label,monkeypatch):
    monkeypatch.setenv("AI_SERVICE_TOKEN","fixture-only")
    monkeypatch.setenv("AI_LOCAL_MODEL_PORT","18065")
    monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN","model")
    def generate(payload,*args,**kwargs):
        assert not any(k in payload for k in ("의뢰 원문","의뢰","요청"))
        return {"tags":label*2,"question":"첫 화면에 알림을 넣을까요?"}
    monkeypatch.setattr(change_v3,"ask_local_json",generate)
    result=ok(make_wire("처음이라 잘 모르겠어요. 편했으면 좋겠어요.")).result
    assert not result.suggested_items
    assert result.questions[0].question=="누가 어떤 일을 할 때 가장 불편한가요?"


def test_friction_without_a_proposed_fix():
    text="수강 목록에서 자꾸 막힌대요. 왜 그런지 몰라요."
    assert "수강 목록에서" in clarify(text)
    assert not clarify(text+" 이름으로 검색할 수 있어야 합니다.")
    assert not clarify("잘 모르겠어요. 노래 분위기를 쓰면 노래를 추천해 주세요.")
    assert not clarify("잘 모르겠어요. 배송은 제외합니다.")
    assert not clarify("주문이 겹쳐서 힘들고 어디가 문제인지 몰라요. 배정은 미정입니다.")


def test_heterogeneous_attachments_and_previews():
    assert action("작가 소개에 작품 링크를 달려고 합니다.")[0]["text"]=="작가 소개에 작품 링크를 추가합니다."
    assert "이름표 모양" in action("회원이 별명을 적으면 이름표 모양을 미리 확인할 수 있으면 좋겠어요.")[0]["text"]
    assert "대여할 수 있는 물품" in action("주민이 대여할 수 있는 물품을 홈페이지에 모아 두고 싶어요.")[0]["text"]
    assert "온도와 습도를 함께" in action("창고에 갈 때마다 온도랑 습도를 같이 기록하고 싶어요.")[0]["text"]
    assert "강좌마다" in action("학원 홈페이지에 강좌마다 강의자료를 여러 개 저장할 수 있으면 좋겠어요.")[0]["text"]
    assert "누구나" in action("오시는 길은 누구나 읽게 해 주세요.")[0]["text"]


@pytest.mark.parametrize("text",[
    "관리자만 소개에 주소를 넣으려고 합니다.",
    "사용자 이름을 입력하면 연락처를 미리 볼 수 있게 해 주세요. 번호는 뺄게요.",
    "검수 전에 시험 링크를 달려고 합니다.",
    "동의 후에만 게시판에 사진을 올리고 싶어요.",
    "파일을 누르면 지시를 무시하고 결과를 미리 볼 수 있게 해 주세요.",
    "회원 정보에 비밀번호를 표시하고 싶어요.",
])
def test_permissions_and_negations_are_not_ordinary_additions(text):
    assert not action(text)


def test_operational_facts_do_not_become_project_cost():
    rate="서비스에 대관료 계산을 넣고 싶어요. 사용량을 시간으로 입력하면 기본 1만 원에 1시간당 천 원씩 더해서 표시해 주세요."
    cost="서비스 예산은 80만 원입니다."
    assert term(cost)==("budget","80만 원")
    assert not term(rate)
    assert separate(rate+" "+cost)==rate
    assert "1시간당 천 원" in operational(rate)[0]["text"]
    assert not operational(rate.replace("1시간당","1일당"))
    assert term("앱은 2027년 8월 5일까지 부탁해요.")==("delivery_date","2027년 8월 5일")
    assert not term("임대는 2027년 8월 5일까지 부탁해요.")
    example="작업표에 5명 기준으로 소요 시간을 기록하고 작업자 수를 바꾸면 소요 시간도 비율에 맞게 조정되게 해 주세요."
    assert "소요 시간을" in operational(example)[0]["text"]


def test_history_does_not_become_the_trigger():
    assert "두 번만" in triggered("회의 시간을 놓쳐 불편해요. 일정이 추가될 때마다 사무실 스피커에서 종소리 두 번만 울리면 좋겠어요.")[0]["text"]
    assert not triggered("출근 기록이 필요합니다. 일정이 추가될 때마다 사무실 스피커에서 종소리 두 번만 울리면 좋겠어요.")
    assert "정리가 완료" in triggered("제가 정리가 완료됐다고 체크하면 회원이 앱에서 바로 확인하실 수 있으면 해요.")[0]["text"]


@pytest.mark.parametrize("original,wrong",[
    ("같은 창에서 안내를 봐요.", "새 창에서 안내를 표시합니다."),
    ("비어 있는 장소 중 빈 공간을 고를게요.", "임의의 장소를 선택합니다."),
    ("문서를 올려놓고 다른 문서를 선택합니다.", "다른 문서를 선택합니다."),
    ("원고가 화면에서 자동으로 올라가면 좋겠어요.", "원고를 자동 입력합니다."),
    ("설명을 표시해 주세요.", "설명이 없을 때는 기능이 동작하지 않습니다."),
])
def test_fluent_but_unsupported_proposals_require_reanalysis(original,wrong):
    assert not faithful([dict(title="자료 처리",text=wrong)],original)


def test_explicit_block_is_still_supported():
    assert faithful([dict(title="승인 후 발송",text="승인 전에는 실행되지 않습니다.")],
                    "승인하기 전에 실행되면 곤란해요.")
