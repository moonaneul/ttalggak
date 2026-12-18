"""FR-27. A brief reply conveys a decision about one verified question only."""
import pytest

from test_consult_v3 import answer_source, indexed_reply, make_wire, model, ok, with_answer


@pytest.mark.parametrize("question,answer,state,expected", [
    ("수거 신청을 받으면 신청자에게 접수 문자를 보낼까요?", "아뇨, 빼 주세요.", "EXCLUDED",
     ("수거 신청", "신청자에게", "접수 문자")),
    ("수거 신청을 받으면 신청자에게 접수 문자를 보낼까요?", "그건 아직 못 정했어요.", "UNDECIDED",
     ("수거 신청", "신청자에게", "접수 문자")),
    ("공동 구매가 끝나면 담당자에게 집계표를 이메일로 발송할까요?", "아니요.", "EXCLUDED",
     ("공동 구매가 끝나면", "담당자에게", "집계표", "이메일", "발송")),
    ("공동 구매가 끝나면 담당자에게 집계표를 이메일로 발송할까요?", "그건 좀 더 생각해 볼게요.", "UNDECIDED",
     ("공동 구매가 끝나면", "담당자에게", "집계표", "이메일", "발송")),
])
@pytest.mark.parametrize("vote", ["F", "X", "N"])
def test_verified_recipient_event_and_delivery_do_not_change_the_principal_action(
        model, question, answer, state, expected, vote):
    indexed_reply(model, vote + "F")
    req = make_wire("신청 내역 조회")
    with_answer(req, "notice", question, answer)
    result = ok(req).result
    primary, delivery = result.suggested_items
    assert primary.state == "KNOWN" and primary.source_ids == ["draft-123-brief"]
    assert delivery.state == state and delivery.kind == "FEATURE"
    assert delivery.source_ids == [answer_source("notice")]
    assert all(term in delivery.text for term in expected)
    assert not any(term in delivery.title + delivery.text for term in ("그건", "아뇨", "생각해", "아니요"))
    assert result.excluded_item_keys == ([delivery.item_key] if state == "EXCLUDED" else [])
    assert not any(q.question_id in {"notice", "q-notice", "q-clarify_action"} for q in result.questions)


@pytest.mark.parametrize("answer,state", [
    ("아니요, 그건 제외해 주세요.", "EXCLUDED"), ("이번엔 빼주세요.", "EXCLUDED"),
    ("필요 없습니다.", "EXCLUDED"), ("그 부분은 조금 더 고민해 보겠습니다.", "UNDECIDED"),
    ("나중에 정할게요.", "UNDECIDED"), ("아직 검토해 봐야 해요.", "UNDECIDED"),
    ("글쎄요, 생각 좀 해 볼게요.", "UNDECIDED"), ("그건 안 해 주셔도 돼요.", "EXCLUDED"),
    ("네, 넣어 주세요.", "KNOWN"), ("네, 꼭 필요합니다.", "KNOWN"),
])
def test_reply_form_is_independent_of_the_work_domain(model, answer, state):
    indexed_reply(model, "XF")
    req = make_wire("운송장 등록")
    with_answer(req, "q-receipt", "영수증 다운로드를 추가할까요?", answer)
    result = ok(req).result
    main, receipt = result.suggested_items
    assert main.state == "KNOWN" and main.title == "운송장 등록"
    assert receipt.state == state and receipt.title == "영수증 다운로드"
    assert receipt.source_ids == [answer_source("q-receipt")]
    assert ("필수" in receipt.text) == ("꼭" in answer)


@pytest.mark.parametrize("question,reply,terms,state", [
    ("습득물을 등록할 때 발견 장소를 꼭 입력하게 할까요?", "네, 필수예요.",
     ("습득물을 등록할 때", "발견 장소", "반드시 입력해야 합니다."), "KNOWN"),
    ("반품 신청 시 영수증을 첨부하도록 할까요?", "반드시 필요해요.",
     ("반품 신청 시", "영수증", "반드시 첨부해야 합니다."), "KNOWN"),
    ("예약할 때 방문 시간을 꼭 선택해야 하나요?", "아니요.",
     ("예약할 때", "방문 시간", "선택하지 않아도 됩니다."), "KNOWN"),
    ("가입할 때 주소 입력은 필수인가요?", "좀 더 고민할게요.",
     ("가입할 때", "주소", "입력", "정해지지 않았습니다."), "UNDECIDED"),
    ("가입할 때 나이 입력은 필수인가요?", "필수는 아니에요.",
     ("가입할 때", "나이", "나이를 입력하지 않아도 됩니다."), "KNOWN"),
])
def test_input_obligation_is_a_condition_of_the_action(model, question, reply, terms, state):
    indexed_reply(model, "XF")
    req = make_wire("접수 내역 조회")
    with_answer(req, "q-detail", question, reply)
    result = ok(req).result
    primary, rule = result.suggested_items
    assert primary.state == "KNOWN"
    assert rule.kind == "CONDITION" and rule.state == state
    assert terms[1] in rule.title and all(part in rule.text for part in terms)
    assert rule.source_ids == [answer_source("q-detail")]
    assert not result.excluded_item_keys
    assert not any(q.question_id == "q-detail" for q in result.questions)


