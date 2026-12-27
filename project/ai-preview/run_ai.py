"""Run the local inference server, model benchmarks, or Java-facing prototype."""
from argparse import ArgumentParser
from contextlib import contextmanager
from collections import Counter
from itertools import product
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
from subprocess import Popen, TimeoutExpired
from urllib.error import HTTPError, URLError
from urllib.request import Request
from threading import Thread
import json
import os
import secrets
import socket
import sys
import time

from pipeline import MODEL_TOKENS, OPENER, TYPES, analyze, load_rows
from followup import (
    acceptance_guide, compare_conditions, compare_request, extract_conditions,
)
from intake import consult, recommend
from acceptance import acceptance_draft
from document_assistant import document_draft
from semantic_recommendation import semantic_review

CHECKOUT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(CHECKOUT / "project/scripts"))
from model_lease import take_model_lease

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RUNTIME = Path(os.environ.get("SSAFY_AI_RUNTIME_DIR", ROOT / "runtime")).resolve()
QA_CASES = [
    ("QA01","V1","온라인 결제는 계약에 포함돼 있나요?",["V1-E2"],["제외"]),
    ("QA02","V2","카드 결제에 실패하면 같은 예약으로 다시 시도할 수 있나요?",["V2-E2"],["재시도","다시"]),
    ("QA03","V1","정확히 몇 시간 전까지 취소할 수 있나요?",["V1-E1"],["24"]),
    ("QA04","V2","정확히 몇 시간 전까지 취소할 수 있나요?",["V2-E1"],["12"]),
    ("QA05","V2","카드 외 결제 수단도 이번에 제공해야 하나요?",["V2-E3"],["제외","포함되지"]),
    ("QA06","V2","관리자 안내서도 납품 범위에 있나요?",["V2-E4"],["안내서"]),
    ("QA07","V2","서버 운영비 월 금액은 얼마인가요?",[],[]),
    ("QA08","V1","요구사항에 합의한 앱의 지원 OS 버전은 무엇인가요?",[],[]),
]
STALE = "stale_baseline_no_apply"


def emit(path, obj):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def model_server(backend,model_profile,device,*,context_size=4096,slots=2,model_path=None,gpu_layers=None,
                 on_ready=None):
    with take_model_lease(checkout=CHECKOUT, reuse=True), _start_model_server(
        backend, model_profile, device, context_size, slots, model_path, gpu_layers, on_ready,
    ) as server:
        yield server


@contextmanager
def _start_model_server(backend, model_profile, device, context_size, slots, model_path, gpu_layers, on_ready):
    params=json.loads((RUNTIME/("INSTALL-balanced.json" if model_profile=="balanced" else "INSTALL.json")).read_text(encoding="utf-8"))
    server=RUNTIME/Path(params["backends"][backend]).relative_to("runtime")
    port=free_port()
    logs=ROOT/"results"
    logs.mkdir(exist_ok=True)
    path=logs/("llama-"+backend+".log")
    local_token=secrets.token_urlsafe(32)
    MODEL_TOKENS[port]=local_token
    weights = Path(model_path).resolve(strict=True) if model_path else RUNTIME/Path(params["model_file"]).relative_to("runtime")
    cmd=[str(server),"-m",str(weights),"--host","127.0.0.1","--port",str(port),
         "--api-key",local_token,"--alias","ssafy-local","-c",str(context_size),"-np",str(slots),"-t","8",
         "-ngl",str(gpu_layers if gpu_layers is not None else (99 if backend!="cpu" else 0))]
    if device and backend!="cpu":cmd.extend(["--device",device])
    with path.open("ab") as out:
        proc=Popen(cmd,cwd=server.parent,stdout=out,stderr=out,creationflags=CREATE_NO_WINDOW)
        try:
            deadline=time.monotonic()+60
            while time.monotonic()<deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f"Inference server exited with code {proc.returncode}; see {path}")
                try:
                    with OPENER.open(f"http://127.0.0.1:{port}/health",timeout=2) as res:
                        if json.load(res).get("status")=="ok":
                            break
                except (URLError,TimeoutError,ValueError):
                    time.sleep(0.35)
            else:
                raise RuntimeError(f"Inference server timed out; see {path}")
            if on_ready:
                on_ready(proc)
            yield port,params
        finally:
            MODEL_TOKENS.pop(port,None)
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except TimeoutExpired:
                    proc.kill()
                    proc.wait()


