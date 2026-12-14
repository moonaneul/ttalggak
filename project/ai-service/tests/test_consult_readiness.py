from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import prepare_consult_model as readiness


def test_readiness_exercises_consult_schema_and_original_quote(monkeypatch):
    def respond(payload, schema, instructions, port, **kwargs):
        assert payload["brief"]["text"] == readiness.SYNTHETIC_BRIEF
        assert schema["required"] == ["items", "questions"]
        assert instructions == readiness.INSTRUCTIONS and port == 17865
        assert kwargs["timeout"] == 60
        return {"items": [{"key":"file_lookup","kind":"FEATURE","state":"KNOWN",
                            "title":"파일 목록","quote":"검수 파일 목록을 조회",
                            "evidence":"brief","existing_item_id":None}], "questions":[]}
    monkeypatch.setattr(readiness, "ask_local_json", respond)
    readiness.prepare_consult_model(17865, "test-token")


@pytest.mark.parametrize("output", [{"items": [], "questions": []}, {"status": "ok"}])
def test_http_readiness_without_grounded_consult_never_passes(monkeypatch, output):
    monkeypatch.setattr(readiness, "ask_local_json", lambda *_args, **_kwargs: output)
    with pytest.raises(ValueError):
        readiness.prepare_consult_model(17865, "test-token")


def test_readiness_cli_only_reports_failure(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["prepare_consult_model.py"])
    monkeypatch.setenv("AI_LOCAL_MODEL_PORT", "17865")
    monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN", "test-token")
    def unavailable(*_args, **_kwargs):
        raise TimeoutError
    monkeypatch.setattr(readiness, "ask_local_json", unavailable)
    assert readiness.main() == 1
    assert "test-token" not in capsys.readouterr().err
