import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from urllib.error import URLError

import pytest
from fastapi.testclient import TestClient

from app import change_v3
from app.main import app

client = TestClient(app)
EXAMPLE = Path(__file__).resolve().parents[2] / "contracts/v3/examples/CHANGE_request.json"


@pytest.fixture
def wire(monkeypatch):
    monkeypatch.setenv("AI_SERVICE_TOKEN", "unit-test-internal")
    monkeypatch.setenv("AI_LOCAL_MODEL_PORT", "17865")
    monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN", "unit-test-model")
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def post(wire, **headers):
    raw = wire if isinstance(wire, bytes) else json.dumps(wire, ensure_ascii=False).encode()
    return client.post("/internal/v3/analyses", content=raw, headers={
        "X-Internal-Token": "unit-test-internal", "X-Request-SHA256": hashlib.sha256(raw).hexdigest(), **headers,
    })


@pytest.fixture
def model_calls(monkeypatch):
    calls = []

    def model(prompt, *_args, **_opts):
        calls.append(prompt)
        return {"label": "IN_SCOPE", "refs": [1], "answer": "근거 후보"}

    monkeypatch.setattr(change_v3, "ask_model", model)
    return calls


def test_returns_only_current_cited_ids(wire, model_calls):
    wire["sources"].append({**wire["sources"][0], "source_id": "draft-other",
                             "role": "HISTORICAL_REFERENCE", "text": "다른 계약의 과거 증빙"})
    wire["payload"]["agreement"]["items"][0]["source_ids"].append("draft-other")
    response = post(wire)
    assert response.status_code == 200
    value = response.json()
    assert value["context_echo"] == wire["context"]
    assert value["result"]["price_delta"] is None
    assert value["result"]["related_requirement_ids"] == ["item-cancel"]
    assert value["used_source_ids"] == value["result"]["source_ids"] == ["s-agreement"]
    assert len(model_calls) == 1 and "과거 증빙" not in json.dumps(model_calls, ensure_ascii=False)


@pytest.mark.parametrize(("changes", "status", "code"), [
    ({"X-Internal-Token": "wrong"}, 401, "INTERNAL_AUTH_REQUIRED"),
    ({"X-Request-SHA256": "0" * 64}, 400, "REQUEST_HASH_MISMATCH"),
])
def test_guards_before_model(wire, model_calls, changes, status, code):
    response = post(wire, **changes)
    assert response.status_code == status and response.json()["error"]["code"] == code
    assert not model_calls


@pytest.mark.parametrize("defect", ["request-too-large", "external", "cross-revision", "unknown-source", "wrong-hash"])
def test_rejects_unapproved_or_stale_payload(wire, model_calls, defect):
    if defect == "request-too-large":
        assert post(b"x" * 262145).status_code == 413 and not model_calls
        return
    if defect == "external":
        wire["restrictions"]["external_fetch_allowed"] = True
    elif defect == "cross-revision":
        wire["context"]["agreement_revision_id"] = "other-revision"
    elif defect == "unknown-source":
        wire["payload"]["agreement"]["items"][0]["source_ids"] = ["not-shared"]
    else:
        wire["context"]["scope_hash"] = "0" * 64
    response = post(wire)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert not model_calls


@pytest.mark.parametrize(("result", "code", "status"), [
    ({"label": "IN_SCOPE", "refs": [99], "answer": "잘못된 인용"}, "OUTPUT_INVALID", 502),
    ({"label": "IN_SCOPE", "refs": [1], "answer": "업무 확정", "confirmed": True}, "OUTPUT_INVALID", 502),
    (ValueError("private raw data"), "OUTPUT_INVALID", 502),
    (URLError("private provider output"), "MODEL_UNAVAILABLE", 503),
    (TimeoutError("private provider output"), "MODEL_TIMEOUT", 504),
])
def test_model_failure_has_no_authoritative_result(wire, monkeypatch, result, code, status):
    def model(*_args, **_opts):
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(change_v3, "ask_model", model)
    response = post(wire)
    assert response.status_code == status
    value = response.json()
    assert value["error"]["code"] == code and value["result"] is None and not value["used_source_ids"]
    assert "private" not in response.text


def test_never_sends_a_draft_or_pending_item_to_the_model(wire, model_calls):
    wire["payload"]["agreement"]["items"][0]["state"] = "UNDECIDED"
    response = post(wire)
    assert response.status_code == 200
    assert response.json()["result"]["classification_candidate"] == "NEEDS_CLARIFICATION"
    assert not response.json()["used_source_ids"]
    assert not model_calls


def test_model_redirect_does_not_transmit_the_payload(wire, monkeypatch):
    paths = []

    class Redirect(BaseHTTPRequestHandler):
        def do_POST(self):
            paths.append(self.path)
            self.send_response(307)
            self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/unexpected")
            self.end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Redirect) as server:
        monkeypatch.setenv("AI_LOCAL_MODEL_PORT", str(server.server_port))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            response = post(wire)
            assert response.status_code == 503
            assert paths == ["/v1/chat/completions"]
        finally:
            server.shutdown()
            thread.join(timeout=5)
