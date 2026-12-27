"""H3 focused legal-output regression with verified law corpus, no actual inference."""
import copy
import unittest

import hybrid_review_v3 as v3
import hybrid_review_v2 as v2
import legal_kb as kb
import source_bound_contract as sb
from legal_review_basis import evidence_packet
from legal_search import LegalSearch, load_snapshot
from test_contract_basis import basis_fixture


class FocusedLegalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = kb.HERE / "data"
        if not (data / "snapshot-db.hex").is_file(): raise unittest.SkipTest("Verified DB snapshot unavailable")
        snap, date, articles, _ = load_snapshot(data / "snapshot-db.hex", data / "initial-20261221", kb.HERE / "source_plan.json")
        cls.index = LegalSearch(snap, date, articles); cls.b = basis_fixture(True)
        packet = evidence_packet(cls.b, cls.index, date)
        _, _, cls.lookup, _ = v2.review_evidence(next(t for t in packet["topics"] if t["topic"]=="PAYMENT"))
        cls.view = sb.model_render_view(sb.assemble(cls.b))

    @staticmethod
    def raw(topic="PAYMENT", fact="payments", ref="E006"):
        return {"topic":topic, "status":"POTENTIAL_RISK_NEEDS_REVIEW", "focusCode":"PAYMENT_DEADLINE", "factId":fact,
                "primaryReferenceId":ref, "additionalReferenceIds":[], "contractQuestion":"납품 후 지급 기일을 별도로 정했나요?",
                "applicationQuestion":"계약의 유형과 납품물 인도 조건을 확인했나요?"}

    def test_model_questions_preserved_and_exact_reference_bound(self):
        raw = self.raw(); before=copy.deepcopy(raw)
        finding, focused = v3.bind("PAYMENT",self.lookup,self.view,raw)
        self.assertEqual(before,raw);self.assertEqual([self.lookup["E006"]],finding["citations"])
        self.assertEqual(raw["contractQuestion"],focused["contractQuestion"])
        self.assertEqual(raw["applicationQuestion"],finding["applicationConditions"][0])
        self.assertEqual(self.view["payments"],focused["sourceFact"])
        self.assertEqual("SERVER_RENDERED_FOCUS_AND_RAW_MODEL_QUESTION",focused["reasonOrigin"])
        self.assertFalse(focused["modelParaphrasedLaw"])

    def test_old_unselected_article_cannot_be_injected_into_question(self):
        r=self.raw(); r["applicationQuestion"]="민법 제656조 제2항의 지급 규정이 적용되나요?"
        with self.assertRaisesRegex(kb.Blocked,"LEGAL_QUESTION_CONTAINS_STATUTE_OR_DEFINITIVE_CLAIM"):v3.bind("PAYMENT",self.lookup,self.view,r)
        r=self.raw();r["contractQuestion"]="E003에 따르면 지급하기로 했나요?"
        with self.assertRaisesRegex(kb.Blocked,"LEGAL_QUESTION_CONTAINS_STATUTE_OR_DEFINITIVE_CLAIM"):v3.bind("PAYMENT",self.lookup,self.view,r)

    def test_fake_reference_other_topic_fact_and_focus_blocked(self):
        for k,value in (("primaryReferenceId","E999"),("primaryReferenceId","E001"),("primaryReferenceId","NONE"),("factId","foreign"),("focusCode","SOURCE_CODE"),("focusCode","INSUFFICIENT_INFORMATION")):
            r=self.raw();r[k]=value
            with self.assertRaisesRegex(kb.Blocked,"INVALID_FOCUSED_LEGAL_SCHEMA"):v3.bind("PAYMENT",self.lookup,self.view,r)

    def test_legal_abstention_kept_distinct(self):
        r=self.raw(ref="NONE");r["status"]="INSUFFICIENT_EVIDENCE";r["focusCode"]="INSUFFICIENT_INFORMATION"
        finding,structured=v3.bind("PAYMENT",self.lookup,self.view,r)
        self.assertEqual([],finding["citations"]);self.assertIn("판단을 보류",finding["reason"])
        self.assertEqual("UNVERIFIED",structured["legalApplicability"])
        self.assertTrue(structured["requiresExpertReview"])

    def test_question_must_be_bounded_not_a_legal_verdict(self):
        r=self.raw();r["contractQuestion"]="계약은 무효이다. 확인했나요?"
        with self.assertRaisesRegex(kb.Blocked,"LEGAL_QUESTION_CONTAINS_STATUTE_OR_DEFINITIVE_CLAIM"):v3.bind("PAYMENT",self.lookup,self.view,r)
        r=self.raw();r["contractQuestion"]="계약 내용 확인 필요"
        with self.assertRaisesRegex(kb.Blocked,"LEGAL_NOT_A_BOUNDED_QUESTION"):v3.bind("PAYMENT",self.lookup,self.view,r)

    def test_legal_only_one_call_with_prior_stages_explicitly_unexecuted(self):
        seen=[]; save={}
        base=self
        class M:
            def generate(self,stage,payload,schema,instructions,max_tokens):
                seen.append(stage);assert stage=="LEGAL:PAYMENT"
                assert "PAYMENT_DEADLINE" in payload["focusOptions"] and "payments" in payload["eligibleFactIds"]
                return base.raw()
        r=v3.analyze_v3(self.b,self.index,M(),single_topic="PAYMENT",targeted=True,legal_only=True,checkpoint=lambda k,d:save.update({k:d}))
        self.assertEqual(["LEGAL:PAYMENT"],seen);self.assertEqual("HYBRID_LEGAL_ONLY_REVIEW_REQUIRED",r["status"])
        self.assertFalse(r["fullPipelineExecutedThisRun"]);self.assertFalse(r["allowCommit"])
        self.assertEqual("NOT_EXECUTED_TARGETED_REVIEW_REGRESSION",r["draftGuidance"]["status"])
        self.assertEqual("NOT_EXECUTED_LEGAL_ONLY_REGRESSION",r["semanticReview"]["status"])
        self.assertEqual([],r["legalGuard"]["issues"]);self.assertEqual(1,len(r["legalFocusBindings"]))
        self.assertIn("LEGAL_FOCUS:PAYMENT",save)

    def test_all_topics_have_focus_options_and_real_snapshot_binding_plumbing(self):
        seen=[]; base=self
        class M:
            def generate(self,stage,payload,schema,instructions,max_tokens):
                seen.append(stage)
                refs=[f["referenceId"] for a in payload["evidence"] for f in a["fragments"] if f["referenceRole"]=="SOURCE_EXCERPT_SELECTABLE"]
                r=base.raw(payload["topic"],payload["eligibleFactIds"][0],refs[0] if refs else "NONE")
                r["focusCode"]=next(iter(payload["focusOptions"]))
                if not refs:r["status"]="INSUFFICIENT_EVIDENCE"
                return r
        r=v3.analyze_v3(self.b,self.index,M(),targeted=True,legal_only=True)
        self.assertEqual(12,len(seen));self.assertEqual(12,r["reviewedTopicCount"]);self.assertEqual([],r["legalGuard"]["issues"])

    def test_api_failure_does_not_fallback(self):
        seen=[]
        class M:
            def generate(self,stage,payload,schema,instructions,max_tokens):
                seen.append(stage);raise kb.Blocked("TEST_MODEL_TRANSPORT_FAILURE")
        with self.assertRaisesRegex(kb.Blocked,"TEST_MODEL_TRANSPORT_FAILURE"):
            v3.analyze_v3(self.b,self.index,M(),single_topic="PAYMENT",targeted=True,legal_only=True)
        self.assertEqual(["LEGAL:PAYMENT"],seen)


if __name__ == "__main__": unittest.main(verbosity=2)
