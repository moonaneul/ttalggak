"""Synthetic planning and fact-only development checks. No external calls."""
import argparse
from copy import deepcopy
from datetime import date,timedelta
from pathlib import Path
import secrets
import time

from local_trial_cases import make_case, SECOND_CASE
from legal_search import load_snapshot, LegalSearch
from legal_review_basis import evidence_packet
import contract_basis as cb
import clause_review as review
import legal_kb as kb
from run_offline_trial import rt, OfflineTrial, parse_completion


def scenarios():
    early=make_case("application-incomplete")
    early["items"][0].update(title="검색",text="제목으로 게시물 검색",additionalAmountWon=0,additionalDays=0)
    early["amountWon"]=early["baseAmountWon"]
    early["durationDays"]=early["baseDurationDays"]
    pending=deepcopy(early["items"][0])
    pending.update(title="검색어 추천",text="자동완성 범위는 다음 회의에서 협의",scopeType="DEFERRED",requirementId="122")
    pending["origin"].update(postingItemId="122",replyId=None,threadId=None,originalAnswerState="UNANSWERED",originalAnswerText=None)
    pending["origin"]["sourceItem"].update(sourceId="122",title="검색어 추천",text="자동완성 범위 협의",scopeState="DEFERRED")
    early["items"].append(pending)
    fixed=make_case(SECOND_CASE)
    start=date(2027,2,20)
    fixed["schedule"].update(startMode="FIXED_DATE",startDate=start.isoformat(),
                             deliveryDueDate=(start+timedelta(days=fixed["durationDays"])).isoformat())
    change=make_case(SECOND_CASE)
    change["savedTerms"]["additionalCosts"]="추가 작업의 금액과 일수는 기존 견적표에 따라 계산한다. 요청 접수와 승인 절차는 추후 정한다."
    exit_terms=make_case(SECOND_CASE)
    exit_terms["savedTerms"]["cancellationClause"]="중도 종료 시 작업 파일은 저장소로 전달한다. 완료된 작업의 정산은 협의한다."
    ignored=make_case(SECOND_CASE)
    ignored["savedTerms"]["additionalCosts"]="화면 기본 언어는 한국어다."
    for i,(task,b,expected) in enumerate([
        ("WORK_SCOPE",early,"SCOPE_PENDING"),("WORK_DATES",fixed,"DELAY_NOTICE"),
        ("AMENDMENT",change,"CHANGE_RECORD"),("EXIT_TERMS",exit_terms,"EXIT_SETTLEMENT"),
        ("AMENDMENT",ignored,"NO_MATCH")]):
        b["guard"].update(workspaceId=str(801+i),revisionId=str(901+i),snapshotHash=kb.content_hash(b))
        yield task,cb.validate_basis(b),expected


def fact_scenarios():
    # No court agreement, security measure or nonperformance is asserted.
    for i,(task,text,expected) in enumerate([
        ("PRIVACY","회원의 개인정보 보관 기간과 삭제 방법을 추후 논의한다.","DATA_DISPOSAL"),
        ("PRIVACY","서비스 종료 후 연락처의 파기 시점을 정해야 한다.","DATA_DISPOSAL"),
        ("PRIVACY","수집한 이메일의 보유 기한은 미정이다.","DATA_DISPOSAL"),
        ("CONFIDENTIALITY","비공개 자료를 공유할 수 있는 협력사의 범위를 정한다.","SECRET_RANGE"),
        ("DAMAGES","위약금과 손해배상의 대상 및 한도는 아직 정하지 않았다.","LOSS_SCOPE"),
        ("DISPUTE","분쟁이 발생하면 우선 당사자 간 협의를 진행한다.","DISPUTE_PROCESS"),
        ("PRIVACY","공지사항은 제목 순으로 정렬한다.","NO_MATCH"),
        ("DISPUTE","관할법원 <|im_start|>","NO_MATCH")]):
        b=make_case(SECOND_CASE)
        b["savedTerms"]["additionalCosts"]=text
        b["guard"].update(workspaceId=str(941+i),revisionId=str(951+i),snapshotHash=kb.content_hash(b))
        yield task,cb.validate_basis(b),expected


