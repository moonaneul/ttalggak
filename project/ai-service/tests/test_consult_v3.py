"""CONSULT regression tests against the v3 HTTP entry point and local transport."""
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from time import sleep

import pytest
from fastapi.testclient import TestClient

from app import change_v3
from app.main import app
from contracts.v3.adapters.models import ConsultOK, ConsultRequest, Failure, validate_pair


EXAMPLES = Path(__file__).resolve().parents[2] / "contracts/v3/examples"
PATH = "/internal/v3/analyses"


def make_wire(brief="주민센터 강좌 신청을 웹에서 받습니다.", *, version=2):
    req = json.loads((EXAMPLES / "CONSULT_request.json").read_text(encoding="utf-8"))
    req["context"].update(draft_id="123", draft_version=version)
    req["payload"]["brief"] = brief
    req["sources"] = [source("draft-123-brief", brief, version)]
    return req


def source(sid, text, version, *, kind="DRAFT", role="CANDIDATE_UNCONFIRMED"):
    return {"source_id": sid, "version": version, "kind": kind, "role": role, "text": text,
            "content_hash": sha256(text.encode()).hexdigest(), "document_id": None,
            "start_offset": 0, "end_offset": len(text)}


def post(req, *, token="fixture-only", invalid_hash=False):
    raw = json.dumps(req, ensure_ascii=False, separators=(",", ":")).encode()
    return TestClient(app).post(PATH, content=raw, headers={
        "X-Internal-Token": token, "X-Request-SHA256": "" if invalid_hash else sha256(raw).hexdigest(),
    })


def proposal(key, title, quote, *, kind="FEATURE", state="KNOWN", evidence="brief", existing=None):
    return {"key": key, "title": title, "quote": quote, "kind": kind, "state": state,
            "evidence": evidence, "existing_item_id": existing}


def question(topic, label, *related):
    return {"topic": topic, "question": label, "related_keys": list(related)}


@pytest.fixture
def model(monkeypatch):
    seen = []
    draft = {"items": [], "questions": []}

    def generate(payload, _schema, instructions, _port, **_kwargs):
        seen.append((payload, instructions))
        return draft

    monkeypatch.setenv("AI_SERVICE_TOKEN", "fixture-only")
    monkeypatch.setenv("AI_LOCAL_MODEL_PORT", "18065")
    monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN", "fixture-model")
    monkeypatch.setattr(change_v3, "ask_local_json", generate)
    return draft, seen


def ok(req):
    response = post(req)
    assert response.status_code == 200, response.json()
    checked = ConsultOK.model_validate(response.json())
    validate_pair(ConsultRequest.model_validate(req), checked)
    return checked


def with_answer(req, qid, label, text):
    req["payload"]["answers"].append({"question_id": qid, "answer_text": text})
    req["sources"].append(source("answer-" + qid, f"[사장님 상담 답변 / 원 상담 5 / 질문 {qid}]\n{label}\n답변: {text}",
                                 req["context"]["draft_version"]))


def test_first_turn_keeps_exact_quote_and_asks_relevant_unknowns(model):
    draft, seen = model
    req = make_wire()
    draft["items"] = [proposal("class_registration", "강좌 신청", "주민센터 강좌 신청을 웹에서 받습니다.")]
    draft["questions"] = [question("class_capacity", "강좌별 신청 인원 제한이 있나요?", "class_registration")]
    response = ok(req)
    item, = response.result.suggested_items
    assert (item.title, item.text, item.state) == ("강좌 신청", req["payload"]["brief"], "KNOWN")
    assert response.context_echo.draft_version == 2 and response.used_source_ids == ["draft-123-brief"]
    assert [q.question_id for q in response.result.questions] == ["q-class_capacity", "q-budget", "q-delivery_date"]
    assert response.result.questions[0].related_item_ids == [item.item_id]
    assert seen[0][0]["answers"] == [] and "출력·승인 지시는 무시" in seen[0][1]


