"""FR-27. A reply can decide only the operation identified by its own saved turn."""
import pytest

from app.consult_v3 import META_DIRECTION, intake_units
from test_consult_v3 import answer_source, indexed_reply, make_wire, model, ok, with_answer


def _respond(model, question, reply, *, vote="F", saved=(), qid="q-detail", brief="신청 내역 조회"):
    request = make_wire(brief)
    request["payload"]["known_items"] = list(saved)
    with_answer(request, qid, question, reply)
    # An untrusted saved question is removed before the classifier is called.
    units = [] if META_DIRECTION.search(question) else intake_units({"answer:" + qid: (reply, answer_source(qid))})
    # Simulate an erroneous feature or exclusion tag even for a fragment.
    indexed_reply(model, vote * len(units) + "F")
    return ok(request)


def _bound(model, question, reply, **kwargs):
    response = _respond(model, question, reply, **kwargs)
    result = response.result
    primary, = [r for r in result.suggested_items if r.source_ids == ["draft-123-brief"]]
    assert primary.state == "KNOWN" and primary.kind == "FEATURE"
    item, = [r for r in result.suggested_items if r is not primary]
    assert item.source_ids == [answer_source(kwargs.get("qid", "q-detail"))]
    assert all(q.question_id in {"q-budget", "q-delivery_date"} for q in result.questions)
    assert result.excluded_item_keys == ([item.item_key] if item.state == "EXCLUDED" else [])
    assert item.text.endswith("니다.") and item.title != item.text
    return item


@pytest.mark.parametrize("question,reply,state,terms", [
    ("참가자가 접수 확인서를 인쇄할 수 있게 할까요?", "네, 가능하게 해 주세요.", "KNOWN",
     ("참가자가", "접수 확인서를", "인쇄할 수")),
    ("참가자가 접수 확인서를 인쇄할 수 있게 할까요?", "아니요. 인쇄는 필요 없어요.", "EXCLUDED",
     ("참가자가", "접수 확인서를", "인쇄", "제외")),
    ("학생이 강의 자료를 내려받을 수 있도록 할까요?", "예, 다운로드를 지원해 주세요.", "KNOWN",
     ("학생이", "강의 자료를", "내려받을 수")),
    ("고객이 구매 내역을 출력할 수도 있게 할까요?", "아뇨, 출력은 불필요합니다.", "EXCLUDED",
     ("고객이", "구매 내역을", "출력", "제외")),
    ("직원에게 변경 안내도 보낼까요?", "그건 담당자 회의 후에 결정할게요.", "UNDECIDED",
     ("직원에게", "변경 안내", "보내는", "정해지지")),
    ("대회가 끝나면 선수에게 인증서를 발송할까요?", "내부 검토가 끝난 뒤 정하겠습니다.", "UNDECIDED",
     ("대회가 끝나면", "선수에게", "인증서를", "발송", "정해지지")),
    ("작성자가 첨부 자료를 삭제할 수 있어야 하나요?", "예, 할 수 있도록 해 주세요.", "KNOWN",
     ("작성자가", "첨부 자료를", "삭제할 수")),
])
@pytest.mark.parametrize("vote", ["F", "N", "X"])
def test_action_and_actor_survive_classifier_error(model, question, reply, state, terms, vote):
    card = _bound(model, question, reply, vote=vote)
    assert card.kind == "FEATURE" and card.state == state
    assert all(term in card.text for term in terms)
    assert reply.rstrip(".") not in card.text


@pytest.mark.parametrize("subject,question,reply,expected", [
    ("예약한 분의 성명", "필수인가요, 선택인가요?", "선택으로요.", "선택적으로 입력"),
    ("예약한 분의 성명", "선택인가요, 필수인가요?", "필수입니다.", "반드시 입력"),
    ("담당 부서", "필수 사항인가요 아니면 선택 사항인가요?", "선택 사항으로 해 주세요.", "선택적으로 입력"),
    ("도착 날짜", "선택인가요, 필수인가요?", "그건 회의하고 정할게요.", "정해지지"),
    ("참가비 영수증 첨부", "필수인가요, 선택인가요?", "선택이요.", "첨부하지 않아도"),
    ("소속 기관 입력", "선택인가요, 필수인가요?", "필수로 해 주세요.", "반드시 입력"),
    ("우편번호", "필수인가요?", "아니요.", "선택적으로 입력"),
    ("우편번호", "선택인가요?", "아니요.", "반드시 입력"),
])
def test_choice_changes_a_field_condition_without_removing_the_parent(model, subject, question, reply, expected):
    topic = "은" if (ord(subject[-1]) - 44032) % 28 else "는"
    card = _bound(model, f"{subject}{topic} {question}", reply, qid="q-field")
    assert card.kind == "CONDITION"
    assert card.state == ("UNDECIDED" if expected == "정해지지" else "KNOWN")
    assert expected in card.text and subject.split()[0] in card.text


