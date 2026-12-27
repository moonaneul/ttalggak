"""One explicitly approved, bounded synthetic development experiment.

Only the frozen 2026-12-21 plan is accepted. Run locally with a separately
authorized Default project API key in OPENAI_API_KEY; never print the key.
No real contract or legal corpus, no shared AI gateway edits, no retries,
alternative models, tools, or automatic resumption. User reconciles billed
cost against the account dashboard after the run.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

import legal_kb as kb
import model_eval as me

PLAN_SHA = "49262f44b1568e8b4ecd00a9e0f209e40434b8eae6e181ff3cb74727298b4707"
PLAN_PATH = kb.HERE / "data" / "model-eval-plan-20261221.json"
RUN_DIR = kb.HERE / "data" / "model-run-20261221"
RETRY_DIR = kb.HERE / "data" / "model-run-20261221-retry1"
FIRST_AUTH_FAILURE_SHA = "35c0a9f94420742b1f2dbba48c889fe28110874952f71c525798551fbc6dfdb4"
RUN_CAP = Decimal("0.25")
CONTRACT_CAP = Decimal("5.00")
MODEL_ENDPOINT = "https://api.openai.com/v1/models/"
MAX_RESPONSE = 262144


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def money(s, code):
    try: d = Decimal(s)
    except (InvalidOperation, ValueError, TypeError): raise kb.Blocked(code) from None
    kb.need(d.is_finite() and Decimal(0) <= d <= Decimal("1000000"), code)
    return d


def confirmed_plan(path=PLAN_PATH):
    raw = path.read_bytes()
    kb.need(kb.digest(raw) == PLAN_SHA, "PLAN_SHA_MISMATCH")
    plan = json.loads(raw)
    kb.need(kb.canonical(me.build_plan()) == raw and plan["call_count"] == 18, "PLAN_OR_SOURCE_CHANGED")
    return plan


def reserve_cost(model, input_tokens, output_tokens):
    # Conservative planning allowance: no cache discount; up to 25% extra
    # input/cache-write price and 10% regional margin. Standard service tier.
    # This remains a planning bound, not an account-provider billing hard cap.
    ir, orate = me.MODELS[model]
    return (Decimal(input_tokens) * ir * Decimal("1.25") + Decimal(output_tokens) * orate) * Decimal("1.10") / Decimal(1_000_000)


def nominal_cost(model, input_tokens, output_tokens):
    ir, orate = me.MODELS[model]
    return (Decimal(input_tokens) * ir + Decimal(output_tokens) * orate) / Decimal(1_000_000)


def validate_approval(plan, *, confirmed, plan_sha, balance, team_spend, contract_spend, cap):
    kb.need(confirmed and plan_sha == PLAN_SHA, "APPROVAL_REQUIRED_FOR_EXACT_PLAN")
    balance, team_spend, contract_spend, cap = (money(x, "INVALID_BILLING_VALUE") for x in (balance,team_spend,contract_spend,cap))
    kb.need(Decimal(0) < cap <= RUN_CAP and cap <= balance and contract_spend + cap <= CONTRACT_CAP, "BUDGET_OR_BALANCE_NOT_SUFFICIENT")
    kb.need(team_spend >= contract_spend, "INCONSISTENT_CUMULATIVE_SPEND")
    total = sum((reserve_cost(c["model"], c["estimated_input_envelope"], c["max_output_tokens"]) for c in plan["calls"]), Decimal(0))
    kb.need(total <= cap, "CONSERVATIVE_PLAN_EXCEEDS_APPROVED_CAP")
    return {"approved_cap_usd":str(cap),"confirmed_balance_usd":str(balance),"confirmed_team_prior_usd":str(team_spend),
            "confirmed_contract_prior_usd":str(contract_spend),"planned_reservation_usd":str(total),
            "billing_scope":"USER_CONFIRMED_PERSONAL_DEFAULT_PROJECT","approval_recorded_at_utc":utc()}


def safe_write_report(path, report):
    temp = path.with_suffix(".tmp")
    temp.write_bytes(kb.canonical(report))
    os.replace(temp, path)


def call_http(opener, secret, url, payload=None):
    kb.need(url == me.ENDPOINT or url in {MODEL_ENDPOINT + m for m in me.MODELS}, "UNAPPROVED_ENDPOINT")
    method = "GET" if payload is None else "POST"
    kb.need((url == me.ENDPOINT) == (method == "POST"), "UNAPPROVED_HTTP_METHOD")
    data = None if payload is None else kb.canonical(payload)
    request = Request(url,data=data,headers={"Authorization":"Bearer " + secret,"Content-Type":"application/json",
                     "Accept":"application/json","User-Agent":"DDALKKAK-CONTRACT-SYNTHETIC-EVAL/0.1"},method=method)
    try:
        with opener.open(request,timeout=90) as response:
            kb.need(response.status == 200, "NON_200_API_RESPONSE")
            raw = response.read(MAX_RESPONSE+1)
    except HTTPError as exc: raise kb.Blocked(f"HTTP_{exc.code}") from None
    except (URLError,OSError,TimeoutError) as exc: raise kb.Blocked("NETWORK_"+type(exc).__name__) from None
    kb.need(0 < len(raw) <= MAX_RESPONSE, "RESPONSE_SIZE_LIMIT")
    kb.need(secret.encode("utf-8") not in raw, "CREDENTIAL_ECHO_REJECTED")
    return raw


def check_model_metadata(raw, model):
    try: value = me.strict_json(raw)
    except (ValueError,UnicodeError): raise kb.Blocked("INVALID_MODEL_METADATA") from None
    kb.need(type(value) is dict and value.get("object") == "model" and value.get("id") == model, "MODEL_ACCESS_NOT_VERIFIED")


def reviewed_auth_retry():
    """Exactly one separately approved retry, only after the evidenced 401.

    The original attempt's report is preserved, never modified or removed.
    An inference attempt, unknown spend, or any other previous result prohibits
    retry with this plan. This is not general resume functionality.
    """
    raw = (RUN_DIR / "report.json").read_bytes()
    kb.need(kb.digest(raw) == FIRST_AUTH_FAILURE_SHA, "PREVIOUS_AUTH_FAILURE_EVIDENCE_CHANGED")
    old = json.loads(raw)
    kb.need(old["plan_sha256"] == PLAN_SHA and old["status"] == "BLOCKED_API"
            and old["error_code"] == "HTTP_401" and old["failed_stage"] == "MODEL_METADATA:gpt-6-luna"
            and old["metadata_attempted"] == 1 and old["metadata_verified"] == []
            and old["inference_attempted"] == old["inference_parsed"] == 0 and old["records"] == []
            and Decimal(old["nominal_usage_cost_usd"]) == Decimal(old["conservative_accounted_cost_usd"]) == 0,
            "PREVIOUS_RUN_NOT_ELIGIBLE_FOR_AUTH_RETRY")
    kb.need(not RETRY_DIR.exists(), "REVIEWED_RETRY_ALREADY_ATTEMPTED")
    return RETRY_DIR, FIRST_AUTH_FAILURE_SHA


def run(approval, plan, secret, *, run_dir=None, previous_report_sha=None):
    kb.need(bool(secret and secret.startswith("sk-") and secret.strip() == secret and not any(c.isspace() for c in secret)), "OPENAI_API_KEY_MISSING_OR_INVALID")
    run_dir = RUN_DIR if run_dir is None else run_dir
    if run_dir != RUN_DIR:
        kb.need(run_dir == RETRY_DIR and previous_report_sha == FIRST_AUTH_FAILURE_SHA, "UNAPPROVED_RETRY_DIRECTORY")
        reviewed_auth_retry()
    kb.need(not run_dir.exists(), "EXPERIMENT_ALREADY_ATTEMPTED_DO_NOT_RERUN")
    run_dir.mkdir(parents=True,exist_ok=False)
    report_path = run_dir / "report.json"
    report = {"status":"RUNNING", "plan_sha256":PLAN_SHA,"scope":"SYNTHETIC_DEVELOPMENT_ONLY", "approval":approval,
              "started_at_utc":utc(),"metadata_attempted":0,"metadata_verified":[],"inference_attempted":0,
              "inference_parsed":0,"nominal_usage_cost_usd":"0","conservative_accounted_cost_usd":"0",
              "real_billed_cost_status":"DASHBOARD_RECONCILIATION_REQUIRED", "records":[]}
    if previous_report_sha: report["previous_auth_failure_report_sha256"] = previous_report_sha
    cap = Decimal(approval["approved_cap_usd"])
    counted, nominal = Decimal(0), Decimal(0)
    stage = "INITIALIZATION"
    safe_write_report(report_path,report)
    opener = build_opener(kb.NoRedirect())
    try:
        for model in me.MODELS:
            stage = "MODEL_METADATA:" + model
            report["metadata_attempted"] += 1
            safe_write_report(report_path,report)
            check_model_metadata(call_http(opener,secret,MODEL_ENDPOINT+model),model)
            report["metadata_verified"].append(model)
            safe_write_report(report_path,report)
            print(f"[MODEL ACCESS PASS] {model}",flush=True)
        for c in plan["calls"]:
            stage = c["id"]
            request = me.make_request(c["case_id"],c["stage"],c["model"],c["persona"])
            kb.need(kb.content_hash(request) == c["request_sha256"], "REQUEST_DIGEST_MISMATCH")
            reservation = reserve_cost(c["model"], c["estimated_input_envelope"], c["max_output_tokens"])
            kb.need(counted + reservation <= cap, "BUDGET_STOP_BEFORE_CALL")
            # Persist the full reservation before touching the network. On an
            # ambiguous failure it stays accounted; never assume a zero charge.
            counted += reservation
            entry = {"id":stage,"requested_model":c["model"],"request_sha256":c["request_sha256"],
                     "status":"ATTEMPTED","reserved_usd":str(reservation),"accounted_usd":str(reservation),"started_at_utc":utc()}
            report["records"].append(entry); report["inference_attempted"] += 1
            report["conservative_accounted_cost_usd"] = str(counted)
            safe_write_report(report_path,report)
            number = report["inference_attempted"]
            raw = call_http(opener,secret,me.ENDPOINT,request)
            (run_dir/f"{number:02d}-raw.json").write_bytes(raw)
            # Verify the response tier first. The parser also checks the model,
            # refusal/truncation and usage. No repair or raw-output mutation.
            value = me.strict_json(raw)
            kb.need(type(value) is dict and value.get("service_tier") == "default", "UNVERIFIED_BILLED_SERVICE_TIER")
            parsed, usage = me.parse_responses(raw,c["model"],c["stage"])
            actual_reserve = reserve_cost(c["model"],usage["input_tokens"],usage["output_tokens"])
            actual_nominal = nominal_cost(c["model"],usage["input_tokens"],usage["output_tokens"])
            counted += actual_reserve-reservation; nominal += actual_nominal
            entry.update(usage=usage,accounted_usd=str(actual_reserve),nominal_cost_usd=str(actual_nominal),status="PARSED")
            report["inference_parsed"] += 1
            report["conservative_accounted_cost_usd"] = str(counted)
            report["nominal_usage_cost_usd"] = str(nominal)
            safe_write_report(report_path,report)
            kb.need(usage["input_tokens"] <= c["estimated_input_envelope"] and counted <= cap,"USAGE_EXCEEDED_PLANNING_ENVELOPE")
            (run_dir/f"{number:02d}-parsed.json").write_bytes(kb.canonical(parsed))
            score = me.score_output(c["case_id"],c["stage"],parsed)
            entry.update(status=score["status"],score=score,completed_at_utc=utc())
            safe_write_report(report_path,report)
            print(f"[{entry['status']}] {number}/18 {stage}; usage estimate ${actual_nominal:.6f}",flush=True)
        report["status"] = "DEVELOPMENT_CALLS_COMPLETE_MANUAL_REVIEW_REQUIRED"
    except kb.Blocked as exc:
        report.update(status="BLOCKED_API",failed_stage=stage,error_code=str(exc))
    except Exception as exc:
        report.update(status="BLOCKED_API",failed_stage=stage,error_code=type(exc).__name__)
    report["finished_at_utc"] = utc()
    safe_write_report(report_path,report)
    print(f"{report['status']}: attempts={report['inference_attempted']}, parsed={report['inference_parsed']}, "
          f"usage estimate USD={report['nominal_usage_cost_usd']}, accounted USD={report['conservative_accounted_cost_usd']}; report={report_path}")
    if report["status"] == "BLOCKED_API":
        print(f"Stopped at {report.get('failed_stage')}: {report.get('error_code')}; no retry without review.")
        return 1
    return 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirmed-approval",action="store_true")
    p.add_argument("--plan-sha",required=True)
    p.add_argument("--confirmed-balance",required=True)
    p.add_argument("--confirmed-team-spend",required=True)
    p.add_argument("--confirmed-contract-spend",required=True)
    p.add_argument("--cap",required=True)
    p.add_argument("--reviewed-retry-after-401",action="store_true",help="One explicitly reviewed zero-inference authentication retry; preserves original report")
    p.add_argument("--preflight-only",action="store_true",help="No network or key read")
    a=p.parse_args()
    try:
        plan=confirmed_plan()
        approval=validate_approval(plan,confirmed=a.confirmed_approval,plan_sha=a.plan_sha,balance=a.confirmed_balance,
                                   team_spend=a.confirmed_team_spend,contract_spend=a.confirmed_contract_spend,cap=a.cap)
        run_dir, previous_report_sha = reviewed_auth_retry() if a.reviewed_retry_after_401 else (RUN_DIR, None)
        if a.preflight_only:
            print(json.dumps({"status":"OFFLINE_PREFLIGHT_PASS_NO_CALLS",**approval,"reviewed_retry":bool(previous_report_sha)},ensure_ascii=False));return 0
        return run(approval,plan,os.getenv("OPENAI_API_KEY",""),run_dir=run_dir,previous_report_sha=previous_report_sha)
    except kb.Blocked as exc:
        print(f"BLOCKED_API (preflight): {exc}");return 1
    except Exception as exc:
        print(f"BLOCKED_API (preflight): {type(exc).__name__}");return 1


if __name__=="__main__": raise SystemExit(main())