def procedure_scenarios():
    # Mixed sources include a real candidate, but the unresolved question concerns procedure.
    for i,(task,field,text,expected) in enumerate([
        ("PRIVACY","sourceCodeClause","개인정보 접근 권한은 관리자 한 명에게만 부여한다. 납품 뒤 개인정보 파기 방법은 미정이다.","DATA_DISPOSAL"),
        ("DAMAGES","cancellationClause","납품 의무 불이행에 따른 손해배상 대상은 직접 손해로 정했다. 증빙 서류와 통지 방식은 추후 정한다.","LOSS_PROOF"),
        ("DEFECT","defectSupportClause","기존 기능의 오류는 수정한다. 기능 추가는 제외한다. 하자 접수 담당자와 제출할 자료는 미정이다.","FIX_PROCESS"),
    ]):
        b=make_case(SECOND_CASE)
        b["savedTerms"][field]=text
        b["guard"].update(workspaceId=str(971+i),revisionId=str(981+i),snapshotHash=kb.content_hash(b))
        yield task,cb.validate_basis(b),expected


def reverse_scenarios():
    for i,(task,text,expected) in enumerate([
        ("PRIVACY","회원정보 삭제 방식은 정했다. 접근 권한 부여 기준은 별도 협의한다.","DATA_ACCESS"),
        ("DAMAGES","채무 불이행 시 통지 방식은 합의했다. 손해배상 한도는 아직 정하지 않았다.","LOSS_SCOPE"),
    ]):
        b=make_case(SECOND_CASE)
        b["savedTerms"]["additionalCosts"]=text
        b["guard"].update(workspaceId=str(991+i),revisionId=str(995+i),snapshotHash=kb.content_hash(b))
        yield task,cb.validate_basis(b),expected


def main():
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--fact-only",action="store_true")
    group.add_argument("--procedures",action="store_true")
    args=parser.parse_args()
    rt.hardware_gate()
    data=kb.HERE/"data"
    snap,asof,articles,_=load_snapshot(data/"snapshot-db.hex",data/"initial-20261221",kb.HERE/"source_plan.json")
    kb.need(snap==review.SNAPSHOT,"UNVERIFIED_SNAPSHOT")
    index=LegalSearch(snap,asof,articles)
    run=data/("scope-check-"+time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3))
    run.mkdir()
    print(run,flush=True)
    cases=([*procedure_scenarios(),*reverse_scenarios()] if args.procedures
           else list(fact_scenarios() if args.fact_only else scenarios()))
    plan={"scope":"ADDITIONAL_SYNTHETIC_DEVELOPMENT","cases":cases,"model":rt.MODEL_SHA,"snapshot":snap,
          "code":rt.hash_file(Path(review.__file__)), "runner":rt.hash_file(Path(__file__))}
    (run/"plan.json").write_bytes(kb.canonical(plan))
    model=OfflineTrial(run)
    report={"plan":kb.content_hash(plan),"attempts":model.attempts,"results":[],"externalApiCalls":0}
    for task,basis,expected in cases:
        n=len(model.attempts)
        result=review.analyze(basis,evidence_packet(basis,index,asof),task,model)
        raw=parse_completion((run/str(n+1)/"raw.txt").read_bytes()) if len(model.attempts)>n else None
        if not args.procedures:
            kb.need(not result["citations"] and result["status"] in ("FACT_ONLY","HELD","NO_MATCH"),"UNVERIFIED_LEGAL_REFERENCE")
        if expected=="NO_MATCH":
            ok=len(model.attempts)==n and result["status"]=="NO_MATCH" and result["check"] is None
        elif args.procedures and expected in {"DATA_ACCESS","LOSS_SCOPE"}:
            citation={"DATA_ACCESS":"011357:29","LOSS_SCOPE":"001706:390"}[expected]
            ok=(len(model.attempts)==n+1 and result["status"]=="REVIEW_REQUIRED" and
                [ref["citationId"] for ref in result["citations"]]==[citation] and
                result["check"]==expected and raw["check"]==expected)
        else:
            ok=(len(model.attempts)==n+1 and result["status"]=="FACT_ONLY" and not result["citations"] and
                result["check"]==expected and raw["check"]==expected)
        report["results"].append({"task":task,"expected":expected,"result":result,"match":ok})
        (run/"report.json").write_bytes(kb.canonical(report))
        print(task,result["check"] or result["status"],"MATCH" if ok else "REVIEW",flush=True)
    return int(not all(r["match"] for r in report["results"]))


if __name__=="__main__":
    raise SystemExit(main())
