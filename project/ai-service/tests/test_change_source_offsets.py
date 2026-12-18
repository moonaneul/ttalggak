"""Validate inline agreement citations before any local inference."""
import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import change_v3
from app.main import app


EXAMPLE = Path(__file__).resolve().parents[2] / "contracts/v3/examples/CHANGE_request.json"
CLAUSE = "예약🍞 변경은 전날까지 가능"


@pytest.fixture
def agreement():
    wire = json.loads(EXAMPLE.read_bytes())
    wire["payload"]["agreement"]["items"][0]["text"] = CLAUSE
    wire["sources"][0].update(text=CLAUSE, start_offset=0, end_offset=len(CLAUSE),
                              content_hash=hashlib.sha256(CLAUSE.encode()).hexdigest())
    return wire


@pytest.mark.parametrize("defect", [
    {"end_offset": len(CLAUSE.encode("utf-16-le")) // 2},
    {"end_offset": len(CLAUSE) - 2},
    {"start_offset": 1, "end_offset": len(CLAUSE) + 1},
    {"start_offset": None},
    {"end_offset": None},
    {"text": None},
    {"content_hash": "0" * 64},
])
def test_bad_citation_rejected_before_inference(agreement, defect, monkeypatch):
    agreement["sources"][0].update(defect)
    raw = json.dumps(agreement, ensure_ascii=False).encode()
    monkeypatch.setenv("AI_SERVICE_TOKEN", "unit-test-internal")
    monkeypatch.setenv("AI_LOCAL_MODEL_PORT", "17865")
    monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN", "unit-test-local")
    monkeypatch.setattr(change_v3, "ask_model", lambda *_args, **_kwargs: pytest.fail("unexpected inference"))
    response = TestClient(app).post("/internal/v3/analyses", content=raw, headers={
        "X-Internal-Token": "unit-test-internal", "X-Request-SHA256": hashlib.sha256(raw).hexdigest(),
    })
    assert response.status_code == 422
    error = response.json()
    assert error["error"]["code"] == "INVALID_REQUEST"
    assert error["result"] is None and error["used_source_ids"] == []


@pytest.mark.parametrize(("kind", "start", "end"), [
    ("AGREEMENT", 0, len(CLAUSE)),
    ("AGREEMENT", None, None),
    ("EVIDENCE", 12, 12 + len(CLAUSE)),
])
def test_unicode_offsets_and_optional_inline_positions(agreement, kind, start, end):
    source = agreement["sources"][0]
    source.update(kind=kind, start_offset=start, end_offset=end)
    if kind == "EVIDENCE":
        source["document_id"] = "sample"
    rows, citations = change_v3.evidence_for(change_v3.ChangeRequest.model_validate(agreement))
    assert rows[0]["text"].endswith(CLAUSE)
    assert citations[rows[0]["id"]] == [source["source_id"]]