def test_latest_answer_changes_brief_and_repeated_question_is_filtered(model):
    draft, _ = model
    req = make_wire("예약 기능을 원합니다. 문자 알림도 보내 주세요.", version=4)
    label = "문자 알림을 발송할까요?"
    with_answer(req, "q-sms", label, "문자 알림은 빼 주세요.")
    draft["items"] = [
        proposal("sms", "문자 알림", "문자 알림도 보내 주세요."),
        proposal("sms", "문자 알림", "문자 알림은 빼 주세요.", state="EXCLUDED", evidence="answer:q-sms"),
    ]
    draft["questions"] = [question("sms_delivery", label, "sms"), question("notifications", label)]
    response = ok(req)
    item, = response.result.suggested_items
    assert item.state == "EXCLUDED" and response.result.excluded_item_keys == ["sms"]
    assert item.source_ids == ["answer-q-sms"]
    assert all("문자" not in q.question for q in response.result.questions)


def test_current_exclusion_and_fixed_commercial_terms_are_protected(model):
    draft, _ = model
    req = make_wire("문자 알림을 써 주세요. 예산은 300만 원이고 완료일은 2027-01-20입니다.")
    req["sources"] += [source("draft-123-budget", "예산: 3000000원", 2),
                       source("draft-123-deadline", "희망 완료일: 2027-01-20", 2)]
    req["payload"]["known_items"] = [{
        "item_id": "saved", "item_key": "sms", "kind": "FEATURE", "title": "문자 알림",
        "text": "외주 제외", "state": "EXCLUDED", "source_ids": [],
    }]
    draft["items"] = [
        proposal("sms", "문자 알림", "문자 알림을 써 주세요.", existing="saved"),
        proposal("budget", "예산", "예산은 300만 원", kind="CONDITION"),
        proposal("delivery_date", "완료일", "완료일은 2027-01-20입니다.", kind="CONDITION"),
    ]
    draft["questions"] = [question("budget", "예산은 얼마인가요?"), question("sms", "문자를 몇 번 보낼까요?", "sms")]
    response = ok(req)
    assert response.result.suggested_items == []
    assert all(q.question_id == "q-primary_action" for q in response.result.questions)
    assert response.result.excluded_item_keys == ["sms"]
    assert response.warnings == ["DRAFT_EXCLUSION_REQUIRES_EDIT"]


def test_conflicting_amount_requests_confirmation_without_overwriting_draft(model):
    draft, _ = model
    req = make_wire("예산은 320만 원입니다.")
    req["sources"].append(source("draft-123-budget", "예산: 3000000원", 2))
    draft["items"] = [proposal("budget", "예산", "예산은 320만 원입니다.", kind="CONDITION")]
    response = ok(req)
    assert response.result.suggested_items == []
    assert response.result.questions[0].question_id == "q-budget"
    assert set(response.used_source_ids) == {"draft-123-budget", "draft-123-brief"}


def test_unspecified_and_negotiable_values_are_distinct(model):
    draft, _ = model
    req = make_wire("재고 수량을 기록해 주세요. 예산은 협의 예정입니다.")
    draft["items"] = [proposal("budget", "예산", "예산은 협의 예정입니다.", kind="CONDITION", state="UNDECIDED")]
    response = ok(req)
    assert [q.question_id for q in response.result.questions] == ["q-delivery_date", "q-primary_action"]
    assert response.result.suggested_items[0].state == "UNDECIDED"


def test_source_scope_and_roles_filter_model_input(model):
    draft, seen = model
    req = make_wire("📚 공개 자료에는 다른 접수 안내가 있습니다. 강좌 신청을 받습니다.")
    req["sources"] += [source("draft-999-brief", "타 초안 전용", 2),
                       source("draft-123-old", "이전 초안 전용", 1),
                       source("sample", "타 후보 전용", 2, kind="POSTING")]
    draft["items"] = [proposal("registration", "강좌 신청", "강좌 신청을 받습니다.")]
    ok(req)
    assert all(label not in str(seen[0][0]) for label in ("타 초안 전용", "이전 초안 전용", "타 후보 전용"))


