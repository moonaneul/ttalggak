"""A list carries actor boundaries. A mask is always a negative display instruction."""
import pytest
from app.consult_scope_list import anchored
from test_consult_v3 import indexed_reply, make_wire, model, ok


@pytest.mark.parametrize("text,names",[
    ("시간표만 보여 주세요", ["시간표 조회"]),
    ("가격표와 고객 주문이 필요해요", ["가격표 조회", "고객 주문"]),
    ("메뉴와 손님 예약, 사장님 예약 승인도 필요해요", ["메뉴 조회","손님 예약","사장님 예약 승인"]),
    ("게시판 및 회원 신청, 담당자 신청 승인도 필요합니다", ["게시판 조회","회원 신청","담당자 신청 승인"]),
])
def test_complete_feature_list(model,text,names):
    indexed_reply(model, "F")
    result=ok(make_wire(text)).result
    assert [x.title for x in result.suggested_items]==names
    for x in result.suggested_items:
        assert x.kind=="FEATURE" and x.state=="KNOWN" and x.title!=x.text
        assert x.source_ids==["draft-123-brief"] and x.text.endswith("니다.")
        assert x.title.split()[0] in x.text


@pytest.mark.parametrize("brief,field",[
    ("견적 내역을 엑셀로 내려받고 싶습니다. 파일에는 신청자 이름만 가려 주세요.","신청자 이름만"),
    ("판매 내역을 CSV로 다운로드하고 싶어요. 고객 전화번호를 숨겨 주세요.","고객 전화번호를"),
])
def test_exact_field_and_negative_direction(model, brief, field):
    indexed_reply(model, "FF")
    result=ok(make_wire(brief)).result
    row,=result.suggested_items
    assert field+" 가립니다." in row.text and "파일" in row.text and row.state=="KNOWN"
    assert not any(w in row.text for w in ("노출","공개","삭제"))


def test_uncertain_redaction_is_never_confirmed(model):
    indexed_reply(model,"FF")
    result=ok(make_wire("지원 현황을 엑셀로 내려받고 싶어요. 연락처는 일부만 가려 주세요.")).result
    assert not result.suggested_items
    assert any("가릴 항목" in q.question for q in result.questions)


@pytest.mark.parametrize("brief",[
    "신청자만 보게 하고 담당자에게만 보여 주세요",
    "공연 시간표와 고객 주문, 관리자 결제 삭제도 필요해요",
    "게시판과 회원 신청은 미정입니다",
    "내역을 엑셀로 내려받고 싶어요. 이름만 빼고 주소를 가려 주세요.",
    "회원 목록을 엑셀로 내려받고 싶습니다. 회원 번호만 가려 주세요. 아니요, 보여 주세요.",
])
def test_unknown_action_must_not_be_ignored(brief):
    assert not anchored(brief)


def test_linked_cost_and_project_date(model):
    indexed_reply(model,"FF")
    result=ok(make_wire("보호자가 방문 날짜를 선택해 예약합니다. 구축 예산은 135만 원이고 2028년 2월 10일에 완성되면 좋겠어요.")).result
    items={x.title:x.text for x in result.suggested_items}
    assert "135만 원" in items["개발 예산"] and "2028년 2월 10일" in items["희망 완료일"]
    assert any("보호자" in i and "예약" in i for i in items.values())
    assert not any(q.question_id in ("q-delivery_date","q-budget") for q in result.questions)
