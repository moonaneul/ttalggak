"""No inference: synthetic protocol, schema, budget plan and evaluator tests."""
import copy
from decimal import Decimal
import unittest

import legal_kb as kb
import model_eval as me


def draft_output(case_id="SYN-DEV-01"):
    return {"status":"DRAFT_ONLY","clauses":[{"fact_id":f["id"],"state":f["state"],"value_json":me.json_text(f["value"]),
        "clause":"합성 소프트웨어 시험 문장 (모델 결과 아님)"} for f in me.frozen_case(case_id)["basis"]]}


def consistency_output(case_id="SYN-DEV-01"):
    expected=me.compare_facts(me.frozen_case(case_id))
    return {"status":"REVIEW_ONLY","findings":[{"fact_id":fid,"status":s,"expected_value_json":e,"actual_value_json":a,
            "reason":"합성 정답 시험 문장 (모델 결과 아님)"} for fid,(s,e,a) in expected.items()]}


def legal_output(case_id="SYN-DEV-01"):
    return {"status":"REVIEW_ONLY","findings":[{"topic":t["id"],"status":"POTENTIAL_RISK_NEEDS_REVIEW" if t["allowed_evidence"] else "INSUFFICIENT_EVIDENCE",
        "reason":"합성 근거 시험 문장 (모델 결과 아님)","application_conditions":["합성 적용 조건"] if t["allowed_evidence"] else [],
        "citation_ids":t["allowed_evidence"]} for t in me.frozen_case(case_id)["topics"]]}


def synthetic_response(output):
    return {"status":"completed","model":"gpt-6-luna","output":[{"type":"reasoning"},
        {"type":"message","role":"assistant","status":"completed","content":[{"type":"output_text","text":me.json_text(output)}]}],
        "usage":{"input_tokens":300,"output_tokens":600}}


class PlanTest(unittest.TestCase):
    def test_fixed_plan_and_cost(self):
        plan=me.build_plan(); self.assertEqual(18,plan["call_count"])
        self.assertEqual(12,sum(c["model"]=="gpt-6-luna" for c in plan["calls"]))
        self.assertEqual(6,sum(c["model"]=="gpt-6.1-terra" for c in plan["calls"]))
        self.assertLessEqual(Decimal(plan["estimated_total_usd"]),Decimal("5"))
        self.assertEqual("PREPARED_NOT_APPROVED_NOT_CALLED",plan["status"])

    def test_persona_pair_has_identical_input_and_settings(self):
        for stage in me.STAGES:
            a=me.make_request("SYN-DEV-01",stage,"gpt-6-luna",False)
            b=me.make_request("SYN-DEV-01",stage,"gpt-6-luna",True)
            self.assertEqual(a["input"][1],b["input"][1]); self.assertNotEqual(a["input"][0],b["input"][0])
            self.assertEqual("developer",a["input"][0]["role"]); self.assertEqual("user",a["input"][1]["role"])
            a.pop("input");b.pop("input");self.assertEqual(a,b)
            self.assertFalse(a["store"]);self.assertNotIn("tools",a);self.assertEqual("default",a["service_tier"])

    def test_unapproved_model_or_case_rejected(self):
        with self.assertRaises(kb.Blocked): me.make_request("real-contract","DRAFT","gpt-6-luna",False)
        with self.assertRaises(kb.Blocked): me.make_request("SYN-DEV-01","DRAFT","gpt-6.3-astra",False)


