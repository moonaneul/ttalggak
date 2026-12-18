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


@pytest.mark.parametrize("label,answer,state,title,terms", [
    ("투표가 끝날 때까지 집계 결과를 숨길까요?", "네.", "KNOWN", "집계 결과 숨김",
     ("투표가 끝날 때까지", "집계 결과를 숨깁니다.")),
    ("나눔이 끝나면 게시글을 자동으로 지울까요?", "아뇨.", "EXCLUDED", "게시글 자동 삭제",
     ("나눔이 끝나면", "게시글을 자동으로 삭제", "제외")),
    ("선택한 사진을 한꺼번에 내려받는 기능도 넣을까요?", "네, 그건 꼭이요.", "KNOWN", "사진 일괄 다운로드",
     ("선택한 사진을", "한꺼번에 내려받", "필수")),
    ("새 당번표를 열면 지난주 명단을 자동으로 채울까요?", "아니요, 그건 빼요.", "EXCLUDED", "지난주 명단 자동 채우기",
     ("새 당번표를 열면", "지난주 명단을 자동으로 채우", "제외")),
    ("앞에 한 팀 남았을 때 소리로 알려 드릴까요?", "그건 더 생각해 볼게요.", "UNDECIDED", "소리 알림",
     ("앞에 한 팀 남았을 때", "소리로 알리", "정해지지 않았습니다.")),
])
@pytest.mark.parametrize("vote", ["N", "F", "X"])
def test_single_action_keeps_the_trigger_object_and_method_when_question_id_is_generic(
        model, label, answer, state, title, terms, vote):
    indexed_reply(model, vote + "F", label)
    req = make_wire("운영 기록 조회")
    with_answer(req, "q-detail", label, answer)
    result = ok(req).result
    main, followup = result.suggested_items
    assert main.state == "KNOWN" and main.source_ids == ["draft-123-brief"]
    assert followup.state == state and followup.kind == "FEATURE"
    assert title in followup.title and all(term in followup.text for term in terms)
    assert followup.source_ids == [answer_source("q-detail")]
    assert result.excluded_item_keys == ([followup.item_key] if state == "EXCLUDED" else [])
    assert not any(word in followup.title + followup.text for word in ("그건", "아니요", "아뇨", "까요", "빼요"))
    assert not any(q.question_id == "q-detail" or title in q.question for q in result.questions)


@pytest.mark.parametrize("question,term,verb", [
    ("경기 종료 전까지 팀별 점수를 감출까요?", "경기 종료 전까지 팀별 점수", "숨김"),
    ("승인이 끝나면 발주서를 자동으로 삭제할까요?", "승인이 끝나면 발주서", "자동 삭제"),
    ("서식을 열면 담당자 이름을 미리 채워 줄까요?", "서식을 열면 담당자 이름", "채우기"),
    ("반납 2시간 전에 진동으로 알려줄까요?", "반납 2시간 전에 진동", "알림"),
    ("선택한 확인서를 한 번에 내려받을까요?", "선택한 확인서", "일괄 다운로드"),
    ("선택한 내역을 일괄로 복구하는 기능도 추가할까요?", "선택한 내역", "일괄 복구"),
    ("고른 도면을 모두 내려받을 수 있게 할까요?", "고른 도면을 모두", "일괄 다운로드"),
    ("기한이 지나면 신청서를 숨길까요?", "기한이 지나면 신청서", "숨김"),
    ("출발 시간에 알려 드릴까요?", "출발 시간에", "알림"),
])
@pytest.mark.parametrize("reply,state,marker", [
    ("네", "KNOWN", "니다."),
    ("그건 꼭 넣어 주세요.", "KNOWN", "필수"),
    ("그건 빼요.", "EXCLUDED", "제외"),
    ("잘 모르겠어요.", "UNDECIDED", "정해지지 않았습니다."),
])
def test_only_the_decision_changes_for_the_same_verified_activity(model, question, term, verb, reply, state, marker):
    # A one-character reply is resolved from the verified turn without an
    # inference span. The provider must return exactly one label per span.
    indexed_reply(model, "F" if len(reply) == 1 else "NF")
    req = make_wire("운영 기록 조회")
    with_answer(req, "q-option", question, reply)
    result = ok(req).result
    main, option = result.suggested_items
    assert main.state == "KNOWN"
    assert option.state == state and option.source_ids == [answer_source("q-option")]
    assert term in option.text and verb in option.title and marker in option.text
    assert option.text.endswith(".") and not option.title.endswith(("는", "까요", "세요"))
    assert result.excluded_item_keys == ([option.item_key] if state == "EXCLUDED" else [])