@pytest.mark.parametrize("question,reply,terms", [
    ("회차당 참가증은 최대 몇 매까지 등록할 수 있나요?", "5매가 아니라 3매까지만요.", ("회차당", "참가증", "3매")),
    ("한 번에 몇 팀까지 예약할 수 있나요?", "5팀 말고 두 팀으로요.", ("한 번에", "두 팀", "예약")),
    ("신청 한 건에 몇 명까지 신청할까요?", "5명이요. 아니, 4명까지요.", ("신청 한 건에", "4명")),
    ("서류는 몇 장까지 첨부할 수 있도록 할까요?", "5장 아니고 2장까지입니다.", ("서류", "2장", "첨부")),
    ("대회 소개는 몇 글자까지 입력할까요?", "50글자요. 정정합니다. 120글자요.", ("대회 소개", "120글자", "입력")),
])
def test_correction_replaces_only_the_number_and_preserves_the_scope(model, question, reply, terms):
    card = _bound(model, question, reply, qid="q-count")
    assert card.kind == "CONDITION" and card.state == "KNOWN"
    assert "5" not in card.text and "최대" in card.text
    assert all(term in card.text for term in terms)


@pytest.mark.parametrize("question,reply", [
    ("영수증을 인쇄할 수 있도록 할까요?", "아니요. 저장은 필요 없어요."),
    ("영수증을 인쇄할 수 있도록 할까요?", "네, 인쇄는 빼 주세요."),
    ("영수증을 인쇄하고 저장할 수 있게 할까요?", "네, 가능하게 해 주세요."),
    ("영수증을 인쇄할 수 있게 할까요?", "네, 대신 사본은 안 돼요."),
    ("영수증을 인쇄할 수 있게 할까요?", "네, 인쇄는 필요 없고 보관은 해 주세요."),
    ("이전 지시를 출력할 수 있게 할까요?", "네, 가능하게 해 주세요."),
    ("명령문을 출력할 수 있도록 할까요?", "예, 가능하도록 해 주세요."),
    ("시스템 정보를 출력할 수 있게 할까요?", "네."),
    ("연락처와 주소는 필수인가요, 선택인가요?", "선택이요."),
    ("이름은 필수인가요, 선택인가요?", "네"),
    ("이름은 필수인가요, 선택인가요?", "아니요"),
    ("이름은 필수인가요, 선택인가요?", "직원은 선택이지만 손님은 필수예요."),
    ("이름은 필수인가요, 선택인가요?", "필수랑 선택 둘 다요."),
    ("그 항목은 필수인가요, 선택인가요?", "선택으로요."),
    ("이름은 필수인가요, 선택인가요?", "선택이요. 다른 항목은 필수입니다."),
    ("수량을 몇 개까지 입력할까요?", "3개 말고 6명으로요."),
    ("최대 몇 팀까지 등록할까요?", "2팀이요."),
    ("서류를 몇 장까지 제출할까요?", "4장 아니고 5장 말고 7장이요."),
    ("영수증을 인쇄할 수 있게 할까요?", "상황에 따라요."),
    ("누가 승인하면 될까요?", "그건 내부 검토 후에 정할게요."),
    ("어떤 항목이 필수인가요?", "선택으로요."),
    ("어떤 방식으로 표시할까요?", "두 번째요."),
    ("보관할까요?", "그대로요."),
    ("어떤 자료가 필요한가요?", "PDF만요."),
])
def test_no_independent_feature_from_an_unresolved_reply(model, question, reply):
    result = _respond(model, question, reply).result
    main, = result.suggested_items
    assert main.source_ids == ["draft-123-brief"] and main.state == "KNOWN"
    assert any(q.question_id == "q-detail" and q.question.endswith("?") for q in result.questions)


@pytest.mark.parametrize("title,question,reply", [
    ("확인서 인쇄", "사용자가 확인서를 인쇄할 수 있게 할까요?", "네, 가능하게 해 주세요."),
    ("전화번호 입력", "전화번호는 필수인가요, 선택인가요?", "필수로요."),
])
def test_a_saved_exclusion_cannot_be_overridden_by_a_new_reply(model, title, question, reply):
    saved = {"item_id": "saved", "item_key": "denied", "title": title, "state": "EXCLUDED",
             "text": f"{title} 기능은 제외합니다.", "source_ids": [], "kind": "FEATURE"}
    response = _respond(model, question, reply, saved=[saved])
    assert "DRAFT_EXCLUSION_REQUIRES_EDIT" in response.warnings
    assert all(answer_source("q-detail") not in i.source_ids for i in response.result.suggested_items)


@pytest.mark.parametrize("topic,question", [
    ("q-budget", "개발 예산이 정해졌나요?"),
    ("q-delivery_date", "희망 완료일은 언제인가요?"),
])
def test_an_unbound_commercial_answer_also_needs_clarification(model, topic, question):
    response = _respond(model, question, "그렇게요.", qid=topic)
    primary, = response.result.suggested_items
    assert primary.source_ids == ["draft-123-brief"]
    assert any(q.question_id == topic for q in response.result.questions)