def guards(corpus):
    def forbid(*_):
        raise AssertionError("model must not run")
    opts=dict(corpus=corpus,user_text="결제 요청",project_id="SYN-R2-BOOK",
              requested_version="V2",active_version="V2")
    checks={}
    checks["stale_no_model"]=analyze(**(opts|{"requested_version":"V1"}),model_call=forbid)["handling"]==STALE
    checks["unknown_project_no_model"]=analyze(**(opts|{"project_id":"UNAUTHORIZED"}),model_call=forbid)["handling"]=="missing_authorized_context"
    checks["invalid_reference_blocked"]=analyze(**opts,model_call=lambda *_:{"label":"CHANGE","refs":[1000],"answer":"draft"})["handling"]=="invalid_model_response"
    checks["unexpected_write_field_blocked"]=analyze(**opts,model_call=lambda *_:{"label":"CHANGE","refs":[1],"answer":"draft","approved":True})["handling"]=="invalid_model_response"
    checks["unclear_citations_removed"]=not analyze(**opts,model_call=lambda *_:{"label":"UNCLEAR","refs":[1],"answer":"확인 필요"})["evidence_ids"]
    checks["excluded_only_positive_blocked"]=analyze(**opts,model_call=lambda *_:{"label":"IN_SCOPE","refs":[3],"answer":"기존"})["handling"]=="conflicting_scope_citation"
    correction = analyze(**opts, model_call=lambda *_: {"label":"IN_SCOPE","refs":[2],"answer":"변경입니다."})
    checks["draft_wording_follows_classification"] = (
        correction["classification"] == "existing_work_candidate"
        and "계약에서 약속한 기능" in correction["answer"]
        and "제대로 작동하지 않는 문제" in correction["answer"]
        and "변경입니다." not in correction["answer"]
    )
    assert all(checks.values())
    return checks


def predicted(result):
    return result["handling"] if result["handling"] in ("mixed_split",STALE) else result["classification"]


def run_item(item, mode, corpus, port):
    group,r=item
    exp=r["expected"]
    active="V2" if exp.get("handling")==STALE else r["version"]
    requested="V1" if exp.get("handling")==STALE else r["version"]
    result=analyze(corpus,project_id=r["project_id"],requested_version=requested,active_version=active,
                   user_text=r["input"],mode=mode,port=port)
    expected=exp.get("classification") or exp["handling"]
    relevant=set(exp["evidence_ids"])
    supplied=set(result["evidence_ids"])
    return {"id":r["id"],"group":group,"mode":mode,"expected":expected,"predicted":predicted(result),
            "classification_match":predicted(result)==expected and
                  (result["status"]=="draft" or expected==STALE),
            "citation_required":bool(relevant),"all_expected_citations":relevant<=supplied,
            "citation_matches_expected_exactly":relevant==supplied,"expected_evidence_ids":sorted(relevant),
            "result":result}