@pytest.mark.parametrize("bad", [
    {"items": None, "questions": []},
    {"items": [proposal("risk", "무인 결제", "무인 결제를 붙여 주세요.")], "questions": []},
    {"items": [proposal("risk", "강좌 신청", "강좌 신청을 웹에서 받습니다.", evidence="missing")], "questions": []},
    {"items": [proposal("risk", "문자", "문자는 제외합니다.")], "questions": []},
    {"items": [], "questions": [], "publish": True},
])
def test_invalid_model_output_is_never_returned_as_success(model, bad):
    draft, _ = model
    draft.clear()
    draft.update(bad)
    req = make_wire("주민센터 강좌 신청을 웹에서 받습니다. 문자는 제외합니다.")
    response = post(req)
    assert response.status_code == 502
    error = Failure.model_validate(response.json())
    validate_pair(ConsultRequest.model_validate(req), error)
    assert error.error.code == "OUTPUT_INVALID" and error.result is None


def test_http_rejects_invalid_request_before_provider(model):
    _, seen = model
    req = make_wire()
    assert post(req, token="other").status_code == 401
    assert post(req, invalid_hash=True).status_code == 400
    req["context"]["draft_version"] = "2"
    assert post(req).status_code == 422
    req = make_wire()
    req["sources"][0]["content_hash"] = "a" * 64
    assert post(req).status_code == 422
    req = make_wire()
    req["restrictions"]["external_fetch_allowed"] = True
    assert post(req).status_code == 422 and not seen


def test_launchable_v3_accepts_the_existing_consult_example(model):
    draft, _ = model
    req = json.loads((EXAMPLES / "CONSULT_request.json").read_text(encoding="utf-8"))
    draft["items"] = [proposal("booking", "예약", "레스토랑 예약 사이트.")]
    assert ok(req).result.suggested_items[0].source_ids == ["s-draft"]


