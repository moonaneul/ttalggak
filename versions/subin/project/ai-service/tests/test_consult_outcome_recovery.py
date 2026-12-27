"""Rescue a supported action without adopting an invented permission or unit."""
import pytest

from app.consult_outcomes import invalid_result, polish_sentence
from app.consult_requirements import grounded, problem_question, separate_decisions
from test_consult_requirements import item, Local, invoke, make_wire


def test_unrequested_sharing_label_cannot_suppress_supported_view():
    source = "강사가 신청서를 승인하면 학생이 결과를 볼 수 있게 해 주세요."
    row = item("신청 승인 결과 공유", "강사가 신청서를 승인하면 학생이 결과를 볼 수 있습니다.")
    assert not grounded([row], source)
    edited = polish_sentence(row, source)
    assert edited["text"] == row["text"] and edited["title"] == "신청 승인 결과 확인"
    assert grounded([edited], source)
    dangerous = item("신청 승인 결과 공유", "강사가 승인한 신청서를 다른 학생과 공유할 수 있습니다.")
    assert not grounded([polish_sentence(dangerous, source)], source)


def test_checking_a_result_does_not_imply_new_notification_channel():
    source = "신청이 처리되면 신청자가 결과를 알 수 있었으면 합니다."
    row = item("신청 처리 알림", "신청이 처리되면 신청자에게 알립니다.")
    edited = polish_sentence(row, source)
    assert "알림" not in edited["title"] and "신청자가" in edited["text"]
    assert grounded([edited], source)
    assert polish_sentence(row, "신청이 처리되면 신청자에게 문자 알림을 보내 주세요.")["title"] == row["title"]
    assert polish_sentence(row, "신청이 처리되면 심사자가 결과를 알 수 있어야 합니다.") == row


def test_avoid_mistaking_last_known_value_for_a_request_to_change_it():
    source = "요금을 변경해도 이전 계산 결과는 바뀌면 안 돼요."
    good = item("과거 요금 유지", "요금을 변경해도 이전 계산 결과는 변경되지 않아야 합니다.")
    assert not invalid_result(source,[good])
    assert invalid_result(source,[item("과거 요금 수정", "이전 계산 결과까지 함께 변경합니다.")])


def test_preserve_dated_modifier_only_when_in_both_texts():
    row = item("마감 내일이인 공고 조회", "내일이 마감인 공고를 조회할 수 있습니다.")
    assert polish_sentence(row, "내일이 마감인 공고가 보고 싶어요.")["title"] == "내일이 마감인 공고 조회"
    assert polish_sentence(row, "마감인 공고가 보고 싶어요.")["title"] == row["title"]


@pytest.mark.parametrize("clause, expected", [
    ("카드 결제는 빼고요.", "카드 결제"),
    ("광고 발송은 제외하고요.", "광고 발송"),
    ("추가요금은 계산 안 해도 돼요.", "추가요금 계산 기능"),
])
def test_extract_only_complete_exclusion(clause, expected):
    source = "신청 내역을 보여 주세요."
    core, extra = separate_decisions(source+" "+clause)
    only, = extra
    assert core == source and only["state"] == "EXCLUDED" and only["title"] == expected


@pytest.mark.parametrize("clause", ["휴대폰은 입력 안 해도 돼요.", "아동은 주차비 계산 안 해도 돼요.",
                                    "개인 회원은 광고비 계산 안 해도 됩니다.", "사진은 첨부 안 해도 돼요."])
def test_optional_input_or_partial_waiver_is_not_removal(clause):
    assert not separate_decisions("신청 내역을 보여 주세요. "+clause)[1]


def test_whole_problem_sentence_can_be_quoted_but_not_guessed():
    text = "퇴근할 때마다 통계표가 쌓여서 힘들어요."
    source = text+" 어떤 걸 부탁할지 모르겠어요."
    question = problem_question(source,text)
    assert text[:-1] in question and question.endswith("?")
    assert not problem_question(source, "퇴근할 때마다 보고서가 쌓여서 힘들어요.")
    # A partial model selection is safe only if the full source sentence
    # replaces it. Never present the dangling connective as the topic.
    assert problem_question(source, "퇴근할 때마다 통계표가 쌓여서") == question


def test_avoid_reusing_unrelated_cost_in_second_pass():
    proposal = item("사용 금액 결제", "두 거리의 차이로 결제 금액을 계산합니다.")
    fixed = item("주행 거리 차이 계산", "출발할 때와 돌아왔을 때의 주행 거리 차이를 계산합니다.")
    m = Local({"items":[proposal]}, {"items":[fixed]})
    m.open_dialogue = True
    answer = invoke(m, make_wire("출발할 때와 돌아왔을 때의 주행 거리 차이를 계산해 주세요."))
    assert "검토할 초안" not in m.inputs[-1] and len(m.inputs) == 2
    assert answer.result.suggested_items[0].text == fixed["text"]


@pytest.mark.parametrize("field",["주행 거리","작업 시간","이동 거리"])
def test_measurement_does_not_authorize_billing(field):
    from app.consult_brief import object_form
    request=f"시작과 종료 시점의 기록을 빼서 {object_form(field)} 계산해 주세요."
    raw=item(field+" 기반 요금 산정",
             f"시작과 종료 시점의 기록을 비교하여 실제 {object_form(field)} 계산하고 그 차액에 따라 요금을 산정합니다.")
    assert not grounded([raw],request)
    kept=polish_sentence(raw,request)
    assert kept["title"]==field+" 계산" and kept["text"].endswith("계산합니다.")
    assert grounded([kept],request)
    assert not grounded([item(field+" 요금",kept["text"])],request)
    assert not grounded([item(field+" 확인",f"{field}에 따라 금액을 산정합니다.")],request)
    assert polish_sentence(raw, request+" 이용 요금도 계산합니다.")==raw


def test_requested_monetary_calculation_survives():
    row=item("근무 수당 계산","근무 시간에 시급을 곱해 지급 금액을 계산합니다.")
    assert grounded([row],"근무 시간에 시급을 곱해 수당을 계산해 주세요.")
