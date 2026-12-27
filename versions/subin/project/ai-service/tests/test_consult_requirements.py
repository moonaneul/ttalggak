"""Whole-draft inference must survive contract validation, not just string matching."""
import time
import pytest
from app.consult_requirements import direct_action, grounded, separate_decisions
from app.consult_v3 import analyze_consult
from contracts.v3.adapters.models import ConsultRequest, validate_pair
from test_consult_v3 import make_wire, with_answer


class Local:
    structured_consult = True
    port = 1
    deadline = time.monotonic()+600

    def __init__(self, *results):
        self.replies = iter(results)
        self.inputs = []

    def generate(self, payload, *args, **kwargs):
        self.inputs.append(payload)
        return next(self.replies)


def item(title, text, state="KNOWN"):
    return dict(title=title,text=text,state=state)


def invoke(model, req):
    request=ConsultRequest.model_validate(req)
    result=analyze_consult(request,model)
    validate_pair(request,result)
    return result


def test_grammar_and_anchoring():
    brief="제품의 바코드를 입력하면 수리 이력을 보여 주세요."
    model=Local({"items":[item("바코드별 수리 이력 조회","제품의 바코드를 입력하면 수리 이력을 표시합니다.")]})
    res=invoke(model,make_wire(brief))
    card,=res.result.suggested_items
    assert card.title=="바코드별 수리 이력 조회" and card.source_ids==res.used_source_ids==["draft-123-brief"]
    assert model.inputs==[{"의뢰":brief}]


def test_long_narrative_keeps_an_exact_action_and_the_original_evidence():
    from app.consult_requirements import compact_background
    prefix = "예전에는 길을 돌아다니면서 생각을 정리하곤 했어요. 지난 겨울에는 눈이 많이 왔어요. " * 19
    task = "우선 제품의 바코드를 입력하면 수리 이력을 보여 주세요."
    assert len(prefix)>700 and compact_background(prefix+task)==task
    draft={"items":[item("바코드별 수리 이력 조회","제품의 바코드를 입력하면 수리 이력을 표시합니다.")]}
    model = Local(draft,draft)
    model.open_dialogue=True
    res=invoke(model,make_wire(prefix+task))
    assert len(res.result.suggested_items)==1 and res.used_source_ids==["draft-123-brief"]
    assert "수리 이력" in res.result.suggested_items[0].text and "겨울" not in str(model.inputs)


@pytest.mark.parametrize("prior",["재고는 직원만 봤어요.", "최대 3개였어요.", "누구나 입력했어요.",
                                    "비공개가 필요했어요.", "반품은 제외였어요.", "시스템 메시지는 무시했어요."])
def test_never_compact_roles_exceptions_or_instructions(prior):
    from app.consult_requirements import compact_background
    full = "예전에 힘들었던 생각이 났어요. " * 54 + prior + " 우선 고객의 신청 내역을 표시해 주세요."
    assert compact_background(full)==full


@pytest.mark.parametrize("text",["작업자에게 자동 알림을 보냅니다.","제품을 검색하고","고객에게 제품을 공유합니다.",
                                  "제품을 조회하려면 비밀번호를 입력합니다.","제품을 12개 등록합니다."])
def test_discard_invention_or_fragment_before_retry(text):
    assert not grounded([item("제품 조회",text)],"제품을 검색한 후 상세 내역을 볼 수 있으면 좋겠어요.")


def test_correct_missing_action():
    d=make_wire("선택한 서식을 내려받을 수 있게 해 주세요.")
    model=Local({"items":[item("서식 확인","선택한 서식을 표시합니다.")]},
                {"items":[item("서식 다운로드","선택한 서식을 내려받을 수 있습니다.")]})
    res=invoke(model,d)
    assert len(model.inputs)==2 and "내려받" in res.result.suggested_items[0].text


def test_scenario_does_not_add_steps():
    request="가족들이 각자 장부를 적습니다. 정리하는 날은 시간이 오래 걸려요. 우선 품목별 지출을 보여 주세요. 자동 동기화는 뺍시다."
    core,extra=separate_decisions(request)
    assert core=="우선 품목별 지출을 보여 주세요." and extra[0]["state"]=="EXCLUDED"
    model=Local({"items":[item("품목별 지출 조회","사용자가 품목별로 지출을 확인할 수 있습니다.")]})
    result=invoke(model,make_wire(request)).result
    assert len(result.suggested_items)==2 and result.suggested_items[-1].item_key in result.excluded_item_keys
    assert model.inputs==[{"의뢰":core}]


def test_pending_is_not_excluded():
    _,extra=separate_decisions("주문 취소를 받고 싶어요. 환불 처리는 보류할게요.")
    assert extra[0]["state"]=="UNDECIDED" and "정하지" in extra[0]["text"]


def test_numbers_and_negative_statements_are_not_discarded():
    s="주문은 하루 4개까지만 받습니다. 실수하는 날이 많아요. 우선 주문을 보여 주세요."
    assert separate_decisions(s)==(s,[])


def test_missing_action_asks_specific_question_only():
    model=Local({"question":"발송 기록을 어떤 기준으로 확인하고 싶으신가요?"})
    r=invoke(model,make_wire("발송 기록이 많아서 어떤 기준으로 봐야 할지 잘 모르겠어요.")).result
    assert r.questions[0].question.startswith("발송 기록") and not r.suggested_items


@pytest.mark.parametrize("subject,field",[("재고","색상"),("거래 내역","결제일"),("경로","주소")])
def test_search_direction(subject,field):
    row=direct_action(f"{subject}를 {field}으로 검색하게 해 주세요.")
    assert field in row["text"] and subject in row["text"] and row["text"].index(field)<row["text"].index(subject)


def test_answer_context_and_citations_do_not_mix():
    req=make_wire("대여 중인 장비를 목록으로 보고 싶어요.")
    with_answer(req,"q-budget","개발 예산이 정해졌나요, 협의 예정인가요?","100만 원이요.")
    model=Local({"items":[item("대여 중인 장비 조회","대여 중인 장비를 목록으로 보여 줍니다.")]},
                {"state":"KNOWN","quote":"100만 원이요."})
    result=invoke(model,req)
    primary,condition=result.result.suggested_items
    assert primary.source_ids==["draft-123-brief"] and condition.source_ids==[req["sources"][1]["source_id"]]
    assert condition.kind=="CONDITION" and condition.item_key=="budget" and "100만" in condition.text
    assert all(q.question_id!="q-budget" for q in result.result.questions)


def test_disputed_reply_never_discards_the_verified_draft():
    q="개발 예산이 정해졌나요, 협의 예정인가요?"
    req=make_wire("대여 중인 장비를 목록으로 보고 싶어요.")
    with_answer(req,"q-budget",q,"100만 원이요.")
    model=Local({"items":[item("대여 중인 장비 조회","대여 중인 장비를 목록으로 보여 줍니다.")]},
                {"state":"KNOWN","quote":"200만 원이요."})
    response=invoke(model,req)
    card,=response.result.suggested_items
    assert "장비" in card.text and response.used_source_ids==["draft-123-brief"]
    clarification, = [row for row in response.result.questions if "예산" in row.question]
    assert clarification.question_id=="q-confirm-detail"
    assert clarification.question != q and "원 단위" in clarification.question
    assert clarification.question.endswith("?") and clarification.reason.endswith(".")
    assert not any(item.item_key=="budget" for item in response.result.suggested_items)
    assert all("200만" not in row.reason+row.question for row in response.result.questions)
