"""Experimental Korean same-object backfill for comparison with the current recommendation."""
import json
from pathlib import Path
import re
import sys
from time import sleep
import unicodedata
from unittest.mock import patch

from evaluate_core_quality import DATA, PROJECT, jsonl, run_case
from evaluate_recommend import score, wire_for
from app import recommend_v3 as recommend
from app.main import app
from fastapi.testclient import TestClient
from model_lease import take_model_lease
from run_ai import MODEL_TOKENS, model_server
from pipeline import ask_local_json
import os

current = recommend.search_alternative

def triples(text):
    words = re.findall(r"[a-z0-9가-힣]+", unicodedata.normalize("NFKC", text).casefold())
    terms = [recommend.PARTICLE.sub("", x) if len(x)>2 else x for x in words]
    return set(zip(terms, terms[1:], terms[2:]))

def narrower(pairs, ranked):
    old = current(pairs, ranked)
    if old is not None:
        return old
    if len(ranked) >= 5 or not any(direct for _, pairs in ranked for _, direct in pairs.values()):
        return None
    selected = {member for member, _ in ranked}
    eligible = [pair for pair in pairs if pair.evidence.member_id not in selected and pair.score > 0
                and recommend.IMPLEMENTED.search(pair.excerpt) and not recommend.PLANNED.search(pair.excerpt)
                and len(recommend.anchor_terms(pair.item.text) & recommend.anchor_terms(pair.excerpt)) >= 2
                and triples(pair.item.text) & triples(pair.excerpt)]
    return max(eligible, key=lambda pair: pair.score, default=None)

def run(out, new):
    packets={}
    os.environ["AI_SERVICE_TOKEN"]="recommend-cross-model-synthetic"
    with model_server("vulkan","balanced","Vulkan1",context_size=8192,slots=1) as (port,_):
        os.environ.update(AI_LOCAL_MODEL_PORT=str(port),AI_LOCAL_MODEL_TOKEN=MODEL_TOKENS[port])
        schema={"type":"object","properties":{"ready":{"type":"boolean"}},"required":["ready"]}
        ask_local_json({"ready":True},schema,"Return ready as true.",port,max_tokens=40,timeout=60)
        archives={"development":DATA/"recommend-development.jsonl","regression":DATA/"recommend-validation.jsonl",
                  "previous-holdout":DATA/"recommend-stability-holdout.jsonl","new-holdout":new}
        with TestClient(app) as client:
            for split,path in archives.items():
                rows=[]
                for case in jsonl(path):
                    req=wire_for(case).model_dump(mode="json")
                    row={"id":case["id"],"grades":case["grades"]}
                    for mode, chooser in (("current",current),("trial",narrower)):
                        with patch.object(recommend,"search_alternative",chooser):
                            packet=run_case(client,split,req,case)
                        row[mode]=[r["id"] for r in packet["checks"]] if packet["http_status"]==200 else []
                        row[mode+"_packet"]=packet
                    rows.append(row)
                packets[split]={"metrics":{mode:score(rows,mode) for mode in ("current","trial")},"rows":rows}
                print(split,packets[split]["metrics"],flush=True)
    with out.open("x",encoding="utf-8") as stream:
        json.dump(packets,stream,ensure_ascii=False,indent=2)

if __name__=="__main__":
    out,new=map(Path,sys.argv[1:])
    for i in range(24):
        held=False
        try:
            with take_model_lease(checkout=PROJECT.parent):
                held=True
                run(out,new)
            break
        except RuntimeError as exc:
            if held or not str(exc).startswith("Another runner holds the shared model lease at ") or i==23:
                raise
            print("GPU lease held; waiting",flush=True)
            sleep(10)
