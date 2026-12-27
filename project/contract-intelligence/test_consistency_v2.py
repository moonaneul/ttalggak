"""Offline regression checks for R1's null/absent ambiguity. No model calls."""
from copy import deepcopy
import unittest

import consistency_v2 as c
import legal_kb as kb
import model_eval as old


class ComparisonV2Tests(unittest.TestCase):
    def compare(self, case_id):
        case=old.frozen_case(case_id)
        return c.compare_rows(case["basis"],case["candidate"])

    def test_distinguishes_present_null_from_absent(self):
        p=self.compare("SYN-DEV-01"); rows={r["fact_id"]:r for r in p["verified_comparisons"]}
        self.assertTrue(rows["F05"]["expected"]["present"])
        self.assertIsNone(rows["F05"]["expected"]["value"])
        self.assertEqual("UNRESOLVED",rows["F05"]["expected"]["state"])
        self.assertEqual("VALUE_AND_STATE_MISMATCH",rows["F05"]["status"])
        self.assertFalse(rows["F04"]["actual"]["present"])
        self.assertIsNone(rows["F04"]["actual"]["state"])
        self.assertEqual("MISSING",rows["F04"]["status"])

    def test_deterministic_statuses_match_original_fixture_labels(self):
        for caseid in ("SYN-DEV-01","SYN-DEV-02"):
            p=self.compare(caseid)
            expected=old.compare_facts(old.frozen_case(caseid))
            self.assertEqual({fid:v[0] for fid,v in expected.items()},{r["fact_id"]:r["status"] for r in p["verified_comparisons"]})
            self.assertFalse(p["confirmationAllowed"])

    def test_explanation_cannot_override_status_or_value(self):
        p=self.compare("SYN-DEV-01")
        o={"status":"REVIEW_ONLY","explanations":[{"fact_id":f["fact_id"],"reason":"합성 형식 검증"} for f in p["verified_comparisons"]]}
        self.assertEqual([],c.validate_explanations(p,o)["issues"])
        self.assertFalse(c.validate_explanations(p,o)["allowCommit"])
        o["explanations"][0]["status"]="MATCH"
        self.assertIn("INVALID_EXPLANATION_ITEM",c.validate_explanations(p,o)["issues"])

    def test_missing_or_foreign_explanation(self):
        p=self.compare("SYN-DEV-01");o={"status":"REVIEW_ONLY","explanations":[{"fact_id":"FOREIGN","reason":"합성"}]}
        self.assertIn("UNKNOWN_OR_DUPLICATE_FACT",c.validate_explanations(p,o)["issues"])
        self.assertIn("MISSING_EXPLANATIONS",c.validate_explanations(p,o)["issues"])

    def test_duplicate_facts_and_unresolved_value_rejected(self):
        case=old.frozen_case("SYN-DEV-01");case["basis"].append(deepcopy(case["basis"][0]))
        with self.assertRaisesRegex(kb.Blocked,"DUPLICATE_FACT_ID"):c.compare_rows(case["basis"],case["candidate"])
        case=old.frozen_case("SYN-DEV-01");case["basis"][4]["value"]="synthesized"
        with self.assertRaisesRegex(kb.Blocked,"UNRESOLVED_FACT_HAS_VALUE"):c.compare_rows(case["basis"],case["candidate"])


if __name__=="__main__":unittest.main(verbosity=2)
