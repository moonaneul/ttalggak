from dataclasses import replace
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.model_gateway import (
    ApprovedInput, OpenAIJsonProvider, ProviderUnavailable, RouteDenied,
    V3_LOCAL, canonical, model_route, synthetic_guidance,
)
from contract_target import guard_contract_target
from followup import extract_conditions
from validate_retrieval import retrieve


def test_review_preserves_each_criterion_and_never_passes_delivery(monkeypatch):
    from app import change_v3

    monkeypatch.setenv("AI_SERVICE_TOKEN", "fixture-only")
    monkeypatch.setenv("AI_LOCAL_MODEL_PORT", "17865")
    monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN", "fixture-model")
    seen = []
    def fake(prompt, *_args, **_kwargs):
        seen.append(prompt)
        return {"refs": [1]}

    monkeypatch.setattr(change_v3, "ask_local_json", fake)
    path = Path(__file__).resolve().parents[2] / "contracts/v3/examples/REVIEW_GUIDE_request.json"
    fixture = json.loads(path.read_text(encoding="utf-8"))
    expected = "방문 전날 오후 6시 확정 예약만 문자 발송, 취소 제외, 한 번만 발송"
    fixture["payload"]["agreement"]["criteria"][0]["expected_result"] = expected
    def post(wire):
        raw = canonical(wire)
        return TestClient(app).post("/internal/v3/analyses", content=raw, headers={
            "X-Internal-Token": "fixture-only", "X-Request-SHA256": sha256(raw).hexdigest(),
        })

    response = post(fixture)
    assert response.status_code == 200
    result = response.json()["result"]
    assert result["execution_status"] == "NOT_EXECUTED" and result["overall_acceptance"] == "NOT_DECIDED"
    item, = result["guide_items"]
    assert item["expected_result"] == expected and item["source_ids"] == ["s-criterion"]
    all_steps = " ".join(item["steps"])
    assert all(term in all_steps for term in ("전날", "오후 6시", "미확정", "취소", "반복 실행", "재검수"))
    assert "실제 문자 제공자의 수신·발송 증빙" in result["missing_environment"]
    assert len(seen) == 1
    fixture["sources"][1]["role"] = "HISTORICAL_REFERENCE"
    assert post(fixture).status_code == 502
    assert len(seen) == 1


def test_external_gate_is_bound_to_the_server_approved_fields_and_bytes():
    payload = {"question": "합성 데이터의 폼을 어떻게 확인하나요?", "references": [{"id": "fixture", "text": "필수 필드 규칙"}]}
    approval = ApprovedInput("SYNTHETIC_TECH_GUIDANCE", "PUBLIC", True, True, True, sha256(canonical(payload)).hexdigest())
    assert model_route(approval, payload, "external") == "external"
    for forbidden in (replace(approval, external_allowed=False), replace(approval, sensitivity="CONFIDENTIAL"),
                      replace(approval, synthetic=False), V3_LOCAL):
        with pytest.raises(RouteDenied):
            model_route(forbidden, payload, "external")
    for changed in ({**payload, "source_code": "private"}, {**payload, "question": "different text"}):
        with pytest.raises(RouteDenied):
            model_route(approval, changed, "external")
    secret = {**payload, "question": "비밀번호: 예시용 값"}
    with pytest.raises(RouteDenied):
        model_route(replace(approval, digest=sha256(canonical(secret)).hexdigest()), secret, "external")
    with pytest.raises(RouteDenied):
        model_route(replace(approval, sensitivity="RESTRICTED"), payload, "local")