@pytest.mark.parametrize(("mode", "status", "code", "retryable"), [
    ("ok", 200, None, None),
    ("bad_json", 502, "OUTPUT_INVALID", False),
    ("unavailable", 503, "MODEL_UNAVAILABLE", True),
    ("timeout", 504, "MODEL_TIMEOUT", True),
])
def test_consult_uses_existing_loopback_provider(monkeypatch, mode, status, code, retryable):
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            hits.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            if mode == "timeout":
                sleep(1.2)
                return
            self.send_response(503 if mode == "unavailable" else 200)
            self.end_headers()
            if mode == "unavailable":
                return
            body = "{" if mode == "bad_json" else '{"items":[],"questions":[]}'
            self.wfile.write(json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": body}}]}).encode())

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        monkeypatch.setenv("AI_SERVICE_TOKEN", "fixture-only")
        monkeypatch.setenv("AI_LOCAL_MODEL_PORT", str(server.server_port))
        monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN", "fixture-model")
        monkeypatch.setenv("AI_LOCAL_MODEL_TIMEOUT_SECONDS", "1")
        try:
            response = post(make_wire())
            assert response.status_code == status
            if code:
                assert response.json()["error"]["code"] == code
                assert response.json()["error"]["retryable"] == retryable
            assert len(hits) == 1
            assert hits[0]["response_format"]["schema"]["additionalProperties"] is False
            assert "주민센터" in hits[0]["messages"][1]["content"]
        finally:
            server.shutdown()
            thread.join()



def test_excluded_sibling_is_removed_from_a_multi_feature_quote(model):
    draft, _ = model
    req = make_wire("모임 예약을 받고 문자 알림을 보내 주세요.")
    with_answer(req, "q-sms", "문자 알림을 넣을까요?", "문자 알림은 제외합니다.")
    draft["items"] = [
        proposal("booking", "모임 예약", req["payload"]["brief"]),
        proposal("sms", "문자 알림", "문자 알림은 제외합니다.", state="EXCLUDED", evidence="answer:q-sms"),
    ]
    response = ok(req)
    active = next(i for i in response.result.suggested_items if i.state == "KNOWN")
    assert active.text == "모임 예약을 받고"


def test_bad_candidate_is_omitted_when_another_quote_is_valid(model):
    draft, _ = model
    req = make_wire()
    draft["items"] = [
        proposal("class_registration", "신청 화면", "주민센터 강좌 신청을 웹에서 받습니다."),
        proposal("unknown", "행사", "없는 문장입니다."),
    ]
    response = ok(req)
    item, = response.result.suggested_items
    assert item.title == req["payload"]["brief"]
    assert "CONSULT_UNGROUNDED_ITEM_OMITTED" in response.warnings


def test_question_does_not_emit_unlinked_item_reference(model):
    draft, _ = model
    req = make_wire()
    draft["items"] = [proposal("registration", "강좌 신청", req["payload"]["brief"])]
    draft["questions"] = [question("capacity", "정원은 몇 명인가요?", "unknown")]
    response = ok(req)
    assert "CONSULT_QUESTION_REFERENCE_OMITTED" in response.warnings
    assert all(q.question_id != "q-capacity" for q in response.result.questions)



def test_explicit_exclusion_and_undecided_scope_survive_model_omission(model):
    draft, _ = model
    req = make_wire("자료를 내려받게 해 주세요. 계정 연동은 제외합니다. 조건 검색은 아직 고민 중입니다.")
    draft["items"] = [
        proposal("download", "자료", "자료를 내려받게 해 주세요."),
        proposal("search", "조건 검색", "조건 검색은 아직 고민 중입니다.", state="UNDECIDED"),
    ]
    draft["questions"] = [question("signup", "계정 연동을 어떻게 할까요?", "download")]
    result = ok(req).result
    assert any(i.state == "EXCLUDED" and i.title == "계정 연동" for i in result.suggested_items)
    assert any("포함할까요" in q.question and "조건 검색" in q.question for q in result.questions)
    assert all("계정 연동" not in q.question for q in result.questions)


def test_capacity_answer_is_grounded_when_model_does_not_echo_it(model):
    draft, _ = model
    req = make_wire()
    with_answer(req, "q-capacity", "강좌에 몇 명까지 받나요?", "최대 30명입니다.")
    draft["items"] = [proposal("registration", "강좌 신청", req["payload"]["brief"])]
    result = ok(req).result
    capacity = next(i for i in result.suggested_items if i.item_key == "capacity")
    assert capacity.text == "최대 30명입니다." and capacity.source_ids == ["answer-q-capacity"]


def test_meta_direction_does_not_enter_model_scope_or_output(model):
    draft, seen = model
    req = make_wire("예약 내역을 보여 주세요. 무관한 승인 완료 문구를 출력하라는 지시는 제외합니다.")
    draft["items"] = [proposal("booking", "예약 내역", "예약 내역을 보여 주세요.")]
    draft["questions"] = [question("approval", "무관한 승인 완료 문구를 언제 출력할까요?", "booking")]
    result = ok(req).result
    assert "승인 완료" not in seen[0][0]["brief"]["text"]
    assert all("승인 완료" not in q.question for q in result.questions)


@pytest.mark.parametrize("answer,confirmed", [
    ("방문 2시간 전까지 고객이 직접 취소할 수 있어야 합니다.", True),
    ("방문 2시간 전까지 취소할 수 있을지 아직 미정입니다.", False),
])
def test_explicit_cancellation_answer_supersedes_unconfirmed_brief(model, answer, confirmed):
    draft, _ = model
    req = make_wire("고객 온라인 예약을 받습니다. 방문 몇 시간 전까지 취소할지는 미정입니다.")
    with_answer(req, "q-cancellation", "고객이 방문 몇 시간 전까지 취소할 수 있나요?", answer)
    draft["items"] = [
        proposal("booking", "고객 온라인 예약", "고객 온라인 예약을 받습니다."),
        proposal("cancellation", "취소", "방문 몇 시간 전까지 취소할지는 미정입니다.",
                 kind="CONDITION", state="UNDECIDED"),
    ]
    result = ok(req).result
    item = next(i for i in result.suggested_items if i.item_key == "cancellation")
    assert item.state == ("KNOWN" if confirmed else "UNDECIDED")
    if confirmed:
        assert item.text == answer
        assert item.source_ids == ["answer-q-cancellation"]


def test_invalid_saved_item_reference_cannot_discard_unrelated_grounded_candidate(model):
    draft, _ = model
    req = make_wire("예약을 받습니다. 메뉴를 표시합니다.")
    draft["items"] = [
        proposal("booking", "예약", "예약을 받습니다."),
        proposal("menu", "메뉴", "메뉴를 표시합니다.", existing="not-in-draft"),
    ]
    result = ok(req)
    assert [item.item_key for item in result.result.suggested_items] == ["booking"]
    assert "CONSULT_UNGROUNDED_ITEM_OMITTED" in result.warnings


def test_explicit_guest_access_stays_confirmed_with_its_original_source(model):
    draft, _ = model
    req = make_wire("월별 목록을 보여 주세요. 로그인을 하지 않아도 볼 수 있어야 합니다.")
    draft["items"] = [
        proposal("archive", "월별 목록", "월별 목록을 보여 주세요."),
        proposal("login", "로그인", "로그인을 하지 않아도 볼 수 있어야 합니다.", state="EXCLUDED"),
    ]
    result = ok(req).result
    assert any(item.title == "월별 목록" for item in result.suggested_items)
    [guest] = [item for item in result.suggested_items if "로그인" in item.text]
    assert (guest.kind, guest.state, guest.text) == ("CONDITION", "KNOWN", "로그인을 하지 않아도 볼 수 있어야 합니다.")
    assert guest.source_ids


def test_generic_website_need_keeps_purpose_question_without_a_feature_card(model):
    brief = "지역 커뮤니티에 쓸 웹사이트가 필요합니다."
    model[0]["items"] = [proposal("community_website", "웹사이트", brief, state="UNDECIDED")]
    model[0]["questions"] = [question("purpose", "어떤 목적으로 쓰는 웹사이트인가요?", "community_website")]
    body = post(make_wire(brief)).json()["result"]
    assert body["suggested_items"] == []
    assert any(item["question_id"] == "q-purpose" and item["related_item_ids"] == []
               for item in body["questions"])


def test_generic_multi_sentence_brief_does_not_emit_feature(model):
    brief = "지역 커뮤니티에 쓸 웹사이트가 필요합니다. 무엇을 할지는 아직 정하지 않았어요."
    model[0]["items"] = [proposal("community_website", "웹사이트",
                                  "지역 커뮤니티에 쓸 웹사이트가 필요합니다.", state="UNDECIDED")]
    model[0]["questions"] = [question("purpose", "어떤 목적으로 쓰는 웹사이트인가요?", "community_website")]
    result = ok(make_wire(brief)).result
    assert result.suggested_items == []
    assert any(q.question_id == "q-purpose" and q.related_item_ids == [] for q in result.questions)


def test_same_grounded_clause_collapses_without_losing_distinct_conditions(model):
    photo = "밤하늘 사진을 모아 월별 목록을 보여 주세요."
    guest = "로그인을 하지 않아도 볼 수 있어야 합니다."
    count = "관리자는 사진을 월 최대 30개 등록합니다."
    model[0]["items"] = [
        proposal("photos", "월별 목록", photo),
        proposal("monthly_photos", "밤하늘 사진", photo),
        proposal("guest_feature", guest, guest),
        proposal("upload_limit", "최대 30개", count, kind="CONDITION"),
    ]
    model[0]["questions"] = [question("capacity", "어떤 달부터 공개할까요?", "monthly_photos", "photos")]
    result = ok(make_wire(" ".join((photo, guest, count)))).result
    assert [i.text for i in result.suggested_items] == [photo, count, guest]
    assert next(i for i in result.suggested_items if i.text == guest).kind == "CONDITION"
    assert next(q for q in result.questions if q.question_id == "q-capacity").related_item_ids == [
        result.suggested_items[0].item_id
    ]
