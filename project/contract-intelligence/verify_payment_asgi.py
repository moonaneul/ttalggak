"""Use pinned Qwen CLI and real FastAPI ASGI handlers, synthetic case only, no TCP."""
import argparse, asyncio, json, secrets, time, uuid
from pathlib import Path
import contract_api
import legal_kb as kb
import contract_transport as wire
from payment_jobs import PaymentJobs
from local_trial_cases import SECOND_CASE, make_case
from legal_search import LegalSearch, load_snapshot
from run_offline_trial import OfflineTrial
from prepare_local_contract_runtime import MODEL_SHA, RELEASE
from payment_timing import VERSION


class CaseModel(OfflineTrial):
    def preflight(self):
        kb.need(self.exe.is_file() and not self.attempts,"OFFLINE_CASE_ONE_INFERENCE_ONLY")


async def main(direct=False):
    data=kb.HERE/"data"
    snap,date,articles,_=load_snapshot(data/"snapshot-db.hex",data/"initial-20261221",kb.HERE/"source_plan.json")
    index=LegalSearch(snap,date,articles)
    run=data/(("wire-payment-" if direct else "asgi-payment-")+time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3))
    run.mkdir()
    basis=make_case(SECOND_CASE)
    kb.need(kb.content_hash(basis)=="6512613e1432ec8923e11f183720495c6440d9767e7c90441844ca98b5a2af46","CASE_CHANGED")
    print(run,flush=True)
    model=CaseModel(run)
    jobs=PaymentJobs(lambda:model)
    token=secrets.token_urlsafe(32)
    app=contract_api.build_app(token,index,jobs)
    async def invoke(operation):
        request={"schemaVersion":wire.SCHEMA,"requestId":str(uuid.uuid4()),"task":wire.TASK,"operation":operation,
                 "asOfKst":date,"basis":basis}
        body=kb.canonical(request)
        if direct:
            wire.authenticate(token,token)
            response=json.loads(wire.execute(body,kb.content_hash(request),index,jobs))
            return {"request":request,"response":response}
        path="/internal/contract-intelligence/v1/preview"
        scope={"type":"http","asgi":{"version":"3.0"},"http_version":"1.1","method":"POST","scheme":"http",
               "path":path,"raw_path":path.encode(),"query_string":b"","client":("127.0.0.1",40100),"server":("127.0.0.1",8097),
               "headers":[(b"content-type",b"application/json"),(b"x-contract-token",token.encode()),
                          (b"x-request-sha256",kb.content_hash(request).encode())]}
        sent=[]
        async def receive(): return {"type":"http.request","body":body,"more_body":False}
        async def send(message): sent.append(message)
        await app(scope,receive,send)
        response=json.loads(b"".join(m.get("body",b"") for m in sent))
        kb.need(sent[0]["status"]==200,response.get("code","ASGI_FAILED"))
        return {"request":request,"response":response}

    try:
        preview=await invoke("PREVIEW_ONLY")
        started=await invoke("PAYMENT_START")
        kb.need(started["response"]["paymentReview"]["status"]=="RUNNING","NOT_RUNNING")
        kb.need((await invoke("PAYMENT_START"))["response"]["paymentReview"]["status"]=="RUNNING","DUPLICATE_START")
        for _ in range(125):
            if direct: time.sleep(2)
            else: await asyncio.sleep(2)
            final=await invoke("PAYMENT_POLL")
            if final["response"]["paymentReview"]["status"]!="RUNNING": break
        review=final["response"]["paymentReview"]
        kb.need(len(model.attempts)==1 and review["status"]!="RUNNING","ATTEMPTS_OR_TIMEOUT")
        (run/"wire.json").write_bytes(kb.canonical({"preview":preview,"started":started,"final":final,
             "case":SECOND_CASE,"scope":"WIRE_SYNTHETIC_CLI_ONLY" if direct else "ASGI_SYNTHETIC_CLI_ONLY","attempts":model.attempts,"model":MODEL_SHA,
             "release":RELEASE,"protocol":VERSION,"externalInferenceCostUsd":0}))
        print(review,flush=True)
    finally: jobs.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--wire-only",action="store_true")
    if parser.parse_args().wire_only:
        # The wire-only path contains no asynchronous suspension or socket use.
        coroutine=main(direct=True)
        try: coroutine.send(None)
        except StopIteration: pass
        else: raise RuntimeError("Unexpected suspension")
    else:
        asyncio.run(main())
