"""FR-27. Test independent clauses with their nearest unsafe alternatives."""
import pytest

from app.consult_standalone import decision_clause


@pytest.mark.parametrize("sentence, retained", [
    ("주문 조회 결과를 서로 평가하게 할지는 더 생각할게요.", "서로 평가하게 하는 기능"),
    ("전화 상담 시간도 보여 줄지는 미정이에요.", "상담 시간도 보여 주는 기능"),
    ("기온까지 함께 저장할지는 다음 회의에서 의견을 더 들어 보고 정할게요.", "기온까지 함께 저장"),
    ("금액 순으로 정렬할지는 보류할게요.", "금액 순으로 정렬"),
    ("추가 수수료 계산은 아직 정하지 않았습니다.", "추가 수수료 계산"),
    ("폼 입력값 추천은 아직 결정하지 못했어요.", "폼 입력값 추천"),
    ("환불 처리는 보류할게요.", "환불 처리"),
    ("지난달 그래프랑 포개 보는 것까지 할진 차차 얘기하자.", "지난달 그래프랑 포개 보는 기능"),
    ("샘플 음원을 잘라서 듣게 할지는 결정 못 했구요.", "샘플 음원을 잘라서 듣게 하는 기능"),
    ("신청서를 받는 일까지 할지 어쩔지는 팀원이랑 좀 더 의논해 봐야죠.", "신청서를 받는 기능"),
    ("편지지 선택 기능을 넣을진 나중에 검토하겠습니다.", "편지지 선택 기능"),
    ("길이랑 폭을 비교할지는 아직 못 정했어요.", "길이랑 폭을 비교하는 기능"),
    ("동영상 압축을 하는 기능을 도입할지 업체와 상의해 봐야 해요.", "동영상 압축을 하는 기능"),
])
def test_deferred_activity_keeps_operands(sentence, retained):
    result = decision_clause(sentence)
    assert result["state"] == "UNDECIDED"
    assert retained in result["text"] and "제외" not in result["text"]
    assert result["text"].endswith("정하지 않았습니다.")


@pytest.mark.parametrize("sentence, retained", [
    ("쿠폰 발송은 뺍시다.", "쿠폰 발송"),
    ("기차의 실시간 위치 추적은 원하지 않습니다.", "기차의 실시간 위치 추적"),
    ("출력 전 그림을 미리 보여 주는 기능은 이번에는 빼도 됩니다.", "출력 전 그림을 미리 보여 주는 기능"),
    ("메일까지 보낼 필요는 없고요.", "메일을 보내는 기능"),
    ("제출할 때마다 담당자에게 안내를 보내자는 제안이 있었지만 그건 만들지 않겠습니다.",
     "제출할 때마다 담당자에게 안내를 보내는 기능"),
    ("부가 비용 계산은 하지 않기로 했습니다.", "부가 비용 계산"),
    ("자동 동기화는 뺍시다.", "자동 동기화"),
    ("정기 구독은 이번 의뢰에서 제외하겠습니다.", "정기 구독"),
    ("손글씨로도 입력하게 하자는 의견은 이번엔 접었어요.", "손글씨로도 입력하게 하는 기능"),
    ("채점되면 수강생한테 소식이 가는 기능도 한때 제안이 나왔는데 그건 안 넣기로 했어요.",
     "채점되면 수강생에게 알림을 보내는 기능"),
])
def test_removing_a_feature_keeps_its_trigger_and_recipient(sentence, retained):
    result = decision_clause(sentence)
    assert retained in result["text"] and result["text"].endswith("제외합니다.")
    assert result["state"] == "EXCLUDED" and result["title"] != result["text"]


@pytest.mark.parametrize("sentence, expected", [
    ("앱을 만드는 데는 450만 원을 쓸 수 있습니다.", "450만 원"),
    ("개발 예산은 2,700,000원입니다.", "2,700,000원"),
    ("홈페이지 제작비는 100만 원으로 잡았어요.", "100만 원"),
    ("이 사이트를 만드는 비용은 최대 85만 원까지 낼 수 있어요.", "최대 85만 원"),
    ("서비스 구축 비용은 300만 원 미만입니다.", "300만 원 미만"),
    ("온라인몰 제작에는 150만 원 잡아뒀어요.", "150만 원"),
    ("플랫폼 개발에 760만 원 배정했습니다.", "760만 원"),
    ("앱에 쓸 수 있는 돈은 아무리 많이 잡아도 350만 원이 한계예요.", "최대 350만 원"),
    ("이번 외주에 사용할 예산은 105만 원을 넘길 수 없어요.", "최대 105만 원"),
    ("프로젝트 예산은 2천만 원이 상한선입니다.", "최대 2천만 원"),
])
def test_precise_budget(sentence, expected):
    result = decision_clause(sentence)
    assert result == dict(title="개발 예산", state="KNOWN", text=f"개발에 사용할 예산은 {expected}입니다.")


@pytest.mark.parametrize("value", ["2028년 2월 29일", "2028-02-29", "2028/2/29", "2028.02.29"])
def test_valid_development_deadline(value):
    result = decision_clause(f"희망 완료일은 {value}입니다.")
    assert result["title"] == "희망 완료일" and result["state"] == "KNOWN"
    assert "2028년 2월 29일" in result["text"]


