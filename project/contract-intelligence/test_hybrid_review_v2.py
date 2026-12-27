"""Offline regression of the observed hybrid failure; no actual model calls."""
import copy
import unittest

import hybrid_review_v2 as v2
import hybrid_contract_pipeline as h1
import legal_kb as kb
from legal_review_basis import evidence_packet
from legal_search import LegalSearch, load_snapshot
from test_contract_basis import basis_fixture


class DeterministicReviewTest(unittest.TestCase):
    def test_observed_false_arithmetic_claim_is_not_an_ai_decision(self):
        b = basis_fixture(True); r = v2.numeric_check(b)
        self.assertEqual(1_200_000, r["computedAmountWon"]); self.assertEqual(12, r["computedDurationDays"])
        self.assertEqual("EXACT_ARITHMETIC_MATCH_ONLY", r["status"]); self.assertFalse(r["modelMayRecalculate"])
        raw = {"status":"SEMANTIC_REVIEW_ONLY", "review":{"payments":{"kind":"CLARIFY_WITH_PARTIES", "question":"총액이 기본 금액과 일치하지 않나요?"}}}
        out = v2.semantic_result({"payments": {}}, raw)["findings"][0]
        self.assertIn("UNAUTHORIZED_MODEL_ARITHMETIC_ASSERTION", out["issues"]); self.assertEqual("REJECTED_NOT_APPLIED", out["status"])

    def test_unresolved_payments_not_declared_match(self):
        r = v2.numeric_check(basis_fixture(False))
        self.assertEqual("UNRESOLVED_NOT_CHECKED", r["paymentAmountStatus"])


class GroundedReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = kb.HERE / "data"
        if not (data / "snapshot-db.hex").is_file(): raise unittest.SkipTest("Verified DB snapshot unavailable")
        snap, date, articles, _ = load_snapshot(data / "snapshot-db.hex", data / "initial-20261221", kb.HERE / "source_plan.json")
        cls.index = LegalSearch(snap, date, articles)
        cls.basis = basis_fixture(True); p = evidence_packet(cls.basis, cls.index, date)
        cls.selected, cls.evidence, cls.lookup, cls.coverage = v2.review_evidence(next(t for t in p["topics"] if t["topic"]=="PAYMENT"))

    def raw(self, primary="E002", status="POTENTIAL_RISK_NEEDS_REVIEW", reason="합성 위험 검토 질문"):
        return {"topic":"PAYMENT", "status":status, "primaryReferenceId":primary, "additionalReferenceIds":[],
                "reason":reason, "primaryApplicationCondition":"합성 계약 유형 확인", "additionalConditions":[]}

    def test_risk_requires_primary_reference_and_condition(self):
        with self.assertRaisesRegex(kb.Blocked, "INVALID_GROUNDED_LEGAL_SCHEMA"):
            v2.grounded_legal_result("PAYMENT", self.selected, self.lookup, self.raw("NONE"))
        r = self.raw(); r["primaryApplicationCondition"] = ""
        with self.assertRaisesRegex(kb.Blocked, "MISSING_PRIMARY_EVIDENCE_OR_CONDITION"):
            v2.grounded_legal_result("PAYMENT", self.selected, self.lookup, r)

    def test_exact_source_binding_and_unbound_article(self):
        r = self.raw(); out = v2.grounded_legal_result("PAYMENT", self.selected, self.lookup, r)
        self.assertEqual([self.lookup["E002"]], out["citations"])
        with self.assertRaisesRegex(kb.Blocked, "UNBOUND_ARTICLE_MENTION"):
            v2.grounded_legal_result("PAYMENT", self.selected, self.lookup, self.raw("NONE", "INSUFFICIENT_EVIDENCE", "제665조에 관한 합성 설명"))
        with self.assertRaisesRegex(kb.Blocked, "UNBOUND_REFERENCE_MENTION"):
            v2.grounded_legal_result("PAYMENT", self.selected, self.lookup, self.raw(reason="E999 관련 확인"))
        # Article mentioned in text is only traceable when the selected fragment belongs to it.
        ref = next(k for k,v in self.lookup.items() if v["citationId"] == "001706:665")
        self.assertEqual([self.lookup[ref]], v2.grounded_legal_result("PAYMENT", self.selected, self.lookup, self.raw(ref, reason="제665조 적용 확인"))["citations"])
        with self.assertRaisesRegex(kb.Blocked,"UNBOUND_PARAGRAPH_MENTION"):
            v2.grounded_legal_result("PAYMENT", self.selected, self.lookup, self.raw("E002", reason="제656조 제2항 확인"))

    def test_article_heading_preserved_but_not_selectable(self):
        self.assertGreater(self.coverage["headingOnlyFragments"],0)
        self.assertNotIn("E001",self.lookup)
        heading = next(f for a in self.evidence for f in a["fragments"] if f["referenceId"] == "E001")
        self.assertEqual("HEADING_ONLY_NOT_SELECTABLE",heading["referenceRole"])
        with self.assertRaisesRegex(kb.Blocked,"INVALID_GROUNDED_LEGAL_SCHEMA"):
            v2.grounded_legal_result("PAYMENT",self.selected,self.lookup,self.raw("E001"))

    def test_abstention_without_refs_is_not_legal_approval(self):
        out = v2.grounded_legal_result("PAYMENT", self.selected, self.lookup, self.raw("NONE", "INSUFFICIENT_EVIDENCE", "계약 유형 및 근거 확인 필요"))
        self.assertEqual([],out["citations"]); self.assertEqual("INSUFFICIENT_EVIDENCE", out["status"])

    def test_targeted_review_only_and_checkpoint(self):
        seen=[]; saved={}
        class M:
            def generate(self, stage, payload, schema, instructions, max_tokens):
                seen.append(stage)
                if stage=="SEMANTIC_REVIEW":
                    self_payload=payload["semanticFacts"]
                    assert not v2.NUMERIC_IDS.intersection(self_payload)
                    assert payload["deterministicNumberCheck"]["computedAmountWon"]==1_200_000
                    return {"status":"SEMANTIC_REVIEW_ONLY", "review":{i:{"kind":"NO_OBVIOUS_ISSUE", "question":""} for i in self_payload}}
                return {"topic":"PAYMENT", "status":"POTENTIAL_RISK_NEEDS_REVIEW", "primaryReferenceId":"E002",
                        "additionalReferenceIds":[], "reason":"합성 확인", "primaryApplicationCondition":"합성 적용 조건", "additionalConditions":[]}
        r=v2.analyze_v2(self.basis,self.index,M(),single_topic="PAYMENT",targeted=True,checkpoint=lambda s,d:saved.update({s:copy.deepcopy(d)}))
        self.assertEqual(["SEMANTIC_REVIEW","LEGAL:PAYMENT"],seen);self.assertEqual("HYBRID_TARGETED_REVIEW_REQUIRED", r["status"])
        self.assertFalse(r["fullPipelineExecutedThisRun"]);self.assertFalse(r["allowCommit"])
        self.assertEqual("NOT_EXECUTED_TARGETED_REVIEW_REGRESSION",saved["DRAFT_GUIDANCE"]["status"])
        self.assertIn("LEGAL_RAW:PAYMENT",saved);self.assertEqual([],saved["LEGAL_GUARD:PAYMENT"]["issues"])

    def test_failed_legal_guard_keeps_raw_checkpoint_and_no_fallback(self):
        saved={}; seen=[]
        class M:
            def generate(self, stage, payload, schema, instructions, max_tokens):
                seen.append(stage)
                if stage=="SEMANTIC_REVIEW": return {"status":"SEMANTIC_REVIEW_ONLY", "review":{i:{"kind":"NO_OBVIOUS_ISSUE", "question":""} for i in payload["semanticFacts"]}}
                return {"topic":"PAYMENT", "status":"POTENTIAL_RISK_NEEDS_REVIEW", "primaryReferenceId":"E002",
                        "additionalReferenceIds":[], "reason":"합성 확인", "primaryApplicationCondition":"", "additionalConditions":[]}
        with self.assertRaisesRegex(kb.Blocked,"MISSING_PRIMARY_EVIDENCE_OR_CONDITION"):
            v2.analyze_v2(self.basis,self.index,M(),single_topic="PAYMENT",targeted=True,checkpoint=lambda s,d:saved.update({s:d}))
        self.assertEqual(["SEMANTIC_REVIEW","LEGAL:PAYMENT"], seen)
        self.assertIn("SEMANTIC_REVIEW",saved);self.assertIn("LEGAL_RAW:PAYMENT",saved);self.assertNotIn("LEGAL_GUARD:PAYMENT",saved)

    def test_full_mode_has_three_distinct_calls_and_keeps_suggestions_separate(self):
        seen=[]
        class M:
            def generate(self, stage, payload, schema, instructions, max_tokens):
                seen.append(stage)
                if stage=="DRAFT_GUIDANCE": return {"status":"ADVISORY_ONLY", "suggestions":{i:{"kind":"NO_SUGGESTION", "text":""} for i in payload["facts"]}}
                if stage=="SEMANTIC_REVIEW": return {"status":"SEMANTIC_REVIEW_ONLY", "review":{i:{"kind":"NO_OBVIOUS_ISSUE", "question":""} for i in payload["semanticFacts"]}}
                return {"topic":"PAYMENT", "status":"INSUFFICIENT_EVIDENCE", "primaryReferenceId":"NONE", "additionalReferenceIds":[],
                        "reason":"합성 검토 필요", "primaryApplicationCondition":"", "additionalConditions":[]}
        r=v2.analyze_v2(self.basis,self.index,M(),single_topic="PAYMENT")
        self.assertEqual(["DRAFT_GUIDANCE","SEMANTIC_REVIEW","LEGAL:PAYMENT"],seen);self.assertTrue(r["fullPipelineExecutedThisRun"])
        self.assertEqual("HYBRID_PARTIAL_REVIEW_REQUIRED",r["status"]);self.assertEqual("NOT_DETERMINED",r["legalValidity"])


if __name__ == "__main__": unittest.main(verbosity=2)
