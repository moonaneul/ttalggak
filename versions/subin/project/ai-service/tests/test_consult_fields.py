"""Scope is determined by the operation and its argument, not by keywords."""
from types import SimpleNamespace
import pytest

from app.consult_fields import field_action,invalid_surface,clean_label,to_rows
from test_consult_v3 import indexed_reply,make_wire,model,ok


@pytest.mark.parametrize("format_,action,field,particle",[
    ("CSV","저장할","직원 번호","를"),
    ("엑셀","내려받을","이메일","을"),
    ("PDF","출력할","연락처","를"),
    ("스프레드시트","내보낼","고객 성명","을"),
])
@pytest.mark.parametrize("direction,expected,tag",[
    ("제외해","제외합니다","X"),("포함해","포함합니다","F"),("숨겨","가립니다","U")
])
def test_only_field_changes_in_the_same_operation(model,format_,action,field,particle,direction,expected,tag):
    text=f"행사 명단을 {format_}로 {action} 때 {field}{particle} {direction} 주세요."
    indexed_reply(model,tag)
    result=ok(make_wire(text)).result
    card,=result.suggested_items
    assert card.kind=="FEATURE" and card.state=="KNOWN" and not result.excluded_item_keys
    assert card.source_ids==["draft-123-brief"] and "행사 명단" in card.title
    assert format_ in card.text and f"{field}{particle} {expected}." in card.text


@pytest.mark.parametrize("text",[
    "엑셀 다운로드는 제외해 주세요.",
    "고객 명단을 CSV로 저장할 때 계좌번호를 제외해 주세요. 아, 다시 포함해 주세요.",
    "거래 내역을 엑셀로 내보낼 때 이름을 가릴지 말지는 미정입니다.",
    "견적서를 PDF로 저장할 때 승인 여부에 따라 서명을 제외해 주세요.",
    "담당자만 신청자 명단을 CSV로 저장할 때 주민번호를 빼 주세요.",
    "상품 명단을 엑셀로 저장할 때 원산지를 넣고 가격을 빼 주세요.",
])
def test_never_collapse_permissions_corrections_or_a_whole_export_exclusion(text):
    assert not field_action(text)


def test_budget_and_open_completion_are_not_features(model):
    indexed_reply(model,"FFF")
    text="강좌를 신청할 수 있는 페이지가 필요합니다. 구축비는 73만 원으로 생각하고 있어요. 완성일은 아직 협의 중이에요."
    result=ok(make_wire(text)).result
    items={x.item_key:x for x in result.suggested_items}
    assert items["budget"].state=="KNOWN" and "73만 원" in items["budget"].text
    assert items["delivery_date"].state=="UNDECIDED" and "협의" in items["delivery_date"].text
    assert not any(q.question_id in {"q-budget","q-delivery_date"} for q in result.questions)
    action,=[x for x in items.values() if x.kind=="FEATURE"]
    assert action.title=="강좌 신청" and "신청" in action.text


@pytest.mark.parametrize("text,words",[
    ("수집한 표본을 지역별로 기록하려고 해요.", ("표본","지역별로","기록")),
    ("수업별로 참여자 목록을 확인하고 싶어요.",("수업별로","참여자 목록","확인")),
    ("설계안을 제출하면 발주자가 검토 의견을 남길 수 있게 해 주세요.",("설계안","발주자가","검토 의견")),
    ("구입할 물건을 적어 뒀다가 구입하면 하나씩 표시할 수 있으면 됩니다.",("물건","구입하면","하나씩")),
])
def test_generic_action_subject_and_object_are_bound(text,words):
    (title,body,state),=to_rows(text)
    assert state=="KNOWN" and title!=text and all(w in body for w in words)


@pytest.mark.parametrize("title,text",[
    ("는 물품은 유지","상품을 유지합니다."),("입력 여부","선택으로요."),("매장 수","3개요."),
    ("우선 순위 변경","네."),("읽을 수 있으면 돼요","읽을 수 있으면 돼요."),
])
def test_refuse_detached_text_even_when_terminated_by_a_period(title,text):
    assert invalid_surface(SimpleNamespace(title=title,text=text,kind="FEATURE"))


def test_only_operands_from_the_body_can_repair_a_title():
    from contracts.v3.adapters.models import Item
    original=Item(item_key="scope_1",item_id="one",kind="FEATURE",state="KNOWN",
                  title="견본 그림 클릭 시 안내",text="견본 옆의 도움말 그림을 클릭하면 안내가 표시됩니다.",source_ids=["brief"])
    fixed=clean_label(original)
    assert fixed.title=="도움말 그림 클릭 시 안내"
    assert fixed.text==original.text and fixed.source_ids==original.source_ids
    assert clean_label(original.model_copy(update={"title":"카드 그림 클릭 시 안내"})).title=="카드 그림 클릭 시 안내"