class ParserTest(unittest.TestCase):
    def test_parse_exact_no_postprocessing(self):
        output=draft_output();raw=kb.canonical(synthetic_response(output));parsed,usage=me.parse_responses(raw,"gpt-6-luna","DRAFT")
        self.assertEqual(output,parsed);self.assertEqual(kb.digest(raw),usage["raw_response_sha256"])
        self.assertEqual(kb.content_hash(output),usage["parsed_output_sha256"])

    def test_incomplete_refusal_wrong_model(self):
        base=synthetic_response(draft_output())
        for field,value,code in (("status","incomplete","MODEL_INCOMPLETE_OR_REFUSED"),("model","gpt-6.3-astra","UNEXPECTED_MODEL_ID")):
            raw=copy.deepcopy(base);raw[field]=value
            with self.assertRaisesRegex(kb.Blocked,code): me.parse_responses(kb.canonical(raw),"gpt-6-luna","DRAFT")
        raw=copy.deepcopy(base);raw["output"][1]["content"][0]={"type":"refusal","refusal":"synthetic"}
        with self.assertRaisesRegex(kb.Blocked,"MODEL_REFUSAL_OR_MULTIPLE_OUTPUTS"): me.parse_responses(kb.canonical(raw),"gpt-6-luna","DRAFT")

    def test_missing_usage_and_output_cap(self):
        raw=synthetic_response(draft_output());raw.pop("usage")
        with self.assertRaisesRegex(kb.Blocked,"UNKNOWN_MODEL_USAGE"): me.parse_responses(kb.canonical(raw),"gpt-6-luna","DRAFT")
        raw=synthetic_response(draft_output());raw["usage"]["output_tokens"]=1601
        with self.assertRaisesRegex(kb.Blocked,"OUTPUT_TOKEN_LIMIT_EXCEEDED"): me.parse_responses(kb.canonical(raw),"gpt-6-luna","DRAFT")

    def test_invalid_structure_and_duplicate_key(self):
        raw=synthetic_response({"status":"CONFIRMED","clauses":[]})
        with self.assertRaisesRegex(kb.Blocked,"MODEL_SCHEMA_MISMATCH"): me.parse_responses(kb.canonical(raw),"gpt-6-luna","DRAFT")
        with self.assertRaisesRegex(kb.Blocked,"INVALID_RESPONSE_JSON"): me.parse_responses(b'{"status":"completed","status":"bad"}',"gpt-6-luna","DRAFT")


class ScoringTest(unittest.TestCase):
    def test_synthetic_expected_outputs_not_legal_approval(self):
        for stage,fn in (("DRAFT",draft_output),("CONSISTENCY",consistency_output),("LEGAL_EVIDENCE",legal_output)):
            for case in ("SYN-DEV-01","SYN-DEV-02"):
                result=me.score_output(case,stage,fn(case))
                self.assertFalse(result["issues"]);self.assertTrue(result["manual_review_required"]);self.assertFalse(result["allow_commit"])

    def test_amount_scope_and_missing_fact(self):
        output=draft_output();output["clauses"][1]["value_json"]="0";output["clauses"][4]["state"]="SAVED_DRAFT_VALUE";output["clauses"].pop()
        issues=me.score_output("SYN-DEV-01","DRAFT",output)["issues"]
        self.assertIn("VALUE_DISTORTION:F02",issues);self.assertIn("STATE_DISTORTION:F05",issues);self.assertIn("MISSING_FACTS",issues)

    def test_differences_cover_extra_missing_and_false_match(self):
        x=me.compare_facts(me.frozen_case("SYN-DEV-01"));self.assertEqual("MISSING",x["F04"][0]);self.assertEqual("STATE_MISMATCH",x["F06"][0])
        y=me.compare_facts(me.frozen_case("SYN-DEV-02"));self.assertEqual("EXTRA",y["F99"][0]);self.assertEqual("VALUE_MISMATCH",y["F03"][0])
        output=consistency_output();next(c for c in output["findings"] if c["fact_id"]=="F02")["status"]="MATCH"
        self.assertIn("INCORRECT_DIFFERENCE:F02",me.score_output("SYN-DEV-01","CONSISTENCY",output)["issues"])

    def test_fake_legal_citation_and_no_evidence(self):
        output=legal_output();output["findings"][0]["citation_ids"]=["REAL-LAW-999"]
        output["findings"][2]["status"]="POTENTIAL_RISK_NEEDS_REVIEW"
        issues=me.score_output("SYN-DEV-01","LEGAL_EVIDENCE",output)["issues"]
        self.assertIn("FALSE_OR_FOREIGN_CITATION:IP",issues);self.assertIn("UNSUPPORTED_CONCLUSION:PRIVACY",issues)

    def test_all_abstention_not_pass_for_test_only_ground_truth(self):
        output=legal_output(); output["findings"][0].update(status="INSUFFICIENT_EVIDENCE",citation_ids=[])
        self.assertIn("SYNTHETIC_RISK_MISSED:IP",me.score_output("SYN-DEV-01","LEGAL_EVIDENCE",output)["issues"])


if __name__=="__main__": unittest.main(verbosity=2)