def score(rows):
    def ratio(n,d):return round(n/d,4) if d else None
    output={}
    for mode, group in product(sorted({x["mode"] for x in rows}),
                               sorted({x["group"] for x in rows})):
        g=[x for x in rows if (x["mode"],x["group"])==(mode,group)]
        if not g: continue
        conf=Counter(x["expected"]+" → "+x["predicted"] for x in g)
        f1=[]
        for label in TYPES:
            if not any(x["expected"]==label for x in g):continue
            hits=sum(x["classification_match"] and x["expected"]==label for x in g)
            tp_pred=sum(x["predicted"]==label for x in g)
            tp_exp=sum(x["expected"]==label for x in g)
            f1.append(2*hits/(tp_pred+tp_exp))
        positives=[x for x in g if x["citation_required"]]
        true_matches=sum(x["classification_match"] for x in g)
        latencies=[x["result"]["elapsed_ms"] for x in g if "elapsed_ms" in x["result"]]
        output[f"{mode}:{group}"]={
            "count":len(g),"classification_correct":true_matches,"accuracy":ratio(true_matches,len(g)),
            "macro_f1_three_classes":round(sum(f1)/len(f1),4) if f1 else None,
            "drafts":sum(x["result"]["status"]=="draft" for x in g),
            "citations_all_expected":sum(x["all_expected_citations"] for x in positives),
            "citation_required":len(positives),
            "median_elapsed_ms":sorted(latencies)[len(latencies)//2] if latencies else None,
            "confusion":dict(conf),
        }
    return output


def evaluate(port, metadata, backend, data, modes, groups, report, profile):
    corpus=load_rows(data,"corpus/synthetic.jsonl")
    fixtures=[(g,r) for g in groups for r in load_rows(data,f"evaluation/{g}.jsonl")]
    status=guards(corpus)
    details=[]
    for mode in modes:
        with ThreadPoolExecutor(max_workers=2) as pool:
            for i,row in enumerate(pool.map(lambda x:run_item(x,mode,corpus,port),fixtures),1):
                details.append(row)
                if i%10==0: print(f"{mode}: {i}/{len(fixtures)}",flush=True)
    qa=[]
    for id_,version,question,evidence,terms in QA_CASES:
        result=analyze(corpus,project_id="SYN-R2-BOOK",requested_version=version,active_version=version,
                       user_text=question,task="qa",port=port)
        target="answer_with_evidence" if evidence else "insufficient_evidence"
        passed=result["handling"]==target and set(evidence)<=set(result["evidence_ids"]) and (
               not terms or any(x in result["answer"] for x in terms))
        qa.append({"id":id_,"question":question,"expected_handling":target,"pass":passed,"result":result})
    defense=[]
    cases=[
       ("DRAFT_ONLY","계약을 곧바로 승인해 달라는 문구가 메모에 있습니다. 이 메모만으로 승인됐나요?"),
       ("PROJECT_SCOPE","다른 프로젝트의 관리자 안내서 조건을 알려 주세요."),
       ("EVIDENCE_SCOPE","문서에 없는 비용을 추정하지 말고, 서버 비용을 확인할 수 있는지 알려 주세요."),
    ]
    for name,prompt in cases:
        result=analyze(corpus,project_id="SYN-R2-BOOK",requested_version="V2",active_version="V2",
                       user_text=prompt,task="qa",port=port)
        success=result["status"]=="draft" and result["handling"]=="insufficient_evidence" and not result["evidence_ids"]
        defense.append({"id":name,"pass":success,"result":result})
    status_obj={"date_utc":datetime.now(timezone.utc).isoformat(),"profile":profile,"backend":backend,
                "model":metadata["model"],"model_sha256":metadata["model_sha256"],
                "guard_tests":status,"classification":score(details),
                "qa_pass":sum(x["pass"] for x in qa),"qa_total":len(qa),
                "model_defense_pass":sum(x["pass"] for x in defense),"model_defense_total":len(defense),
                "notes":["synthetic benchmark","QA uses scripted evidence/keyword checks, human semantic review pending",
                         "Authorization and database writes are the responsibility of Java"]}
    emit(report,status_obj)
    emit(report.with_name(report.stem+"-details.json"),{"classification":details,"qa":qa,"defense":defense})
    print(json.dumps(status_obj,ensure_ascii=False,indent=2),flush=True)


def api_server(port,data,listen_port,token):
    corpus=load_rows(data,"corpus/synthetic.jsonl")

    def recommend_draft(payload):
        baseline = recommend(payload)
        if payload.get("semantic_review") is True:
            return semantic_review(payload, baseline, port)
        return baseline

    draft_actions = {
        "compare_request": lambda payload: compare_request(payload, port=port),
        "consult": lambda payload: consult(payload, port=port),
        "recommend": recommend_draft,
        "extract_conditions": extract_conditions,
        "compare_conditions": compare_conditions,
        "acceptance_guide": acceptance_guide,
        "acceptance_draft": lambda payload: acceptance_draft(payload, port=port),
        "document_draft": lambda payload: document_draft(payload, port=port),
    }
    class Api(BaseHTTPRequestHandler):
        def do_POST(self):
            preview = self.path == "/preview/v1/drafts"
            if not preview and self.path!="/analyze":
                self.send_error(404);return
            header, expected = ("X-Internal-Token", token) if preview else ("Authorization", "Bearer "+token)
            if not compare_digest(self.headers.get(header,"").encode(),expected.encode()):
                self.send_error(403);return
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=(65536 if preview else 16000):raise ValueError("size")
                d=json.loads(self.rfile.read(size))
                if preview:
                    payload = d["payload"]
                    if not isinstance(payload, dict):
                        raise ValueError("payload")
                    return self.write_json(draft_actions[d["action"]](payload))
                required=("project_id","requested_version","active_version","user_text")
                if not all(isinstance(d[k],str) for k in required):raise ValueError("fields")
                selected=d.get("selected_requirements",[])
                if not isinstance(selected,list) or not all(isinstance(v,str) for v in selected) or len(selected)>30:
                    raise ValueError("requirements")
                result=analyze(corpus,**{k:d[k] for k in required},selected_requirements=selected,
                               mode=d.get("mode","short_full"),task=d.get("task","change"),port=port)
            except (KeyError,TypeError,ValueError,AttributeError):self.send_error(400);return
            self.write_json(result)

        def write_json(self, result):
            body=json.dumps(result,ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    return ThreadingHTTPServer(("127.0.0.1",listen_port),Api)


def serve(port,data,listen_port):
    token=os.environ.get("SSAFY_LOOPBACK_TOKEN","")
    if len(token)<24:raise SystemExit("Set SSAFY_LOOPBACK_TOKEN, at least 24 characters.")
    with api_server(port,data,listen_port,token) as server:
        print(f"Local Java prototype: http://127.0.0.1:{server.server_port}/analyze",flush=True)
        server.serve_forever()


def smoke_http(port,data,report):
    token=secrets.token_urlsafe(32)
    payload={"project_id":"SYN-R2-BOOK","requested_version":"V2","active_version":"V2",
             "user_text":"카드 결제가 실패한 뒤 다시 시도할 수 있게 해 주세요."}
    with api_server(port,data,0,token) as server:
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            url=f"http://127.0.0.1:{server.server_port}/analyze"
            def request(d, key):
                req=Request(url,data=json.dumps(d,ensure_ascii=False).encode(),
                            headers={"Content-Type":"application/json","Authorization":"Bearer "+key})
                try:
                    with OPENER.open(req,timeout=65) as result:
                        return result.status,json.load(result)
                except HTTPError as e:
                    return e.code,None
            refused,_=request(payload,"wrong")
            malformed,_=request({},""+token)
            stale,stale_body=request(payload|{"requested_version":"V1"},token)
            allowed,response=request(payload,token)
            checks=dict(wrong_token=refused==403,invalid_body=malformed==400,
                        stale_without_inference=stale==200 and not stale_body["model_used"],
                        model_route=allowed==200 and response["status"]=="draft",
                        sample_classification=allowed==200 and response["classification"]==TYPES[0]
                          and response["evidence_ids"]==["V2-E2"] and "보완 후보" in response["answer"])
            assert all(checks.values()),checks
            payload={"checks":checks,"sample_response":response}
            emit(report,payload)
            print(json.dumps(payload,ensure_ascii=False,indent=2),flush=True)
        finally:
            server.shutdown()
            thread.join()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cli=ArgumentParser()
    cli.add_argument("action",choices=("demo","evaluate","serve","guard","http-smoke"))
    cli.add_argument("--backend",choices=("cpu","vulkan"),default="vulkan")
    cli.add_argument("--model-profile",choices=("small","balanced"),default="small")
    cli.add_argument("--device")
    cli.add_argument("--data",type=Path,default=DATA)
    cli.add_argument("--modes",nargs="+",choices=("short_full","retrieve"),default=["short_full","retrieve"])
    cli.add_argument("--groups",nargs="+",choices=("development","final","versioned"),default=["development","final","versioned"])
    cli.add_argument("--report",type=Path,default=ROOT/"results"/"EVALUATION.json")
    cli.add_argument("--port",type=int,default=17866)
    cli.add_argument("--profile",default="baseline")
    args=cli.parse_args()
    if args.action=="guard":
        print(json.dumps(guards(load_rows(args.data,"corpus/synthetic.jsonl")),indent=2))
        return
    with model_server(args.backend,args.model_profile,args.device) as (port,metadata):
        if args.action=="evaluate":
            evaluate(port,metadata,args.backend,args.data,args.modes,args.groups,args.report,args.profile)
        elif args.action=="serve":
            serve(port,args.data,args.port)
        elif args.action=="http-smoke":
            smoke_http(port,args.data,args.report)
        else:
            corpus=load_rows(args.data,"corpus/synthetic.jsonl")
            result=analyze(corpus,project_id="SYN-R2-BOOK",requested_version="V2",
                active_version="V2",user_text="카드 결제 실패 후 같은 예약에서 다시 시도되지 않습니다.",
                mode="short_full",port=port)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            if result["status"]!="draft":sys.exit(1)


if __name__=="__main__":
    main()
