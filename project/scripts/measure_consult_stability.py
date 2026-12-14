"""Measure CONSULT's first request across independently restarted local providers."""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from time import perf_counter, sleep
from unittest.mock import patch

from evaluate_consult import DATA, PROJECT, request_for
from app import change_v3, consult_v3
from app.main import app
from app.consult_prompt import IntakeAnalysis
from fastapi.testclient import TestClient
from model_lease import take_model_lease
import pipeline
import run_ai

CASE_IDS = ("H01-library", "H02-ambiguous", "H03-fixed", "H04-excluded", "H11-no-extras", "H18-undecided")
READY_PROMPT = {
    "brief": {"ref": "brief", "text": "검수 파일 목록을 조회하는 웹사이트가 필요합니다."},
    "draft_title": None, "current_items": [], "fixed_draft_conditions": {}, "answers": [],
}

class ProviderJson:
    def __init__(self, events):
        self.events = events

    def __getattr__(self, name):
        return getattr(json, name)

    def load(self, stream):
        body = json.load(stream)
        self.events.append({"usage": body.get("usage"), "timings": body.get("timings"),
                            "finish": body.get("choices", [{}])[0].get("finish_reason")})
        return body


def ms(start):
    return round((perf_counter() - start) * 1000, 2)


def attempt(mode, run, data):
    events, phases, rows = [], defaultdict(list), []
    def clock(name, function):
        def invoke(*args, **kwargs):
            start = perf_counter()
            try:
                return function(*args, **kwargs)
            finally:
                phases[name].append(ms(start))
        return invoke
    log = run_ai.ROOT / "results/llama-vulkan.log"
    offset = log.stat().st_size if log.exists() else 0
    boot = perf_counter()
    proc_started = []
    original = run_ai.Popen
    def launch(*args, **kwargs):
        process = original(*args, **kwargs)
        proc_started.append(ms(boot))
        return process

    with patch.object(run_ai, "Popen", launch), run_ai.model_server(
        "vulkan", "balanced", "Vulkan1", context_size=8192, slots=1
    ) as (port, _):
        healthy = ms(boot)
        os.environ.update(AI_LOCAL_MODEL_PORT=str(port), AI_LOCAL_MODEL_TOKEN=run_ai.MODEL_TOKENS[port])
        with (patch.object(pipeline, "json", ProviderJson(events)),
              patch.object(change_v3, "ask_local_json", clock("provider_http", change_v3.ask_local_json)),
              patch.object(consult_v3, "draft_context", clock("request_context", consult_v3.draft_context)),
              patch.object(consult_v3, "candidate_items", clock("candidate_validation", consult_v3.candidate_items))):
            warm_ms = None
            if mode != "cold":
                start = perf_counter()
                if mode == "simple":
                    schema = {"type": "object", "properties": {"ready": {"type":"boolean"}},
                              "required":["ready"],"additionalProperties":False}
                    pipeline.ask_local_json({"ready": True}, schema, "Return ready as true.", port, max_tokens=40, timeout=60)
                else:
                    prepared = pipeline.ask_local_json(READY_PROMPT, IntakeAnalysis.model_json_schema(),
                                                       consult_v3.INSTRUCTIONS, port, max_tokens=700, timeout=60)
                    IntakeAnalysis.model_validate(prepared)
                warm_ms = ms(start)
            if mode != "prepare-only":
                with TestClient(app) as client:
                    cases = data if run == 1 else data[:1]
                    for index, case in enumerate(cases, 1):
                        raw = json.dumps(request_for(case,index),ensure_ascii=False).encode()
                        headers={"X-Internal-Token":os.environ["AI_SERVICE_TOKEN"],"X-Request-SHA256":sha256(raw).hexdigest()}
                        before = {key:len(value) for key,value in phases.items()}
                        n = len(events)
                        start = perf_counter()
                        reply = client.post("/internal/v3/analyses", content=raw, headers=headers)
                        row = {"id":case["id"],"status":reply.status_code,"wall_ms":ms(start),
                               "response":reply.json(), "provider":events[n:],
                               "stages":{key:value[before.get(key,0):] for key,value in phases.items()}}
                        print(mode,run,row["id"],row["status"],row["wall_ms"],flush=True)
                        rows.append(row)
    with log.open("rb") as stream:
        stream.seek(offset)
        lines=stream.read().decode("utf-8",errors="replace").splitlines()
    safe_lines=[line for line in lines if re.search(r"\b(?:load_tensors|llama_perf|prompt eval time|eval time|total time|Vulkan\d|llama_model_load|warmup|warm-up)\b",line,re.I)
                and not re.search(r"(?i)authorization|Bearer|api-key",line)]
    return {"mode":mode,"repeat":run,"process_started_ms":proc_started,"http_ready_ms":healthy,
            "warm_ms":warm_ms,"warm_provider":events[:1] if warm_ms is not None else [],
            "rows":rows,"llama_timings":safe_lines[:250]}


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--mode",action="append",choices=("cold","simple","schema"),required=True)
    parser.add_argument("--repeat",type=int,default=1,choices=range(1,5))
    parser.add_argument("--first-only",action="store_true")
    options=parser.parse_args()
    cases={case["id"]:case for line in DATA.read_text(encoding="utf-8").splitlines()
           if line.strip() for case in [json.loads(line)]}
    data=[cases[key] for key in (CASE_IDS[:1] if options.first_only else CASE_IDS)]
    os.environ["AI_SERVICE_TOKEN"]="consult-stability-synthetic"
    for index in range(1,options.repeat+1):
        for mode in options.mode:
            for retry in range(18):
                entered=False
                try:
                    with take_model_lease(checkout=PROJECT.parent):
                        entered=True
                        result=attempt(mode,index,data)
                    break
                except RuntimeError as exc:
                    if entered or not str(exc).startswith("Another runner holds the shared model lease at ") or retry==17:
                        raise
                    print("GPU lease currently held; waiting 10s",flush=True)
                    sleep(10)
            with (options.out/f"consult-{mode}-{index}.json").open("x",encoding="utf-8") as stream:
                json.dump(result,stream,ensure_ascii=False,indent=2)

if __name__=="__main__":
    main()