@pytest.mark.parametrize("question,reply", [
    ("연락처와 주소를 반드시 입력하도록 할까요?", "네, 필수예요."),
    ("부서 또는 직급 중 어떤 걸 입력하게 할까요?", "필수입니다."),
    ("사진을 첨부하지 않아도 되나요?", "아니요, 빼 주세요."),
    ("기념일을 언제 입력할까요?", "조금 더 생각해 볼게요."),
    ("예약을 등록하고 문자를 발송할까요?", "아뇨, 제외해 주세요."),
    ("예산이 얼마나 필요한가요?", "네, 꼭 필요합니다."),
    ("회원 가입 기능도 추가할까요?", "필수는 아닙니다."),
    ("접수 시 꼭 입력하게 할까요?", "네, 필수입니다."),
    ("현장 결제를 지원할까요?", "안 보내도 돼요."),
    ("신청할 때 그 항목을 반드시 입력해야 하나요?", "필수예요."),
])
def test_ambiguous_short_answer_does_not_create_a_card(model, question, reply):
    indexed_reply(model, "FF")
    req = make_wire("정비 이력 등록")
    with_answer(req, "q-detail", question, reply)
    result = ok(req).result
    primary, = result.suggested_items
    assert primary.state == "KNOWN" and primary.source_ids == ["draft-123-brief"]
    assert result.questions[0].question_id == "q-detail"
    if "입력" in question and any(word in question for word in ("꼭", "반드시")):
        assert "필수" in result.questions[0].question and "선택" in result.questions[0].question


@pytest.mark.parametrize("answer,state", [("네, 넣어 주세요.", "KNOWN"), ("아뇨, 빼 주세요.", "EXCLUDED")])
def test_decision_reuses_the_same_pending_item_instead_of_adding_an_opposite_one(model, answer, state):
    indexed_reply(model, "NF")
    label = "점검이 끝나면 관리인에게 완료 문자를 보낼까요?"
    req = make_wire("점검표 등록")
    with_answer(req, "q-alert", label, "조금 더 고민해 볼게요.")
    _, pending = ok(req).result.suggested_items
    assert pending.state == "UNDECIDED"
    revised = make_wire("점검표 등록", version=3)
    revised["payload"]["known_items"] = [pending.model_dump() | {"source_ids": []}]
    with_answer(revised, "q-alert", label, answer, run_id=8)
    main, resolved = ok(revised).result.suggested_items
    assert main.state == "KNOWN"
    assert (resolved.item_id, resolved.item_key) == (pending.item_id, pending.item_key)
    assert resolved.state == state and resolved.source_ids == [answer_source("q-alert", 8)]
    assert "관리인에게" in resolved.text and "점검이 끝나면" in resolved.text


def test_separate_delivery_decisions_keep_their_own_recipients_and_verified_sources(model):
    indexed_reply(model, "FXF")
    req = make_wire("접수 목록 조회")
    with_answer(req, "q-worker", "접수 후 직원에게 알림을 보낼까요?", "아뇨, 빼주세요.", run_id=7)
    with_answer(req, "q-owner", "접수 후 대표에게 알림을 보낼까요?", "더 검토해 볼게요.", run_id=9)
    req["sources"].reverse()
    result = ok(req).result
    _, worker, owner = result.suggested_items
    assert (worker.state, worker.source_ids) == ("EXCLUDED", [answer_source("q-worker", 7)])
    assert (owner.state, owner.source_ids) == ("UNDECIDED", [answer_source("q-owner", 9)])
    assert "직원에게" in worker.text and "대표에게" in owner.text
    assert result.excluded_item_keys == [worker.item_key]