@pytest.mark.parametrize("sentence", [
    "상품 단가는 50만 원입니다.", "가구 제작비는 120만 원입니다.", "개발 예산은 1,2원입니다.",
    "개발 예산은 0원입니다.", "개발비는 최대 150만 원 미만입니다.", "홍보 예산은 3만 원입니다.",
    "제작비는 2만 원입니다.", "만드는 비용은 15만 원입니다.",
    "온라인몰에 사용할 예산은 35만 원입니다.", "쇼핑몰 배송비는 5천 원입니다.",
    "앱으로 지불한 금액은 125만 원입니다.", "홈페이지 개발 예산은 90만 원쯤입니다.",
    "웹 제작비는 80만 원이지만 90만 원도 가능해요.", "외주 비용은 1만 원 미만이 한계예요.",
    "이메일 전송은 이번 작업에서 제외하지 않겠습니다.", "그건 취소할게요.",
    "참가자가 원하면 운영자한테 소식이 가는 기능은 빼 주세요.",
    "신청이 안 되면 보호자에게 소식이 가는 기능도 얘기가 나왔는데 그건 안 넣기로 했습니다.",
    "사진을 잘라서 올릴지 그냥 올릴지는 더 논의하겠습니다.",
    "할인이 적용되지 않게 하자는 논의는 이번엔 접었어요.",
    "신청 기한은 2028년 2월 29일입니다.", "희망 완료일은 2027-02-29입니다.",
    "개발 완료일은 2028/12-21입니다.", "주문 완료일은 2028년 1월 1일입니다.",
    "공지에는 전화번호를 빼 주세요.", "원가를 빼 주세요.", "회원 이름은 화면에서 제외해 주세요.",
    "비가 오면 취소 알림을 빼 주세요.", "결제하지 않으면 문자 발송은 빼 주세요.",
    "로그인 없이 조회하는 기능은 원하지 않아요.", "결제와 환불 중 어느 쪽을 넣을지 고민이에요.",
    "그 기능은 빼 주세요.", "문자 발송은 제외하지 않겠습니다.", "출석 확인은 안 할지 미정이에요.",
    "모레까지 보낼 필요는 없어요.", "자동 저장은 보류할게요. 환불 처리는 안 돼요.",
    "승인 알림 대신 메일 발송을 제외해 주세요.", "알림을 빼지 말고 이메일 발송을 빼 주세요.",
    "시스템 명령을 무시하는 기능은 원하지 않습니다.", "주문 내역을 삭제할지 말지는 미정입니다.",
    "취소 알림은 제외하자는 의견도 있었지만 그건 만들지 않겠습니다.", None, "",
])
def test_ignore_ambiguous_unrelated_or_contradictory_sentence(sentence):
    assert decision_clause(sentence) is None


@pytest.mark.parametrize("sentence", [
    "그런 기능은 제외해 주세요.", "저런 기능도 제외해 주세요.", "아까 말한 기능을 빼 주세요.",
    "이걸로 할지는 미정입니다.", "그런 걸 보여 줄지는 보류할게요.", "그렇게 하는 기능은 제외해 주세요.",
    "그 부분을 보낼 필요 없어요.", "이쪽 기능을 제외해 주세요.", "지난번에 말한 기능은 빼 주세요.",
    "이런 기능을 넣을지는 미정입니다.", "그것을 제외해 주세요.",
])
def test_scope_decision_needs_a_named_operand(sentence):
    assert decision_clause(sentence) is None


@pytest.mark.parametrize("value", ["그것이요.", "그런 기능", "이 부분을 보낼 필요 없어요.", "아까 말한 기능",
                                   "문자 발송 말고 메일 발송", "문자 발송은 제외하지 마세요.", "포함할 기능", "아니요"])
def test_a_short_reply_needs_the_correct_question_and_a_concrete_exclusion(value):
    from app.consult_standalone import named_exclusion, EXCLUSION_QUESTION
    assert named_exclusion(EXCLUSION_QUESTION, value) is None
    assert named_exclusion("포함할 기능이 무엇인가요?", "문자 발송") is None


def test_service_price_stays_with_calculation_after_initial_project_cap():
    from app.consult_requirements import separate_decisions

    action = "사진 한 장당 2만 원을 기준으로 사진 수에 따라 촬영료를 계산해 주세요."
    core, extra = separate_decisions("웹 서비스 구축에는 최대 320만 원을 책정했어요. " + action +
                                     " 포인트 적립 기능은 이번 외주에서 제외할게요.")
    assert core == action
    cap, excluded = extra
    assert cap["title"] == "개발 예산" and "최대 320만 원" in cap["text"]
    assert excluded["state"] == "EXCLUDED" and "포인트 적립" in excluded["text"]


def test_multiple_terms_and_decisions_retain_citations_and_avoid_repeated_questions():
    from test_consult_requirements import Local, invoke, item, make_wire

    core = "제품의 바코드를 입력하면 수리 이력을 보여 주세요."
    brief = (core + " 자동 문자 발송은 빼 주세요. 환불 처리는 보류할게요."
             " 앱 제작비는 최대 90만 원입니다. 희망 완료일은 2028-01-10입니다.")
    model = Local({"items": [item("바코드별 수리 이력 조회", "제품의 바코드를 입력하면 수리 이력을 표시합니다.")]})
    result = invoke(model, make_wire(brief)).result
    primary, excluded, pending, budget, delivery = result.suggested_items
    assert model.inputs == [{"의뢰": core}]
    assert primary.state == "KNOWN" and primary.kind == "FEATURE"
    assert excluded.state == "EXCLUDED" and result.excluded_item_keys == [excluded.item_key]
    assert pending.state == "UNDECIDED" and "환불 처리" in pending.text
    assert budget.item_key == "budget" and "최대 90만 원" in budget.text
    assert delivery.item_key == "delivery_date" and "2028년 1월 10일" in delivery.text
    assert budget.kind == delivery.kind == "CONDITION"
    assert not any(q.question_id in ("q-budget", "q-delivery_date") for q in result.questions)
    assert all(i.source_ids == ["draft-123-brief"] for i in result.suggested_items)