@pytest.mark.parametrize("question", [
    "작업 기록을 지우고 승인 여부를 알려 드릴까요?",
    "수량을 입력한 뒤 금액을 수정하고 확인서를 내려받을까요?",
    "비밀번호를 숨기지 않아도 될까요?",
    "선택한 항목을 삭제하거나 보관할까요?",
    "그걸 지울까요?",
    "어떤 시점에 알려 드릴까요?",
    "누구에게 알릴까요?",
    "자동으로 채울까요?",
    "기록을 불러오고 기존 내역을 숨길까요?",
    "목록을 열었을 때 자동으로 채울까요?",
    "가입 신청서를 제출한 후에 삭제할까요?",
    "명단과 사진을 모두 삭제할까요?",
    "신청서를 지울까요? 대신 입장권을 다운로드할까요?",
])
def test_a_single_reply_cannot_decide_multiple_ambiguous_or_negated_operations(model, question):
    indexed_reply(model, "FF")
    req = make_wire("운영 기록 조회")
    with_answer(req, "q-detail", question, "네, 그건 꼭이요.")
    result = ok(req).result
    primary, = result.suggested_items
    assert primary.source_ids == ["draft-123-brief"]
    assert result.questions[0].question_id == "q-detail"


@pytest.mark.parametrize("verb,result", [
    ("공개할까요?", "공개합니다."),
    ("비공개할까요?", "비공개로 설정합니다."),
    ("비공개로 할까요?", "비공개로 설정합니다."),
])
def test_visibility_decision_retains_its_polarity(model, verb, result):
    indexed_reply(model, "F")
    req = make_wire("행사 등록")
    with_answer(req, "q-detail", "참가자 명단을 " + verb, "네")
    _, decision = ok(req).result.suggested_items
    assert decision.state == "KNOWN" and decision.text == "참가자 명단을 " + result


@pytest.mark.parametrize("question,reply,kind,state,terms", [
    ("시간을 정해 두면 그때 공지가 자동으로 올라가게 할까요?", "네, 그게 좋아요.",
     "FEATURE", "KNOWN", ("시간을 정해 두면", "공지", "자동으로 게시")),
    ("시간을 정해 두면 그때 공지가 자동으로 올라가게 할까요?", "아뇨, 그건 빼고요.",
     "FEATURE", "EXCLUDED", ("시간을 정해 두면", "공지", "자동으로 게시", "제외")),
    ("독자가 마지막으로 읽던 회차를 기억해 둘까요?", "그건 아직 모르겠어요.",
     "FEATURE", "UNDECIDED", ("독자가 마지막으로 읽던 회차를", "기억", "정해지지 않았습니다.")),
    ("사진을 꼭 첨부해야 접수되게 할까요?", "없어도 돼요.",
     "CONDITION", "KNOWN", ("사진을 첨부할 수", "사진 없이도 접수")),
    ("전시 기록은 어떤 순서로 보여 드릴까요?", "다녀온 날 오래된 순이요.",
     "CONDITION", "KNOWN", ("전시 기록", "다녀온 날", "오래된 것부터")),
])
@pytest.mark.parametrize("vote", ["N", "F", "X", "U"])
def test_followup_role_is_local_to_the_saved_turn(model, question, reply, kind, state, terms, vote):
    indexed_reply(model, vote + "F", question)
    req = make_wire("이용 내역 확인")
    with_answer(req, "q-detail", question, reply)
    result = ok(req).result
    base, decision = result.suggested_items
    assert base.state == "KNOWN" and base.source_ids == ["draft-123-brief"]
    assert (decision.kind, decision.state) == (kind, state)
    assert decision.source_ids == [answer_source("q-detail")]
    assert all(term in decision.text for term in terms)
    assert decision.text.endswith(".") and reply.rstrip(".") not in decision.title + decision.text
    assert not any(term in decision.text for term in ("전시 개최일", "등록일", "만든 날짜"))
    assert result.excluded_item_keys == ([decision.item_key] if state == "EXCLUDED" else [])
    assert not any(q.question_id in ("q-detail", "q-clarify_action") or decision.title in q.question for q in result.questions)


@pytest.mark.parametrize("reply,state,expected", [
    ("네, 그게 좋겠네요.", "KNOWN", "반드시 첨부해야 합니다."),
    ("아니요.", "KNOWN", "영수증 없이도 제출할 수 있습니다."),
    ("없어도 됩니다.", "KNOWN", "영수증 없이도 제출할 수 있습니다."),
    ("아직 잘 모르겠습니다.", "UNDECIDED", "정해지지 않았습니다."),
])
def test_optional_field_does_not_reject_the_underlying_upload(model, reply, state, expected):
    indexed_reply(model, "XF")
    req = make_wire("경비 정산")
    with_answer(req, "q-proof", "영수증을 반드시 첨부해야 제출할 수 있게 할까요?", reply)
    result = ok(req).result
    rule, = [i for i in result.suggested_items if i.source_ids == [answer_source("q-proof")]]
    assert rule.kind == "CONDITION" and rule.state == state and expected in rule.text
    assert "영수증" in rule.title and "제출" in rule.text
    assert not result.excluded_item_keys


