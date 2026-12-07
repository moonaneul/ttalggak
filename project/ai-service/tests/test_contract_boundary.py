import copy
import hashlib
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)
EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples"
@pytest.fixture
def request_body():
    return json.loads((EXAMPLES / "CHANGE_request.json").read_text(encoding="utf-8"))
def test_health_never_claims_model_execution():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["model_called"] is False
@pytest.mark.parametrize("name", ["CONSULT", "RECOMMEND", "EXTRACT", "COMPARE", "CHANGE", "REVIEW_GUIDE"])
def test_all_handoff_requests_validate_but_model_is_not_implemented(monkeypatch, name):
    monkeypatch.setenv("AI_SERVICE_TOKEN", "test-token-only")
    body = json.loads((EXAMPLES / f"{name}_request.json").read_text(encoding="utf-8"))
    r = client.post("/internal/v1/analyses", json=body, headers={"X-Internal-Token": "test-token-only"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "MODEL_NOT_CONFIGURED"
    assert r.json()["context_echo"] == body["context"]
def test_token_is_required(monkeypatch, request_body):
    monkeypatch.setenv("AI_SERVICE_TOKEN", "test-token-only")
    assert client.post("/internal/v1/analyses", json=request_body).status_code == 401
def test_forbids_write_capability(monkeypatch, request_body):
    request_body["restrictions"]["read_only"] = False
    assert client.post("/internal/v1/analyses", json=request_body).status_code == 422
def test_rejects_forged_chunk_hash(request_body):
    request_body["evidence_chunks"][0]["content_hash"] = "0" * 64
    assert client.post("/internal/v1/analyses", json=request_body).status_code == 422
def test_unicode_code_point_offsets(request_body):
    e = request_body["evidence_chunks"][0]
    e.update(content_text="가😀나", start_offset=10, end_offset=13, content_hash=hashlib.sha256("가😀나".encode()).hexdigest())
    from app.main import AnalysisRequest
    assert AnalysisRequest.model_validate(request_body).evidence_chunks[0].end_offset == 13
    e["end_offset"] = 14
    with pytest.raises(ValueError): AnalysisRequest.model_validate(request_body)
