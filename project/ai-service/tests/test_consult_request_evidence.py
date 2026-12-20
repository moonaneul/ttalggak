"""The model may check exact dependencies but cannot invent a workflow."""
from types import SimpleNamespace
import pytest
from app.consult_outcomes import next_detail
from app.consult_request_evidence import (
    advise, spans, check_draft, needs_discovery, presupposes_solution, result_already_described)
from test_consult_requirements import Local, invoke, make_wire


@pytest.mark.parametrize("text", [
    "학생이 신청하면 강사는 명단을 보고 담임에게만 이유를 알려 주세요.",
    "세 명까지 등록하고 사진을 누구에게 보여 줄지는 아직 미정이에요.",
    "도착하면 보호자에게 문자를 보내고 취소하면 이전 기록은 지우지 마세요.",
    "기자에게만 편집을 허용하되 발행은 편집장에게만 맡기고 싶어요.",
    "팔린 금액이 3.5만 원 이상이면 적립합니다. 할인 적용은 제외해 주세요.",
])
def test_hints_are_bounded_citations_and_never_new_facts(text):
    fields = spans(text)
    assert fields and all(s in text for phrases in fields.values() for s in phrases)
    assert all(sum(map(len,values)) <= 380 for values in fields.values())
    prompt = {"의뢰":text}
    assert "중복 인용" in advise(prompt,text,"")
    assert prompt == {"의뢰":text,"대조할 원문":fields}
    assert all(phrase in text for phrase in check_draft(text,[dict(text="사용자가 확인합니다.")]))


def test_lost_recipient_not_hidden_by_another_actor():
    text = "통역사가 내용을 적으면 본인에게만 전달해 주세요."
    assert "본인에게만" in check_draft(text, [{"text":"통역사가 내용을 적어 전달합니다."}])
    assert not check_draft(text, [{"text":"통역사가 내용을 적으면 본인한테만 전달합니다."}])
    assert spans("") == {}
    assert spans("한 달에 3.5만 원 이하로 제한해 주세요.")["조건과 범위 확인"] == ["한 달에 3.5만 원 이하로 제한해 주세요."]


@pytest.mark.parametrize("text", [
    "얼마나 남았는지 바로 뜨게 하고 싶어요.",
    "선수와 순위가 옆에 보이게 해 주세요.",
    "실습생이 누가 서명했는지도 볼 수 있으면 좋겠어요.",
    "끌어온 표의 온도만 크게 표시해 주세요.",
])
def test_do_not_repeat_a_question_about_display_fields(text):
    assert result_already_described(text)
    item=SimpleNamespace(title="실적 표시",text="실적을 표시합니다.",kind="FEATURE",state="KNOWN")
    assert next_detail(text,[item]) is None
    assert next_detail("대시보드가 필요해요.",[item])


@pytest.mark.parametrize("text", [
    "문제가 생기면 어떻게 해야 할지 막막해요.",
    "잡무가 쌓였는데 뭐부터 하면 될지 모르겠어요.",
    "시간표가 복잡해서 누가 언제 오는지 잘 모르겠어요.",
])
def test_discovery_has_no_implicit_solution(text):
    assert needs_discovery(text)
    assert presupposes_solution(text,"회원에게 자동으로 알림을 보낼까요?")
    assert not presupposes_solution(text,"어느 단계에서 가장 불편하세요?")


@pytest.mark.parametrize("text", [
    "처음에는 막막했지만 신청이 들어오면 알려 주세요.",
    "어떻게 하면 될지 모르겠는데 직원이 이력을 볼 수 있게 해 주세요.",
    "저장 여부는 미정이고 몇 명까지 될지 모르겠어요. 최대 3명으로 정했습니다.",
])
def test_actual_requests_are_not_discarded_for_an_uncertain_aside(text):
    assert not needs_discovery(text)


def test_discovery_rejects_an_unasked_role_and_keeps_the_exact_topic():
    model=Local({"question":"관리자에게 장비 대여 내역을 이메일로 알릴까요?"},{"topic":"장비 대여"})
    model.open_dialogue=True
    res=invoke(model,make_wire("장비 대여 관련해서 뭐부터 하면 될지 막막해요."))
    assert not res.result.suggested_items and not res.used_source_ids
    q,=res.result.questions
    assert "장비 대여" in q.question and "관리자" not in q.question and "이메일" not in q.question


def test_sampled_request_keeps_middle_action_late_exception_and_answer_in_order():
    from app.consult_request_evidence import sample_units
    from app.consult_v3 import intake_units
    story = [f"이전 작업을 되짚으며 생각한 배경 {i}입니다." for i in range(27)]
    story[11] = "주문이 끝나면 심사 결과를 바로 보내 주세요."
    story[12] = "해당 결과는 신청자에게만 보내야 합니다."
    story[19] = "나머지 정보는 이번 범위에서 제외합니다."
    quotes = {"brief":(" ".join(story),"first"), "answer:q-detail":("문자로만요.","second")}
    units = intake_units(quotes)
    selected = sample_units(units,quotes)
    assert selected[0] == ("answer:q-detail","문자로만요.")
    assert len(selected)==12
    assert all(("brief",story[i]) in selected for i in (11,12,19))
    assert selected == [u for u in units if u in selected]


def test_long_clause_is_either_complete_or_not_selected():
    from app.consult_request_evidence import sample_units
    from app.consult_v3 import intake_units
    long = "의뢰인만 " + " ".join(f"품목{i}" for i in range(96)) + " 전체를 확인하게 해 주세요."
    quotes = {"brief":("처음에 바빴습니다. " + long + " 주변에 물어봤습니다. 정확한 기한은 미정입니다.","s1")}
    units = intake_units(quotes)
    slices = [u for u in units if u[1] in long]
    assert len(slices)>1
    for n in (1,2,3,4):
        selected = sample_units(units,quotes,n)
        assert len(selected) <= n
        assert len(set(slices) & set(selected)) in (0,len(slices))
