"""Projection tests using unseen nouns and explicit counterexamples."""
import pytest
from app.consult_outcomes import choose, invalid_result
from app.consult_precise import reconstruct
from app.consult_requirements import grounded
from app.consult_intent import faithful


def row(title, text):
    return {"state": "KNOWN", "title": title, "text": text}


def checked(source, draft):
    fixed = choose(source, [draft], grounded)
    assert fixed and grounded(fixed,source) and faithful(fixed,source) and not invalid_result(source,fixed)
    assert choose(source, [draft], lambda *_: False) is None
    return [r["text"] for r in fixed]


def test_the_publisher_cannot_replace_the_person_who_checks_the_report():
    source = ("이용자가 통로가 있다고 올려도 바로 목록에 뜨면 안 됩니다. "
              "제가 직접 방문해서 검토를 눌러야 뜨는 거죠.")
    draft = [row("통로 검토 후 목록 표시", "이용자가 통로를 입력하면 바로 목록에 표시되지 않고 이용자가 검토를 눌러야 나타납니다.")]
    body, = checked(source,draft)
    assert "이용자가 통로가 있다고 올려도" in body and "바로 표시하지 않습니다." in body
    assert "의뢰인이 직접 방문해 검토를 누른 후에만 목록에 표시합니다." in body
    assert "이용자가 검토" not in body
    assert not reconstruct(source.replace("제가", "다른 사람이"),draft)
    assert not reconstruct(source.replace("안 됩니다", "됩니다"),draft)


def test_explicit_unit_rate_and_exempt_quantity_survive_a_missing_clause():
    source = "책자 한 권에 들어간 면을 세서 인쇄비를 내요. 면당 2천 원인데 부록 두 면은 계산에서 빼야죠."
    draft = [row("인쇄비 계산", "책자 한 권에 들어간 면 수로 인쇄비를 계산하되 부록은 제외합니다.")]
    body, = checked(source,draft)
    assert "부록 두 면을 제외" in body and "면당 2천 원을 곱해 인쇄비를 계산" in body
    wrong = [row("인쇄비 계산", draft[0]["text"].replace("인쇄비를", "면당 3천 원으로 인쇄비를"))]
    assert not reconstruct(source,wrong)
    assert not reconstruct(source.replace("면당", "권당"),draft)
    assert not reconstruct(source+" 금액은 미정입니다.",draft)


def test_limit_binds_to_one_person_and_release_restores_only_that_amount():
    source = ("보조 배터리를 동시에 보관할 수 있는 것은 한 사람당 두 개입니다. "
              "하나 회수하면 그만큼 다시 신청할 수 있어야 합니다.")
    draft = [row("보조 배터리 회수", "보조 배터리를 두 개까지 보관하고 회수하면 다시 신청합니다.")]
    body, = checked(source,draft)
    assert "동시에 보관할 수 있는 보조 배터리" in body and "한 사람당 두 개" in body
    assert "하나를 회수하면 그만큼 다시 신청" in body
    for value in ("두 명", "세 개", "열두 개", "최소 두 개"):
        assert not reconstruct(source,[dict(draft[0],text=draft[0]["text"].replace("두 개",value))])


def test_fee_grace_period_and_strict_display_threshold_are_both_kept():
    source = "장비 이용이 끝나고 20분까지는 보관료 안 받아요. 20분을 넘긴 장비에만 보관료가 붙는다고 표시해 주세요."
    draft = [row("장비 이용 종료 후 보관료", "장비 이용 종료 20분까지는 무료이며 20분 초과 시 보관료가 붙습니다.")]
    body, = checked(source,draft)
    assert "장비 이용 종료 후 20분까지는 보관료를 받지 않습니다." in body
    assert "20분을 넘긴 장비에만 보관료가 부과된다고 표시합니다." in body
    assert not reconstruct(source.replace("20분을", "25분을"), draft)
    assert not reconstruct(source.replace("넘긴", "넘기지 않은"), draft)


def test_each_count_and_display_target_remain_when_background_is_not_a_rule():
    source = ("회의 공간이 여러 동에 있어요. 평소에는 이동이 불편합니다. "
              "센터 동마다 지금 비어 있는 회의실이 몇 개인지 입구 화면에 나와 있으면 됩니다. 날씨도 춥네요.")
    draft = [row("회의실 사용 가능", "비어 있는 회의실을 입구 화면에 표시합니다."),
             row("날씨 표시", "날씨를 표시합니다.")]
    body, = checked(source,draft)
    assert "동마다" in body and "비어 있는 회의실이 몇 개인지 입구 화면에 표시합니다." in body
    assert not reconstruct(source+" 담당자에게 안내도 해 주세요.",draft)
    assert not reconstruct(source+" 사진은 미정이에요.",draft)
    assert not reconstruct(source,draft[1:])


def test_reciprocal_authoring_is_not_one_way():
    source = "조별 회의하면서 서로 제안한 아이디어로 다음 계획을 작성할래요."
    body, = checked(source,[row("조별 회의 계획 작성", "조별 회의에서 제안한 아이디어로 다음 계획을 작성합니다.")])
    assert "서로 제안한 아이디어로 다음 계획을 작성합니다." in body


def test_action_of_confirmation_is_not_an_undecided_requirement():
    source = "신청이 끝나면 담당자가 수량을 확정하는 기능을 넣어 주세요."
    body, = checked(source,[row("담당자 수량 확정", "신청이 끝나면 담당자가 수량을 확정합니다.")])
    assert "담당자가 수량을 확정하는 기능" in body
    assert not reconstruct(source+" 실제로 넣을지는 미정입니다.",[row("수량 확정","담당자가 수량을 확정합니다.")])


def test_normalize_equivalent_spellings_only_and_keep_direction_and_count():
    source = "참가 신청 변경은 대회 일주일 전까지 한 번만 신청 가능합니다."
    draft = [row("참가 신청 변경 기한", "참가 신청 변경은 대회 1주일 전까지 1회만 신청할 수 있습니다.")]
    body, = checked(source, draft)
    assert "일주일 전까지 한 번만" in body
    for token in ("2회만", "1회 이상"):
        assert not reconstruct(source,[dict(draft[0],text=draft[0]["text"].replace("1회만",token))])
    assert not reconstruct(source,[dict(draft[0],text=draft[0]["text"].replace("전까지","이후"))])


def test_a_corrected_omission_is_not_an_excluded_feature():
    source = "보고서 분량을 잴 때 말고 페이지 수 셀 때 속지도 세라 했죠? 반대로 얘기했네요. 속지는 빼고 세어 주세요."
    draft = [row("페이지 수 계산", "보고서 페이지 수를 속지는 제외하고 세어 주세요.")]
    assert not reconstruct(source,draft)
    source = source.replace("분량을 잴 때 말고 ", "")
    body, = checked(source,draft)
    assert body == "보고서 페이지 수를 셀 때 속지를 제외합니다."


@pytest.mark.parametrize("status", ["UNDECIDED", "EXCLUDED"])
def test_reconstruction_does_not_upgrade_a_nonconfirmed_model_response(status):
    source = "조별 회의하면서 서로 제안한 아이디어로 다음 계획을 작성할래요."
    draft = [dict(row("다음 계획 작성", "제안한 아이디어로 다음 계획을 작성합니다."), state=status)]
    assert not reconstruct(source,draft)
