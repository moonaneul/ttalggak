import pytest

from app.consult_intent import faithful
from app.consult_rewrite import verified
from app.consult_semantic_guard import preserves_relationships


@pytest.mark.parametrize(("source", "title", "valid", "invalid"), [
    ("작가가 독자에게 원고를 보내고 싶어요.", "원고 전달",
     "작가가 독자에게 원고를 보냅니다.", "독자가 작가에게 원고를 보냅니다."),
    ("입장 전에 좌석을 보여 주세요.", "좌석 표시",
     "입장 이전에 좌석을 표시합니다.", "입장 이후에 좌석을 표시합니다."),
    ("참가자는 색상을 두 개까지 선택할 수 있어야 합니다.", "색상 선택",
     "참가자는 색상을 두 개까지 선택할 수 있습니다.", "참가자는 색상을 세 개까지 선택할 수 있습니다."),
    ("거리와 무게 중 거리를 입력하면 운임을 추천해 주세요.", "운임 추천",
     "거리를 입력하면 운임을 추천합니다.", "운임을 입력하면 거리를 추천합니다."),
])
def test_generated_and_quoted_actions_preserve_relations(source, title, valid, invalid):
    good = dict(title=title, text=valid)
    bad = dict(title=title, text=invalid)
    assert faithful([good], source)
    assert verified(dict(good, quote=source), source)
    assert not faithful([bad], source)
    assert not verified(dict(bad, quote=source), source)


@pytest.mark.parametrize(("source", "bad"), [
    ("출발 전 요금을 표시합니다.", "도착 전 요금을 표시합니다."),
    ("출고 후 수량을 변경합니다.", "출고 전 수량을 변경합니다."),
    ("신청한 뒤 표시합니다.", "신청하기 전에 표시합니다."),
    ("출발 전에 표시합니다.", "출발 전과 출발 후에 표시합니다."),
    ("한 팀만 선택합니다.", "두 팀만 선택합니다."),
    ("3명까지 신청합니다.", "3팀까지 신청합니다."),
    ("3명까지 신청합니다.", "신청합니다."),
    ("한 팀을 선택합니다.", "한 팀만 선택합니다."),
    ("회원은 2개까지, 비회원은 1개까지 보관합니다.", "회원은 1개까지, 비회원은 2개까지 보관합니다."),
    ("심사위원이 후보자한테 결과를 보냅니다.", "후보자에게 결과를 보냅니다."),
    ("날짜를 적으면 위치를 보여 주세요.", "위치를 입력하면 날짜를 표시합니다."),
])
def test_changed_relationship_is_rejected(source, bad):
    assert not preserves_relationships(source, bad)


@pytest.mark.parametrize(("source", "valid"), [
    ("두 명까지 신청합니다.", "2명까지 신청할 수 있습니다."),
    ("신청한 뒤 결과를 봅니다.", "신청 후에 결과를 표시합니다."),
    ("제출하기 전 요금을 보여 주세요.", "제출 이전에 요금을 표시합니다."),
    ("이름을 쓰면 전에 적어 둔 내용이 보여야 해요.", "이름을 입력하면 기존 내용을 표시합니다."),
    ("가수가 팬에게 사진을 보내고 싶습니다.", "가수는 사진을 팬한테 전달합니다."),
    ("작성자는 2개까지, 독자는 1개까지 보관합니다.", "독자는 1개까지, 작성자는 2개까지 보관합니다."),
])
def test_semantically_identical_wording_is_allowed(source, valid):
    assert preserves_relationships(source, valid)
