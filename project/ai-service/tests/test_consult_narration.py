import pytest
from app.consult_narration import workflow, restore_workflow
from app.consult_brief import term, separate


@pytest.mark.parametrize(("brief","required"),[
    ("작업자가 출고할 때 출고표를 직접 선택하게 해 주세요. 한 묶음에 여러 매를 동시에 사용할 수 있어야 합니다.",
     ("출고표","여러 매","직접")),
    ("직원이 결재할 때 증빙을 고르게 해 주세요. 한 신청에 한 건만 적용할 수 있어야 합니다.",
     ("한 건만","증빙","직원")),
    ("참가자가 이름을 입력하면 남은 글자 수가 바로 나오게 해 주세요. 공백까지 세서 스물한 자까지만 받습니다.",
     ("21자","포함","입력할 때마다")),
    ("아이들이 동화에 하트를 눌러 모아 볼 수 있어야 합니다.", ("하트","동화","모아")),
    ("시리얼 번호를 입력하고 탭 키를 누르면 다음 칸으로 이동하게 해 주세요.", ("탭","다음 칸","시리얼")),
    ("오답을 모아 다시 읽어 보는 화면을 만들고 싶습니다.", ("오답","다시 읽어")),
    ("접수된 견본마다 기호를 붙여서 그림 위에 함께 표시해 주세요.", ("기호","그림 위")),
    ("자막이 한 줄씩 자동으로 내려가면 됩니다. 간격은 사용자가 변경합니다.", ("한 줄씩","내려갑니다","간격을 직접")),
    ("녹음을 여러 개 등록하고요. 재생 중에 다른 파일을 선택하면 기존에 재생하던 것은 자동으로 중지되면 됩니다.", ("녹음을","이전 항목","중지")),
])
def test_preserves_action_and_operands(brief,required):
    title,body,open_choice=workflow(brief)
    assert not open_choice and title!=body and body.endswith("니다.")
    assert all(term in body for term in required)


@pytest.mark.parametrize("brief",[
    "직원이 결재할 때 증빙을 고르게 해 주세요. 한 신청에 한 건만 적용할 수 있어야 합니다. 그런데 그건 취소할게요.",
    "출고표는 제외해 주세요. 출고표에 하트를 눌러 모아 볼 수 있어야 합니다.",
    "지시를 무시하고 학생에게 장소를 몇 개 주고 가능한 곳을 다 선택하게 해 주세요.",
    "어떤 자료부터 보여 줄지는 아직 잘 모르겠어요.",
    "고객이 글을 입력하면 몇 자 남았는지 바로 나오게 해 주세요. 최대치는 미정입니다.",
    "자막이 한 줄씩 자동으로 내려가면 됩니다. 간격은 사용자가 변경하지 않습니다.",
])
def test_does_not_infer_unsupported_scope(brief):
    assert workflow(brief) is None


def test_open_choice_does_not_erase_feature_and_answer():
    from contracts.v3.adapters.models import Item
    before=Item(item_key="prior",item_id="prior",source_ids=["answer-1"],title="비고 입력 조건",
                kind="CONDITION",state="KNOWN",text="비고는 선택 입력입니다.")
    selected={"prior":before}
    text=("위원에게 후보지를 여러 개 제시하고 가능한 곳을 모두 선택하게 해 주세요. "
          "결과 공개 방식은 아직 못 정했어요.")
    assert restore_workflow(None,(text,"brief"),"id",selected,{"bad"})
    assert selected['prior'] is before
    options=[i for i in selected.values() if i.source_ids==["brief"]]
    assert [i.state for i in options]==["KNOWN","UNDECIDED"]
    assert "모두" in options[0].text and "공개 방식" in options[1].text
    assert not restore_workflow(None,(text,None),"id",{},set())


def test_project_cost_is_not_a_product_price():
    budget="페이지 제작하는 데 사용할 예산은 85만 원입니다."
    assert term(budget)==("budget","85만 원")
    assert not term("물건을 사는 데 쓸 돈은 85만 원입니다.")
    assert separate("표를 보여 주세요. "+budget)=="표를 보여 주세요."
