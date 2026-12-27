import pytest
from app.consult_register import formal, extra_actions
from app.consult_requirements import separate_decisions, grounded
from app.consult_predicates import final_unit
from app.consult_limits import compatible


@pytest.mark.parametrize(("utterance","end"),[
    ("사용자가 고른 언어로 화면을 표시해 줘요.","표시합니다."),
    ("상품군별로 지난주 대비 반품 건수를 비교해 볼래요.","비교합니다."),
    ("상담원이 대화한 날짜순으로 모아 볼 생각이에요.","모아 볼 수 있습니다."),
    ("주문할 때 업체명과 받는 날짜를 입력할래요.","입력합니다."),
    ("직원이 기부 목록에 영수증을 첨부할 수 있었으면 해요.","첨부할 수 있습니다."),
    ("로그인하면 오늘 일정이 화면에 떠야 함.","떠야 합니다."),
])
def test_preserves_operands(utterance,end):
    body=formal(utterance)
    assert body.endswith(end) and body.startswith(utterance.split()[0]) and body!=utterance


def test_conversion_is_not_permission_to_add_an_operation():
    for text in ("결과를 삭제합니다.","선택한 카드를 제거합니다.","해당 내용을 폐기합니다."):
        assert extra_actions("다른 카드를 선택하면 새 화면을 표시해 줘.").search(text)
    assert not extra_actions("선택한 카드 하나를 삭제해 줘.").search("선택한 카드를 삭제합니다.")


def test_no_inferred_policy():
    for text in ("별도 로그인은 아직 고민이에요.",'버튼에 "등록해 줘"라고 쓰고 싶어요.',"이력을 공개할지는 미정입니다."):
        assert formal(text) is None


def test_quoted_unit_correction_does_not_hide_the_measure():
    corrected=final_unit("재료별 중량을 적는 데 그램을 쓰자고 했어요. 그건 취소합니다. 킬로그램 단위로 입력할게요.")
    assert corrected=="재료별 중량을 킬로그램 단위로 입력해 주세요."
    prior="고객별 거리 기록은 미터로 할까요, 킬로미터로 할까요?"
    assert final_unit(prior)==prior


def test_cap_is_not_an_exact_required_number_or_a_minimum():
    source="한 사람이 신청할 수 있는 좌석은 네 개가 한계입니다."
    card=dict(state="KNOWN",title="개인별 좌석 신청 한도",text="한 사람이 신청할 수 있는 좌석은 네 개까지입니다.")
    assert grounded([card],source)
    assert not compatible(source,card["text"].replace("까지"," 이상"))


def test_request_marker_and_scope_in_long_narrative():
    brief="처음부터 끝까지 지켜봤습니다. 시간이 많이 들더군요. 이번에 의뢰할 건 공지에 읽음 표시를 하는 기능이에요."
    assert separate_decisions(brief)[0].startswith("이번에 의뢰할 건")