@pytest.mark.parametrize("label,answer,name,terms", [
    ("방문 기록은 어떤 순서로 보여 줄까요?", "방문일 최근 순이요.", "방문 기록", ("방문일", "최근")),
    ("영수증 목록을 어떤 기준으로 정렬할까요?", "결제 금액 낮은 순으로요.", "영수증 목록", ("결제 금액", "낮은")),
    ("참여자는 어떤 순서로 표시할까요?", "이름 가나다순으로 해주세요.", "참여자", ("이름", "가나다순")),
    ("주문 내역은 어떻게 정렬할까요?", "주문일 내림차순입니다.", "주문 내역", ("주문일", "내림차순")),
])
def test_order_requires_a_verified_collection_and_the_users_criterion(model, label, answer, name, terms):
    indexed_reply(model, "NF")
    req = make_wire("카탈로그 검색")
    with_answer(req, "q-sort", label, answer)
    result = ok(req).result
    order, = [i for i in result.suggested_items if i.source_ids == [answer_source("q-sort")]]
    assert order.kind == "CONDITION" and order.state == "KNOWN"
    assert "정렬" in order.title and name in order.text and all(t in order.text for t in terms)
    assert order.text.endswith(".") and not result.excluded_item_keys


@pytest.mark.parametrize("label,answer", [
    ("공지 또는 일정을 자동으로 등록할까요?", "네, 그게 좋아요."),
    ("주문 목록은 어떤 순서로 표시할까요?", "네, 좋아요."),
    ("주문 목록은 어떤 순서로 표시할까요?", "오래된 순이요."),
    ("주문 목록은 어떤 순서로 표시할까요?", "날짜 아니면 결제 금액이요."),
    ("어떤 기능을 원하세요?", "다녀온 날 오래된 순이요."),
    ("고객에게 푸시 알림을 보낼까요?", "없어도 돼요."),
    ("문자와 이메일 중 어떤 방식으로 보낼까요?", "네, 그게 좋겠어요."),
    ("신청 목록은 어떤 순서로 표시할까요?", "가능하면 최신 순이요."),
    ("신청 목록은 어떤 순서로 표시할까요?", "결제일 또는 등록일 최신순이요."),
    ("기한이 지나면 자동으로 삭제되게 할까요?", "네, 그게 좋습니다."),
    ("이력을 저장하고 결제도 기억해 둘까요?", "네, 그게 좋아요."),
    ("인원수가 올라가게 할까요?", "그게 좋아요."),
    ("초대를 거절하지 않도록 할까요?", "그건 빼고요."),
])
def test_an_answer_alone_cannot_supply_an_unverified_action_order_or_choice(model, label, answer):
    indexed_reply(model, "FF")
    req = make_wire("차량 조회")
    with_answer(req, "q-detail", label, answer)
    result = ok(req).result
    item, = result.suggested_items
    assert item.source_ids == ["draft-123-brief"] and item.state == "KNOWN"
    assert result.questions[0].question_id == "q-detail" and not result.excluded_item_keys


@pytest.mark.parametrize("label,reply,kind,state,terms", [
    ("수량이 기준을 넘으면 경고가 자동으로 발송되게 할까요?", "그게 좋습니다.",
     "FEATURE", "KNOWN", ("수량이 기준을 넘으면", "경고가 자동으로 발송됩니다.")),
    ("기한이 지나면 임시 저장본이 자동으로 삭제되게 할까요?", "아니요. 그건 빼고요.",
     "FEATURE", "EXCLUDED", ("기한이 지나면", "임시 저장본이 자동으로 삭제", "제외")),
    ("강사가 마지막으로 보던 영상을 기억해 놓을까요?", "아직 못 정했어요.",
     "FEATURE", "UNDECIDED", ("강사가 마지막으로 보던 영상", "기억", "정해지지 않았습니다.")),
    ("출근 내역은 어떤 순서로 보여 드릴까요?", "아직은 고민 중입니다.",
     "CONDITION", "UNDECIDED", ("출근 내역", "정렬 기준", "정해지지 않았습니다.")),
])
def test_unrelated_business_events_and_sort_questions_keep_only_their_local_conditions(
        model, label, reply, kind, state, terms):
    indexed_reply(model, "N" * (reply.count(". ") + 1) + "F")
    req = make_wire("직원 정보 조회")
    with_answer(req, "q-detail", label, reply)
    result = ok(req).result
    main, decision = result.suggested_items
    assert main.state == "KNOWN" and decision.source_ids == [answer_source("q-detail")]
    assert (decision.kind, decision.state) == (kind, state)
    assert all(token in decision.text for token in terms)
