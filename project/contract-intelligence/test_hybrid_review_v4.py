"""H4 offline contract guard and new synthetic transfer-case plumbing."""
import copy
import unittest

import hybrid_review_v3 as v3
import hybrid_review_v4 as v4
import hybrid_review_v2 as v2
import legal_kb as kb
import local_trial_cases as cases
import source_bound_contract as sb
from legal_review_basis import evidence_packet
from legal_search import LegalSearch, load_snapshot


class CodedLegalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = kb.HERE / "data"
        if not (data / "snapshot-db.hex").is_file(): raise unittest.SkipTest("Verified DB snapshot unavailable")
        snap,date,articles,_=load_snapshot(data/"snapshot-db.hex",data/"initial-20261221",kb.HERE/"source_plan.json")
        cls.index=LegalSearch(snap,date,articles)
        cls.b=cases.make_case(cases.TRANSFER_CASE)
        packet=evidence_packet(cls.b,cls.index,date)
        _,_,cls.lookup,_=v2.review_evidence(next(t for t in packet["topics"] if t["topic"]=="PAYMENT"))
        view=sb.model_render_view(sb.assemble(cls.b))
        cls.view={k:view[k] for k in ("amountWon","payments","paymentClause","additionalCosts","sourceCodeClause","defectSupportClause","cancellationClause")}

    @staticmethod
    def raw():
        return {"topic":"PAYMENT","status":"POTENTIAL_RISK_NEEDS_REVIEW","focusCode":"PAYMENT_DEADLINE",
                "factId":"paymentClause","primaryReferenceId":"E006","additionalReferenceIds":[],
                "applicabilityCheckCode":"AGREED_PAYMENT_TIMING",
                "contractQuestion":"내부 결재가 지연되는 경우에도 적용할 최종 지급 기일을 합의했나요?"}

    def test_server_catalog_provenance_and_exact_source_binding(self):
        r=self.raw(); original=copy.deepcopy(r)
        finding, structured=v4.bind("PAYMENT",self.lookup,self.view,r)
        self.assertEqual(original,r)
        self.assertEqual([self.lookup["E006"]],finding["citations"])
        self.assertEqual(r["contractQuestion"],structured["contractQuestion"])
        self.assertEqual([v4.check_options("PAYMENT")["AGREED_PAYMENT_TIMING"]],finding["applicationConditions"])
        self.assertEqual("SERVER_FACTUAL_CHECK_CATALOG_MODEL_SELECTED",structured["applicationQuestionOrigin"])
        self.assertEqual("UNVERIFIED",structured["legalApplicability"])
        self.assertEqual(self.view["paymentClause"],structured["sourceFact"])

    def test_H3_observed_response_remains_rejected_not_rewritten(self):
        old={"topic":"PAYMENT","status":"POTENTIAL_RISK_NEEDS_REVIEW","focusCode":"PAYMENT_TRIGGER",
             "factId":"paymentClause","primaryReferenceId":"E006","additionalReferenceIds":[],
             "applicationQuestion":"계약에서 '합성 납품 후 지급'이 적용되는 경우, 이 지급 조건이 민법 제665조의 지급시기 규정에 해당하는지 확인해 주세요?",
             "contractQuestion":"합성 납품 후 지급이 이루어질 경우, 당사자 간에 이에 대한 구체적인 납품 완료 기준을 정했나요?"}
        with self.assertRaisesRegex(kb.Blocked,"LEGAL_QUESTION_CONTAINS_STATUTE_OR_DEFINITIVE_CLAIM"):
            v3.bind("PAYMENT",self.lookup,self.view,old)
        with self.assertRaisesRegex(kb.Blocked,"INVALID_CODED_LEGAL_SCHEMA"):
            v4.bind("PAYMENT",self.lookup,self.view,old)

    def test_unknown_cross_topic_code_and_reference_are_not_accepted(self):
        for key,value in (("applicabilityCheckCode","DATA_HANDLING"),("applicabilityCheckCode","법령을 위반했습니다"),
                          ("primaryReferenceId","NONE"),("primaryReferenceId","E999"),("factId","foreignProject"),
                          ("focusCode","IP_RIGHTS")):
            r=self.raw();r[key]=value
            with self.assertRaisesRegex(kb.Blocked,"INVALID_CODED_LEGAL_SCHEMA"):
                v4.bind("PAYMENT",self.lookup,self.view,r)

    def test_citation_or_legal_claim_in_contract_question_still_blocked(self):
        for q in ("민법 제665조가 적용되나요?", "법적으로 무효입니다. 확인했나요?", "E006의 계약을 확인했나요?"):
            r=self.raw();r["contractQuestion"]=q
            with self.assertRaisesRegex(kb.Blocked,"LEGAL_QUESTION_CONTAINS_STATUTE_OR_DEFINITIVE_CLAIM"):
                v4.bind("PAYMENT",self.lookup,self.view,r)

    def test_duplicate_reference_and_none_plus_reference_rejected(self):
        r=self.raw();r["additionalReferenceIds"]=["E006"]
        with self.assertRaisesRegex(kb.Blocked,"INVALID_OR_FOREIGN_LEGAL_REFERENCE"):
            v4.bind("PAYMENT",self.lookup,self.view,r)
        r=self.raw();r["status"]="INSUFFICIENT_EVIDENCE";r["primaryReferenceId"]="NONE";r["additionalReferenceIds"]=["E006"]
        with self.assertRaisesRegex(kb.Blocked,"ADDITIONAL_REFERENCE_WITHOUT_PRIMARY"):
            v4.bind("PAYMENT",self.lookup,self.view,r)

    def test_no_evidence_holds_judgment_without_citations(self):
        r=self.raw();r.update(status="INSUFFICIENT_EVIDENCE",primaryReferenceId="NONE",focusCode="INSUFFICIENT_INFORMATION",
                             applicabilityCheckCode="MORE_FACTS_REQUIRED")
        f,s=v4.bind("PAYMENT",{},self.view,r)
        self.assertEqual([],f["citations"]);self.assertIn("판단을 보류",f["reason"])
        self.assertTrue(s["requiresExpertReview"])

    def test_new_transfer_fixture_fixed_digest_and_factual_terms(self):
        self.assertEqual("ab76390439e552faaa7592de9d4d4e9ccaf4b74c9133b177be1b324a3e4627da",kb.content_hash(self.b))
        self.assertNotEqual(cases.make_case("application-saved")["guard"],self.b["guard"])
        self.assertEqual(2400000,self.b["amountWon"]);self.assertEqual(21,self.b["durationDays"])
        self.assertIsNone(self.b["payments"][0]["dueDate"]);self.assertIn("내부 결재",self.b["savedTerms"]["paymentClause"])
        self.assertIn("NOT_BLIND_ACCEPTANCE",cases.purpose(cases.TRANSFER_CASE))

    def test_transfer_execution_one_call_and_exact_unchanged_basis(self):
        seen=[];checks={};base=self;before=copy.deepcopy(self.b)
        class M:
            def generate(self,stage,payload,schema,instructions,max_tokens):
                seen.append(stage)
                assert payload["basisFields"]["payments"][0]["dueDate"] is None
                assert "AGREED_PAYMENT_TIMING" in payload["applicabilityCheckOptions"]
                return base.raw()
        r=v4.analyze_v4(self.b,self.index,M(),single_topic="PAYMENT",targeted=True,legal_only=True,
                        checkpoint=lambda k,d:checks.update({k:d}))
        self.assertEqual(before,self.b);self.assertEqual(["LEGAL:PAYMENT"],seen)
        self.assertEqual("HYBRID_LEGAL_ONLY_REVIEW_REQUIRED",r["status"])
        self.assertEqual([],r["legalGuard"]["issues"])
        self.assertFalse(r["allowCommit"]);self.assertFalse(r["fullPipelineExecutedThisRun"])
        self.assertIn("LEGAL_FOCUS:PAYMENT",checks)

    def test_all_twelve_topics_have_controlled_check_catalog_and_binding(self):
        from legal_review_basis import TOPICS
        self.assertEqual(set(TOPICS),set(v4.TOPIC_CHECKS))
        seen=[]
        class M:
            def generate(self,stage,payload,schema,instructions,max_tokens):
                t=payload["topic"];seen.append(t)
                refs=[f["referenceId"] for a in payload["evidence"] for f in a["fragments"] if f["referenceRole"]=="SOURCE_EXCERPT_SELECTABLE"]
                r={"topic":t,"status":"POTENTIAL_RISK_NEEDS_REVIEW" if refs else "INSUFFICIENT_EVIDENCE",
                   "focusCode":next(iter(payload["focusOptions"])),"factId":payload["eligibleFactIds"][0],
                   "primaryReferenceId":refs[0] if refs else "NONE","additionalReferenceIds":[],
                   "applicabilityCheckCode":next(iter(payload["applicabilityCheckOptions"])),
                   "contractQuestion":"기존 계약에 관한 추가 확인이 필요한가요?"}
                return r
        r=v4.analyze_v4(self.b,self.index,M(),targeted=True,legal_only=True)
        self.assertEqual(12,len(seen));self.assertEqual([],r["legalGuard"]["issues"])

    def test_transport_failure_still_stops(self):
        class M:
            def generate(self,*args): raise kb.Blocked("TEST_MODEL_TRANSPORT_FAILURE")
        with self.assertRaisesRegex(kb.Blocked,"TEST_MODEL_TRANSPORT_FAILURE"):
            v4.analyze_v4(self.b,self.index,M(),single_topic="PAYMENT",targeted=True,legal_only=True)


if __name__=="__main__": unittest.main(verbosity=2)
