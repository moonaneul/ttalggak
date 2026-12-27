"""Offline failure-path and accounting checks; no provider inference or HTTP."""
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

import legal_kb as kb
import model_eval as me
import run_model_experiment as runner


def approval(plan, **changes):
    inputs={"confirmed":True,"plan_sha":runner.PLAN_SHA,"balance":"1.00","team_spend":"0",
            "contract_spend":"0","cap":"0.25"}
    inputs.update(changes)
    return runner.validate_approval(plan,**inputs)


class RunGuardTest(unittest.TestCase):
    def test_conservative_plan_within_cap(self):
        plan=me.build_plan(); a=approval(plan)
        self.assertEqual(Decimal("0.1397847000"),Decimal(a["planned_reservation_usd"]))
        self.assertLess(Decimal(a["planned_reservation_usd"]),Decimal(a["approved_cap_usd"]))

    def test_missing_confirmation_and_wrong_hash(self):
        for changes in ({"confirmed":False},{"plan_sha":"0"*64}):
            with self.assertRaisesRegex(kb.Blocked,"APPROVAL_REQUIRED_FOR_EXACT_PLAN"): approval(me.build_plan(),**changes)

    def test_budget_balance_and_cumulative_restrictions(self):
        for changes in ({"cap":"0.26"},{"balance":"0.10"},{"contract_spend":"4.9","team_spend":"4.9"}):
            with self.assertRaisesRegex(kb.Blocked,"BUDGET_OR_BALANCE_NOT_SUFFICIENT"): approval(me.build_plan(),**changes)
        with self.assertRaisesRegex(kb.Blocked,"CONSERVATIVE_PLAN_EXCEEDS_APPROVED_CAP"): approval(me.build_plan(),cap="0.10")
        with self.assertRaisesRegex(kb.Blocked,"INCONSISTENT_CUMULATIVE_SPEND"): approval(me.build_plan(),team_spend="0",contract_spend="0.1")
        with self.assertRaisesRegex(kb.Blocked,"INVALID_BILLING_VALUE"): approval(me.build_plan(),balance="NaN")

    def test_plan_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"plan.json";p.write_bytes(kb.canonical(me.build_plan())+b" ")
            with self.assertRaisesRegex(kb.Blocked,"PLAN_SHA_MISMATCH"): runner.confirmed_plan(p)

    def test_unapproved_endpoint_denied_before_http(self):
        opener=Mock()
        with self.assertRaisesRegex(kb.Blocked,"UNAPPROVED_ENDPOINT"): runner.call_http(opener,"sk-synthetic-key","https://example.invalid/")
        opener.open.assert_not_called()

    def test_missing_key_and_existing_output_do_not_call(self):
        plan=me.build_plan();a=approval(plan)
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner,"RUN_DIR",Path(tmp)/"run"),patch.object(runner,"call_http") as net:
            with self.assertRaisesRegex(kb.Blocked,"OPENAI_API_KEY_MISSING_OR_INVALID"): runner.run(a,plan,"")
            self.assertFalse(runner.RUN_DIR.exists())
            runner.RUN_DIR.mkdir()
            with self.assertRaisesRegex(kb.Blocked,"EXPERIMENT_ALREADY_ATTEMPTED_DO_NOT_RERUN"): runner.run(a,plan,"sk-synthetic-key")
            net.assert_not_called()

    def test_metadata_error_stops_without_inference(self):
        plan=me.build_plan();a=approval(plan)
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner,"RUN_DIR",Path(tmp)/"run"),patch.object(runner,"call_http",side_effect=kb.Blocked("HTTP_403")) as net:
            self.assertEqual(1,runner.run(a,plan,"sk-synthetic-key"))
            report=json.loads((runner.RUN_DIR/"report.json").read_text())
            self.assertEqual("BLOCKED_API",report["status"]);self.assertEqual(1,report["metadata_attempted"])
            self.assertEqual(0,report["inference_attempted"]);self.assertEqual(1,net.call_count)

    def test_ambiguous_inference_error_reserves_cost_and_stops(self):
        plan=me.build_plan();a=approval(plan)
        metadata=[kb.canonical({"object":"model","id":m}) for m in me.MODELS]
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner,"RUN_DIR",Path(tmp)/"run"),patch.object(runner,"call_http",side_effect=[*metadata,kb.Blocked("NETWORK_TimeoutError")]) as net:
            self.assertEqual(1,runner.run(a,plan,"sk-synthetic-key"))
            report=json.loads((runner.RUN_DIR/"report.json").read_text())
            self.assertEqual("BLOCKED_API",report["status"]);self.assertEqual(1,report["inference_attempted"])
            self.assertEqual(0,report["inference_parsed"]);self.assertGreater(Decimal(report["conservative_accounted_cost_usd"]),0)
            self.assertEqual(3,net.call_count);self.assertEqual("ATTEMPTED",report["records"][0]["status"])

    def test_reviewed_auth_retry_preserves_original_and_refuses_second_retry(self):
        report={"plan_sha256":runner.PLAN_SHA,"status":"BLOCKED_API","error_code":"HTTP_401",
                "failed_stage":"MODEL_METADATA:gpt-6-luna","metadata_attempted":1,"metadata_verified":[],
                "inference_attempted":0,"inference_parsed":0,"records":[],"nominal_usage_cost_usd":"0",
                "conservative_accounted_cost_usd":"0"}
        raw=kb.canonical(report); digest=kb.digest(raw)
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner,"RUN_DIR",Path(tmp)/"first"),patch.object(runner,"RETRY_DIR",Path(tmp)/"retry"),patch.object(runner,"FIRST_AUTH_FAILURE_SHA",digest):
            runner.RUN_DIR.mkdir(); old=runner.RUN_DIR/"report.json"; old.write_bytes(raw)
            retry,sha=runner.reviewed_auth_retry(); self.assertEqual(runner.RETRY_DIR,retry);self.assertEqual(digest,sha)
            self.assertEqual(raw,old.read_bytes());self.assertFalse(retry.exists())
            retry.mkdir()
            with self.assertRaisesRegex(kb.Blocked,"REVIEWED_RETRY_ALREADY_ATTEMPTED"):runner.reviewed_auth_retry()
            self.assertEqual(raw,old.read_bytes())

    def test_reviewed_retry_refuses_any_report_change(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner,"RUN_DIR",Path(tmp)/"first"),patch.object(runner,"RETRY_DIR",Path(tmp)/"retry"):
            runner.RUN_DIR.mkdir(); (runner.RUN_DIR/"report.json").write_text("{}",encoding="utf-8")
            with self.assertRaisesRegex(kb.Blocked,"PREVIOUS_AUTH_FAILURE_EVIDENCE_CHANGED"):runner.reviewed_auth_retry()
            self.assertFalse(runner.RETRY_DIR.exists())


if __name__=="__main__": unittest.main(verbosity=2)
