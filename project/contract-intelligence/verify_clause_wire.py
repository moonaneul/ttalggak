"""Offline synthetic integration fixture for Java and Vue. No live HTTP or database."""
import json
import secrets
import time
import uuid
import clause_review as cr
import contract_transport as wire
import legal_kb as kb
from local_trial_cases import make_case, TRANSFER_CASE
from legal_search import LegalSearch, load_snapshot
from payment_jobs import PaymentJobs
from run_offline_trial import OfflineTrial, rt

# Development expectations written before inference, not an independent quality score.
EXPECTED = {"IP_TRANSFER":{"TRANSFER_INTENT"}, "IP_LICENSE":{"LICENSE_INTENT"},
            "DEFECT":{"FIX_SCOPE"}, "ACCEPTANCE":{"CHECK_METHOD","CHECK_RESULT"},
            "WORK_SCOPE":{"SCOPE_OUTPUT"}, "WORK_DATES":{"CONFIRM_START"},
            "AMENDMENT":{"EXTRA_COST","CHANGE_RECORD"}, "EXIT_TERMS":{"EXIT_HANDOVER","EXIT_SETTLEMENT"},
            "PRIVACY":{"DATA_ACCESS","DATA_DISPOSAL"}, "CONFIDENTIALITY":{"SECRET_RANGE","SECRET_RETURN"},
            "DAMAGES":{"LOSS_SCOPE","LOSS_PROOF"}, "DISPUTE":{"COURT_RECORD","COURT_SCOPE"}}


def extended_case():
    b=make_case(TRANSFER_CASE)
    terms=b["savedTerms"]
    terms["sourceCodeClause"]+=". 전달 시 개인정보 접근 권한과 보호조치는 별도 협의한다. 비밀자료의 반환과 폐기 절차는 미정이다."
    terms["defectSupportClause"]+=". 계약 불이행에 따른 손해배상 범위는 추가로 정한다."
    terms["cancellationClause"]+=". 분쟁 발생 시 관할법원에 대한 합의는 별도 문서로 남긴다."
    b["guard"].update(workspaceId="911",revisionId="912",snapshotHash=kb.content_hash(terms))
    return b


class LocalModel(OfflineTrial):
    def preflight(self):
        kb.need(self.exe.is_file() and len(self.attempts)<len(EXPECTED),"TRIAL_LIMIT")


def main():
    rt.hardware_gate()
    data=kb.HERE/"data"
    snap,date,articles,_=load_snapshot(data/"snapshot-db.hex",data/"initial-20261221",kb.HERE/"source_plan.json")
    kb.need(snap==cr.SNAPSHOT,"UNVERIFIED_SNAPSHOT")
    index=LegalSearch(snap,date,articles)
    run=data/("clause-wire-"+time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3))
    run.mkdir()
    print(run,flush=True)
    basis=extended_case()
    model=LocalModel(run)
    jobs=PaymentJobs(lambda:model,clauses_enabled=True)

    def invoke(op):
        req={"schemaVersion":wire.SCHEMA,"requestId":str(uuid.uuid4()),"task":wire.TASK,
             "operation":op,"asOfKst":date,"basis":basis}
        res=json.loads(wire.execute(kb.canonical(req),kb.content_hash(req),index,jobs))
        return {"request":req,"response":res}

    report={"preview":invoke("PREVIEW_ONLY"),"case":"extended-clauses-development","protocol":cr.VERSION,
            "scope":"LOCAL_CLI_SYNTHETIC_WIRE_ONLY","attempts":model.attempts,"model":rt.MODEL_SHA,
            "externalApiCalls":0,"reviews":{},"issues":[]}
    try:
        for task in EXPECTED:
            started=invoke(task+"_START")
            jobs.running.result(timeout=250)
            final=invoke(task+"_POLL")
            r=final["response"]["clauseReview"]
            report["reviews"][task]={"started":started,"final":final}
            expected_status = "FACT_ONLY" if cr.RULES[task][2] is None or r["check"] in {
                "DATA_DISPOSAL","LOSS_PROOF","FIX_PROCESS"} else "REVIEW_REQUIRED"
            if r["check"] not in EXPECTED[task] or r["status"]!=expected_status or (expected_status=="FACT_ONLY" and r["citations"]):
                report["issues"].append(task)
            print(task,r["status"],r["check"],flush=True)
            (run/"partial.json").write_bytes(kb.canonical(report))
        kb.need(len(model.attempts)==len(EXPECTED),"UNEXPECTED_ATTEMPTS")
        (run/"wire.json").write_bytes(kb.canonical(report))
        return int(bool(report["issues"]))
    finally:
        jobs.close()


if __name__=="__main__":
    raise SystemExit(main())
