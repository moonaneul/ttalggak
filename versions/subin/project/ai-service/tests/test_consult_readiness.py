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


def test_startup_uses_independent_synthetic_change(monkeypatch, capsys):
    import pipeline
    steps = []
    monkeypatch.setattr(readiness, "prepare_indexed_consult",
                        lambda port, token: steps.append("CONSULT"))
    def respond(data, count, labels, port, **options):
        assert count == 1 and port == 17865 and options["token"] == "test-token"
        assert data["evidence"][0]["ref"] == 1 and data["task"] == "변경 분류"
        assert data["request"] != readiness.SYNTHETIC_BRIEF
        steps.append("CHANGE")
        return {"label": "IN_SCOPE", "refs": [1], "answer": "근거에 포함됩니다."}
    monkeypatch.setattr(pipeline, "ask_model", respond)
    timings = readiness.prepare_service(17865, "test-token")
    assert list(timings) == steps == ["CONSULT", "CHANGE"]
    log = capsys.readouterr().err
    assert "test-token" not in log and "보관함" not in log and "model_called" not in log


@pytest.mark.parametrize("reply", [
    {"label": "IN_SCOPE", "refs": [2], "answer": "x"},
    {"label": "IN_SCOPE", "refs": [True], "answer": "x"},
    {"label": "IN_SCOPE", "refs": [1], "answer": ""},
    {"label": "NEEDS_CLARIFICATION", "refs": [1], "answer": "x"},
    None,
])
def test_invalid_change_reference_or_answer_blocks_binding(monkeypatch, reply):
    import pipeline
    monkeypatch.setattr(pipeline, "ask_model", lambda *a, **kw: reply)
    with pytest.raises(ValueError):
        readiness.prepare_change(17865, "test-token")


def test_failed_change_check_stops_startup_without_exposing_inputs(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["prepare_consult_model.py"])
    monkeypatch.setenv("AI_LOCAL_MODEL_PORT", "17865")
    monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN", "test-token")
    monkeypatch.setattr(readiness, "prepare_indexed_consult", lambda *a: None)
    def fail(*args):
        raise TimeoutError("test-token")
    monkeypatch.setattr(readiness, "prepare_change", fail)
    assert readiness.main() == 1
    assert "test-token" not in capsys.readouterr().err
