"""Run frozen synthetic CHANGE and CONSULT cases through the v3 edge with a local model."""
from argparse import ArgumentParser
from contextlib import nullcontext
from unittest.mock import patch
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter, sleep

from evaluate_core_quality import DATA, PROJECT, build_change, confirmed, datasets, jsonl, load, run_case
from evaluate_consult import request_for, source
from evaluate_recommend import wire_for
from app.main import app
from fastapi.testclient import TestClient
from model_lease import take_model_lease
from prepare_consult_model import prepare_consult_model
from run_ai import MODEL_TOKENS, model_server
from pipeline import ask_local_json


def extended_cases(fixtures):
    for row in fixtures["change"]:
        req, label = build_change(row)
        req["payload"]["agreement"]["items"][0]["kind"] = "FEATURE"
        yield "change-frozen", req, label
    for index, item in enumerate(fixtures["consult"], 20):
        req = request_for(item, index)
        prefix = f"draft-{req['context']['draft_id']}-"
        for n, (title, text) in enumerate(item["known"], 1):
            sid = prefix + f"item-{n}"
            req["payload"]["known_items"].append({"item_id":f"known-{n}","item_key":f"known_{n}",
                "title":title,"text":text,"kind":"FEATURE","state":"KNOWN","source_ids":[sid]})
            # Exact Java source projection for saved draft items.
            req["sources"].append(source(sid,text,req["context"]["draft_version"]))
        yield "long-consult", req, item


def execute(args):
    fixtures = load(args.fixtures)
    os.environ["AI_SERVICE_TOKEN"] = "cross-model-synthetic"
    started = perf_counter()
    with model_server("vulkan", "balanced", "Vulkan1", context_size=8192, slots=1,
                      model_path=args.model_file) as (port, _):
        ready = round(1000 * (perf_counter() - started), 2)
        token = MODEL_TOKENS[port]
        os.environ.update(AI_LOCAL_MODEL_PORT=str(port), AI_LOCAL_MODEL_TOKEN=token)
        if args.prepare:
            started = perf_counter()
            prepare_consult_model(port, token)
            warm = round(1000 * (perf_counter() - started), 2)
        elif args.generic_warm:
            started = perf_counter()
            schema = {"type":"object","properties":{"ready":{"type":"boolean"}},"required":["ready"]}
            ask_local_json({"ready":True},schema,"Return ready as true.",port,max_tokens=40,timeout=60)
            warm = round(1000 * (perf_counter() - started), 2)
        else:
            warm = None
        cases = list(extended_cases(fixtures))
        if args.of_interest:
            cases = [x for x in cases if x[1]["request_id"] in args.of_interest]
        if args.full:
            frozen = load(DATA/"core-quality-evaluation.json")
            for task in ("CONSULT","CHANGE","COMPARE","REVIEW_GUIDE","RECOMMEND"):
                cases.extend(datasets(task, frozen, DATA/"recommend-stability-holdout.jsonl"))
            cases.extend(("media", *build_change(x)) for x in load(DATA/"change-media-holdout.json"))
        if args.recommend:
            rows = jsonl(args.recommend)
            for row in rows:
                cases.append(("new-recommend-holdout",wire_for(row).model_dump(mode="json"),row))
        disable = patch("followup.compound_display_decision", return_value=None) if args.baseline_display else nullcontext()
        with disable, TestClient(app) as client:
            rows = []
            for split, request, label in cases:
                row = run_case(client, split, request, label)
                rows.append(row)
                print(split,row["task"],row["id"],row["http_status"],row["ms"],flush=True)
    packet = {"model":args.model_file.name if args.model_file else "Qwen3-4B-Instruct-2507 Q4_K_M",
              "startup_http_ready_ms":ready,"prepare_ms":warm,"timeout_seconds":22,
              "fixture_sha256":sha256(args.fixtures.read_bytes()).hexdigest(),"rows":rows}
    with args.report.open("x",encoding="utf-8") as stream:
        json.dump(packet,stream,ensure_ascii=False,indent=2)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures",type=Path,default=DATA/"cross-model-20261214.json")
    parser.add_argument("--report",type=Path,required=True)
    parser.add_argument("--model-file",type=Path)
    parser.add_argument("--recommend",type=Path)
    parser.add_argument("--full",action="store_true")
    parser.add_argument("--prepare",action="store_true")
    parser.add_argument("--generic-warm",action="store_true")
    parser.add_argument("--baseline-display",action="store_true")
    parser.add_argument("--of-interest",action="append")
    args=parser.parse_args()
    for attempt in range(24):
        granted=False
        try:
            with take_model_lease(checkout=PROJECT.parent):
                granted=True
                execute(args)
                return
        except RuntimeError as exc:
            if granted or not str(exc).startswith("Another runner holds the shared model lease at ") or attempt==23:
                raise
            print("GPU lease held, waiting",flush=True)
            sleep(10)


if __name__=="__main__":
    main()
