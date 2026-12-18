"""Check local CONSULT and CHANGE with synthetic input before accepting work."""
from argparse import ArgumentParser
import os
from pathlib import Path
import sys
from time import perf_counter
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ai-service"), str(ROOT / "ai-preview")]

from app.consult_prompt import INSTRUCTIONS, IntakeAnalysis
from pipeline import ask_local_json

SYNTHETIC_BRIEF = "검수 파일 목록을 조회하는 웹사이트가 필요합니다."


def prepare_consult_model(port, token):
    """Exercise the deployed schema and prompt on the managed loopback server."""
    if not isinstance(port, int) or not 1 <= port <= 65535 or not token.strip():
        raise ValueError("A managed local model port and token are required")
    prompt = {
        "brief": {"ref": "brief", "text": SYNTHETIC_BRIEF},
        "draft_title": None,
        "current_items": [],
        "fixed_draft_conditions": {},
        "answers": [],
    }
    result = IntakeAnalysis.model_validate(ask_local_json(
        prompt, IntakeAnalysis.model_json_schema(), INSTRUCTIONS, port,
        max_tokens=700, timeout=60, token=token,
    ))
    if not any(item.evidence == "brief" and item.quote in SYNTHETIC_BRIEF for item in result.items):
        raise ValueError("The local model did not return grounded CONSULT readiness output")


def prepare_indexed_consult(port, token):
    """Use the live clause classifier, including its source alignment check."""
    from app.consult_v3 import indexed_intake

    if not isinstance(port, int) or not 1 <= port <= 65535 or not token.strip():
        raise ValueError("A managed local model port and token are required")

    class Probe:
        def generate(self, payload, schema, instructions, model_port, *, max_tokens):
            return ask_local_json(payload, schema, instructions, model_port,
                                  max_tokens=max_tokens, timeout=60, token=token)

    probe = Probe()
    probe.port = port
    prompt = {"brief": {"ref": "brief", "text": SYNTHETIC_BRIEF},
              "draft_title": None, "current_items": [], "fixed_draft_conditions": {}, "answers": []}
    result = indexed_intake(probe, prompt, {"brief": (SYNTHETIC_BRIEF, None)}, {})
    if not any(item.evidence == "brief" and item.quote == SYNTHETIC_BRIEF
               and item.state == "KNOWN" for item in result.items):
        raise ValueError("CONSULT readiness requires a grounded feature")


def prepare_change(port, token):
    """Check CHANGE classification on synthetic input before a service is ready."""
    from followup import GROUNDING
    from fr22_scope_matching import SCOPE_MATCHING
    from pipeline import EXAMPLES, LABELS, ask_model
    if type(port) is not int or not 1 <= port <= 65535 or not token.strip():
        raise ValueError("Expected a managed local model")
    # Never use a submitted contract, user text, or the regression scenario here.
    payload = {
        "task": "변경 분류",
        "examples": EXAMPLES,
        "request": "보관함 상세 화면에 위치가 보이지 않습니다. 수정해 주세요.",
        "evidence": [{"ref": 1, "scope": "included",
                      "text": "보관함 상세 화면에 보관함 이름과 위치를 표시한다."}],
    }
    reply = ask_model(payload, 1, LABELS[:4], port, supplement=GROUNDING + SCOPE_MATCHING,
                      timeout=60, token=token)
    if (not isinstance(reply, dict) or reply.get("label") != "IN_SCOPE" or reply.get("refs") != [1]
            or type(reply["refs"][0]) is not int
            or not isinstance(reply.get("answer"), str) or not reply["answer"].strip()):
        raise ValueError("Synthetic CHANGE source check failed")


def prepare_service(port, token):
    # Startup checks have no user data, no business run ID and separate timing.
    # They cannot satisfy the model HTTP proof required for a later real request.
    timings = {}
    for name, check in (("CONSULT", prepare_indexed_consult), ("CHANGE", prepare_change)):
        start = perf_counter()
        check(port, token)
        timings[name] = round((perf_counter() - start) * 1000)
        print(f"startup-check {name} ms={timings[name]}", file=sys.stderr, flush=True)
    return timings


def main():
    ArgumentParser(description=__doc__).parse_args()
    started = perf_counter()
    try:
        prepare_service(int(os.environ.get("AI_LOCAL_MODEL_PORT", "")),
                        os.environ.get("AI_LOCAL_MODEL_TOKEN", ""))
    except (URLError, OSError, ValueError, KeyError, TypeError, IndexError):
        print("Local model readiness failed.", file=sys.stderr)
        return 1
    print(f"Local CONSULT and CHANGE ready ({round((perf_counter() - started) * 1000)} ms).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
