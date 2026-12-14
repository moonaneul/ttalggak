"""Prove one local CONSULT inference before enabling an application worker."""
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


def main():
    ArgumentParser(description=__doc__).parse_args()
    started = perf_counter()
    try:
        prepare_indexed_consult(int(os.environ.get("AI_LOCAL_MODEL_PORT", "")),
                              os.environ.get("AI_LOCAL_MODEL_TOKEN", ""))
    except (URLError, OSError, ValueError, KeyError, TypeError, IndexError):
        print("CONSULT inference is not ready.", file=sys.stderr)
        return 1
    print(f"CONSULT inference ready ({round((perf_counter() - started) * 1000)} ms).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
