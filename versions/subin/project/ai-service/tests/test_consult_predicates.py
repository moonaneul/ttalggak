"""Keep a change of one fact local to its action when rewriting a draft."""
import pytest
from app.consult_predicates import constrain, final_unit
from app.consult_requirements import grounded
from app.consult_limits import compatible
from test_consult_requirements import Local, invoke, item
from test_consult_v3 import make_wire


@pytest.mark.parametrize("limit",["다섯","여섯","7"])
def test_owner_and_context_survive_paraphrasing(limit):
    src=f"공모전에 낼 시안을 받는데, 기관당 {limit} 개를 넘겨 제출하지 못하도록 해 주세요."
    model=Local({"items":[item("공모전 시안 제출 제한","시안의 수를 제한합니다.")]})
    cards=invoke(model,make_wire(src)).result.suggested_items
    card,=cards
    assert all(t in card.text for t in ["공모전","시안","기관당",limit+" 개","제출할 수 없습니다."])
    assert compatible(src,card.text) and not compatible(src,card.text.replace("없습니다","있습니다"))


@pytest.mark.parametrize("subject",["상담원","감독관","담당 교사"])
def test_permissions_not_extended_to_a_third_role(subject):
    brief=f"배치표는 인턴이든 {subject}든 다 보되, 배치를 고치는 건 {subject}만 할 수 있게 막아 주세요."
    draft=item("배치표 수정 권한","모든 사용자가 배치표를 조회할 수 있습니다.")
    assert not grounded([draft],brief)
    result=invoke(Local({"items":[draft]}),make_wire(brief)).result
    assert "인턴" in result.suggested_items[0].text and subject+"만" in result.suggested_items[0].text
    assert "모든 사용자" not in result.suggested_items[0].text


def test_selection_is_not_an_input_requirement():
    initial="부서별로 미처리한 요청 개수를 파악할 수 있는 웹이 필요해요."
    proposal=item("미처리 요청 개수 조회","사용자가 부서를 선택하면 미처리 요청 개수를 알려 줍니다.")
    assert not grounded([proposal],initial)
    result=invoke(Local({"items":[proposal]}),make_wire(initial)).result
    assert "선택" not in result.suggested_items[0].text and "부서별" in result.suggested_items[0].text


def test_explicit_unit_replaces_only_the_old_quantity_unit():
    s="동아리원마다 이동한 거리를 기록합니다. 거리 단위는 미터가 아니라 킬로미터예요."
    assert final_unit(s)=="동아리원마다 이동한 거리를 기록합니다. 거리 단위는 킬로미터입니다."
    for undecided in ["거리 단위는 미터와 킬로미터 중 미정이에요.","거리는 미터가 아니라는 말도 있어요."]:
        assert final_unit(undecided)==undecided


def test_upload_does_not_mean_sharing():
    s="최종 원고를 올리고 싶어요."
    row,=constrain(s,[item("최종 원고 공유","원고를 공유합니다.")])
    assert grounded([row],s) and "공유" not in row["title"]+row["text"]
    assert "등록" in row["title"] and "등록" in row["text"]


def test_preserve_exception_direction():
    s="탁도를 입력하면 2 미만일 때만 경고를 띄워 주세요. 2일 때는 경고가 없어야 해요."
    result=invoke(Local({"items":[item("탁도 경고","탁도가 2 미만이면 경고가 뜹니다.")]}),make_wire(s)).result
    assert "2 미만일 때만" in result.suggested_items[0].text
    assert "2일 때는 경고가 없어야 합니다." in result.suggested_items[0].text


def test_cited_clarification_is_one_complete_sentence():
    question="매출 내역을 어떤 기준으로 확인하고 싶으신가요?"
    result=invoke(Local({"question":question+" 나요?"}),make_wire("매출 내역이 너무 복잡해서 어떤 기준으로 볼지 잘 모르겠어요.")).result
    assert result.questions[0].question==question and not result.suggested_items