def test_external_provider_mock_validates_refs_and_does_not_retry_local_failure():
    hits = []
    payload = {"question": "필수 필드 검사", "references": [{"id": "rule", "text": "필수 값이 비면 오류를 표시"}]}
    approval = ApprovedInput("SYNTHETIC_TECH_GUIDANCE", "PUBLIC", True, True, True, sha256(canonical(payload)).hexdigest())
    mode = {"status": 200, "refs": ["rule"]}

    class Mock(BaseHTTPRequestHandler):
        def do_POST(self):
            hits.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(mode["status"])
            self.end_headers()
            self.wfile.write(canonical({"choices": [{"finish_reason": "stop", "message": {
                "content": json.dumps({"guidance": "필수 입력을 비워 오류를 확인하세요.", "refs": mode["refs"]})}}],
                "usage": {"prompt_tokens": 42, "completion_tokens": 11}}))

    with ThreadingHTTPServer(("127.0.0.1", 0), Mock) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        class ForwardToMock:
            def open(self, req, *, timeout):
                assert req.full_url == OpenAIJsonProvider.endpoint
                return urlopen(Request(f"http://127.0.0.1:{server.server_port}/mock", data=req.data), timeout=timeout)

        try:
            provider = OpenAIJsonProvider("fixture-only", "fixture-model", opener=ForwardToMock())
            assert synthetic_guidance(approval, payload, provider).usage["prompt_tokens"] == 42
            assert not hits[0]["store"] and "tools" not in hits[0]
            mode["refs"] = ["invented"]
            with pytest.raises(ProviderUnavailable):
                synthetic_guidance(approval, payload, provider)
            mode["status"] = 503
            with pytest.raises(ProviderUnavailable):
                synthetic_guidance(approval, payload, provider)
            with pytest.raises(RouteDenied):
                synthetic_guidance(V3_LOCAL, payload, provider)
            assert len(hits) == 3
        finally:
            server.shutdown()
            worker.join(timeout=3)


@pytest.mark.parametrize(("user", "evidence"), [
    ("수거일이 빠져요.", "증명서에 제조일을 표기한다."),
    ("동시 사용자 수가 누락돼요.", "대여 명단에 대여자 수를 표시한다."),
])
def test_different_fields_do_not_support_existing_scope(user, evidence):
    draft = {"label": "IN_SCOPE", "refs": [1], "answer": "초안"}
    assert guard_contract_target({"request": user, "evidence": [{"text": evidence}]}, draft)["refs"] == []
    assert guard_contract_target({"request": user, "evidence": [{"text": user}]}, draft) == draft


def test_ranking_never_expands_scope_and_contract_ocr_keeps_offsets():
    doc = {"id": "current", "project_id": "p", "version": "V2", "scope": "included",
           "text": "인쇄 문서에서 제조일 확인", "related_requirement_ids": []}
    for method in ("lexical", "bm25"):
        rows = retrieve([doc, {**doc, "id": "stale", "version": "V1"},
                         {**doc, "id": "foreign", "project_id": "other"}],
                        "p", "V2", "제조일 문서", method=method)
        assert [row["id"] for row in rows] == ["current"]
    text = "정산: 추후 협의\n종료일: 2026-12-25"
    data = extract_conditions({"profile": "execution", "documents": [{
        "id": "contract", "text": text, "ocr_review_required": True, "page_no": 2,
    }]})
    item, = data["fields"]["settlement"]
    assert item["review_flag"] == "ocr_review_required"
    assert text[item["start"]:item["end"]] == "추후 협의"


@pytest.mark.parametrize("request_text, clause, expected_rule", [
    ("검사소를 수정할 수 없어요.", "담당자 승인 후 검사소를 바꿀 수 있다.", "approval_unknown"),
    ("승인 없이 검사소를 변경해 주세요.", "담당자 승인 후 검사소를 바꿀 수 있다.", "approval_change"),
    ("방문 30분 전에도 직접 취소할 수 있도록 바꿔 주세요.", "방문 2시간 전까지 예약자가 예약을 취소한다.", "window_extension"),
    ("고객도 공지를 편집하도록 바꿔 주세요.", "관리자만 공지를 편집한다.", "role_change"),
    ("수업 시작 30분 전에도 취소할 수 있도록 바꿔 주세요.", "방문 2시간 전까지 예약을 취소한다.", None),
    ("담당자 승인을 받았는데 검사소를 수정할 수 없어요.", "담당자 승인 후 검사소를 바꿀 수 있다.", None),
])
def test_change_scope_requires_applicable_role_action_and_time(request_text, clause, expected_rule):
    from time_conditions import explicit_scope_condition

    row = {"text": clause, "scope": "condition"}
    result = explicit_scope_condition(request_text, [row])
    assert result == ((row, expected_rule) if expected_rule is not None else None)
