"""Synthetic-only offline diagnostic for the pinned local Windows Qwen model."""
from pathlib import Path
import argparse, json, os, subprocess, time, secrets
import prepare_local_contract_runtime as rt
import legal_kb as kb
from local_trial_cases import make_case, CASES, TRANSFER_CASE
from legal_search import LegalSearch, load_snapshot
from draft_protocol_v2 import strict_schema_ok
from model_eval import strict_json
from payment_timing import analyze_v5, VERSION


def parse_completion(raw):
    # The Windows completion executable appends its own end-of-generation
    # marker after the JSON object. Preserve original bytes and reject truncation.
    marker = b" [end of text]"
    body = raw.rstrip()
    kb.need(body.endswith(marker),"MISSING_CLI_COMPLETION_MARKER")
    return strict_json(body[:-len(marker)])


class OfflineTrial:
    def __init__(self, run):
        root = Path.home() / "AppData/Local/ttalggak-contract-model-b12925"
        self.model = rt.check_file(root/rt.MODEL_NAME,2497280448,rt.MODEL_SHA)
        archive = rt.check_file(root/rt.ASSET_NAME,25565854,"bb77c3c30e86952e6d049f3ccfea9b87d7c8a68e43f69cd46be1a24930307c55")
        kb.need((root/"cpu").is_dir(),"REQUIRE_INSTALLED_RUNTIME")
        self.exe = rt.install_archive(archive,root/"cpu").parent/"llama-completion.exe"
        self.run = run
        self.attempts = []

    def generate(self,stage,payload,schema,instructions,max_tokens):
        prompt = "<|im_start|>system\n"+instructions+"<|im_end|>\n<|im_start|>user\n"+kb.canonical(payload).decode()+"<|im_end|>\n<|im_start|>assistant\n"
        kb.need(len(prompt.encode()) + len(kb.canonical(schema)) <= 32000, "MODEL_INPUT_TOO_LARGE_NO_TRUNCATION")
        folder = self.run/str(len(self.attempts)+1)
        folder.mkdir()
        (folder/"prompt.txt").write_bytes(prompt.encode())
        (folder/"schema.json").write_bytes(kb.canonical(schema))
        log = {"stage":stage,"promptSha256":rt.hash_file(folder/"prompt.txt"),"status":"STARTED"}
        self.attempts.append(log)
        env = {k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","TEMP","TMP","USERPROFILE","LOCALAPPDATA","PATH"}}
        start=time.monotonic()
        print("OFFLINE",stage,flush=True)
        args = [self.exe,"--offline","-m",self.model,"-c","16384","-ngl","0","-t","8","--temp","0","--seed","103",
                "--no-conversation","--no-display-prompt","--no-escape","--simple-io","--no-context-shift",
                "-f","prompt.txt","-jf","schema.json","-n",str(max_tokens)]
        with (folder/"raw.txt").open("xb") as out,(folder/"runtime.log").open("xb") as err:
            proc=subprocess.run(args,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err,cwd=folder,timeout=240,creationflags=subprocess.CREATE_NO_WINDOW)
        log["elapsedSeconds"]=round(time.monotonic()-start,3)
        log["exit"]=proc.returncode
        kb.need(proc.returncode==0,"LOCAL_PROCESS_ERROR")
        raw=(folder/"raw.txt").read_bytes()
        log["responseSha256"]=rt.hash_file(folder/"raw.txt")
        kb.need(0<len(raw)<=262144,"INVALID_MODEL_RESPONSE_SIZE")
        obj=parse_completion(raw)
        kb.need(strict_schema_ok(obj,schema),"INVALID_MODEL_SCHEMA")
        log["status"]="PARSED_SCHEMA_ONLY"
        return obj


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--case",choices=CASES,default=TRANSFER_CASE)
    p.add_argument("--include-draft-and-semantic",action="store_true")
    args=p.parse_args()
    rt.hardware_gate()
    data=kb.HERE/"data"
    snapshot,asof,articles,_=load_snapshot(data/"snapshot-db.hex",data/"initial-20261221",kb.HERE/"source_plan.json")
    idx=LegalSearch(snapshot,asof,articles)
    run=data/("offline-qwen-"+time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3))
    run.mkdir()
    print(run,flush=True)
    model=OfflineTrial(run)
    basis=make_case(args.case)
    report={"protocolVersion":VERSION,"scope":"SYNTHETIC_OFFLINE_CLI_DEVELOPMENT_ONLY","case":args.case,
            "artifactSha256":rt.MODEL_SHA,"runtime":rt.RELEASE,"snapshotSha256":snapshot,"basisDigest":kb.content_hash(basis),
            "externalApiCalls":0,"externalApiCostUsd":0,"allowCommit":False,"attempts":model.attempts,"stages":{}}
    def save(k,v):
        report["stages"][k]=v
        (run/"partial.json").write_bytes(kb.canonical(report))
    try:
        single=not args.include_draft_and_semantic
        r=analyze_v5(basis,idx,model,single_topic="PAYMENT",targeted=single,legal_only=single,checkpoint=save)
        report.update(status=r["status"],result=r)
    except (kb.Blocked,ValueError,subprocess.TimeoutExpired,OSError) as exc:
        report.update(status="BLOCKED_OFFLINE_TRIAL",error=str(exc) if isinstance(exc,kb.Blocked) else type(exc).__name__)
    finally:
        (run/"report.json").write_bytes(kb.canonical(report))
    print(report["status"],report.get("error",""),flush=True)
    return int(report["status"] not in ("HYBRID_LEGAL_ONLY_REVIEW_REQUIRED","HYBRID_PARTIAL_REVIEW_REQUIRED"))


if __name__=="__main__": raise SystemExit(main())
