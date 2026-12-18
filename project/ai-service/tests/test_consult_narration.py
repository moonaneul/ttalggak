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


@pytest.mark.parametrize("brief,facts", [
    ("제가 만든 배치도를 사이트에 올리려고 해요. 방문자가 배치도를 클릭하면 크게 볼 수 있으면 좋겠어요.",
     ("작성자","방문자","배치도를 누르면","확대")),
    ("여행 중 모은 엽서를 연도별로 정리하고 싶습니다.",("엽서","연도별","정리")),
    ("방문자가 현장 사진을 첨부하여 견적 요청을 보낼 수 있는 앱이 필요합니다.",("방문자","현장 사진","견적 요청","보낼")),
    ("팀원들이 출근한 시간을 입력하고, 서로 마지막으로 언제 출근했는지 확인할 수 있으면 좋겠습니다.",
     ("팀원들","출근한 시간","서로","마지막으로")),
    ("소비자마다 피하고 싶은 재료가 있어요. 그 항목을 하나 선택하면 그게 포함된 과자는 목록에서 안 보였으면 좋겠어요.",
     ("소비자가","재료를 하나 선택","재료가 포함된","과자를 목록에서 숨깁니다.")),
])
def test_full_action_and_result(brief, facts):
    title,body,pending=workflow(brief)
    assert all(x in body for x in facts) and not pending and title!=body


def test_open_field_cannot_be_a_required_input():
    _,body,pending=workflow("다녀온 여행지를 기록하고 싶습니다. 평점까지 남길지는 조금 더 고민해 볼게요.")
    assert "여행지" in body and "평점" not in body and pending=="평점 기록 여부"


def test_number_correction_needs_the_same_unit_and_old_value():
    original="작품 설명은 20자까지만 입력받아요. "
    _,body,_=workflow(original+"아, 20자가 아니라 50자예요.")
    assert "50자" in body and "20" not in body and "최대" in body
    for correction in ("10자가 아니라 50자예요.","20자가 아니라 50개예요.","50자로 할지 고민 중입니다."):
        assert not workflow(original+correction)


def test_unverified_paraphrase_must_not_run_before_grounded_interpretation():
    class NoGeneration:
        deadline=float("inf")
        def generate(self,*args,**kwargs):
            pytest.fail("unexpected model rewrite")
    assert not restore_workflow(NoGeneration(),("두 부품을 선택하면 제가 써 놓은 설명을 보여 주세요.","brief"),"id",{},{"missing"})
