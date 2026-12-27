"""Contract-evidence plumbing checks using synthetic contract facts, no AI inference."""
import copy
import unittest

import legal_kb as kb
from legal_search import LegalSearch, load_snapshot
from legal_review_basis import evidence_packet, validate_review_output, TOPICS
from test_contract_basis import basis_fixture


class LocalEvidenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stage = kb.HERE / "data" / "initial-20261221"
        exported = kb.HERE / "data" / "snapshot-db.hex"
        if not exported.is_file() or not (stage / "batch.json").is_file():
            raise unittest.SkipTest("No real local statute snapshot; no fake fallback")
        snap, as_of, articles, _ = load_snapshot(exported, stage, kb.HERE / "source_plan.json")
        cls.index = LegalSearch(snap, as_of, articles)
        cls.packet = evidence_packet(basis_fixture(), cls.index, as_of)

    def synthetic_abstention(self):
        result = {k: copy.deepcopy(self.packet[k]) for k in ("guard", "basisDigest", "snapshotSha256", "asOfKst")}
        result["findings"] = [{"topic": topic, "status": "INSUFFICIENT_EVIDENCE", "reason": "합성 검증용 보류 문장",
                               "applicationConditions": [], "citations": []} for topic in TOPICS]
        return result

    def test_all_topics_local_and_unverified(self):
        self.assertEqual(12, len(self.packet["topics"]))
        self.assertEqual("PROHIBITED", self.packet["externalTransfer"])
        self.assertTrue(all(t["applicability"] == "UNVERIFIED" for t in self.packet["topics"]))

    def test_wrong_as_of_abstains(self):
        with self.assertRaisesRegex(kb.Blocked,"UNVERIFIED_LEGAL_AS_OF"):
            evidence_packet(basis_fixture(),self.index,"2025-01-01")

    def test_scope_candidates_remain_fact_only(self):
        from clause_review import select_evidence
        scope = next(t for t in self.packet["topics"] if t["topic"] == "SCOPE")
        self.assertTrue({"001706:664","000751:38"} <= {a["citation_id"] for a in scope["candidates"]})
        self.assertEqual((None, None), select_evidence(self.packet, "WORK_SCOPE"))
        self.assertEqual(self.packet["legalDecision"], "NOT_EXECUTED")

    def test_conditional_sources_are_retrieved_but_not_model_citations(self):
        from clause_review import select_evidence
        required = {
            "SCOPE": ("WORK_SCOPE", {"001706:664": ["A0664.00"]}),
            "SCHEDULE": ("WORK_DATES", {"001706:387": ["A0387.00/P0001", "A0387.00/P0002"]}),
            "ACCEPTANCE": ("ACCEPTANCE", {"001590:9": ["A0009.00/P0001"]}),
            "CHANGE": ("AMENDMENT", {"000751:38": ["A0038.00/P0002"],
                                     "003989:30": ["A0030.00/I0002", "A0030.00/I0003"]}),
            "CONFIDENTIALITY": ("CONFIDENTIALITY", {"000308:2": ["A0002.00/I0002"]}),
            "TERMINATION": ("EXIT_TERMS", {"001706:548": ["A0548.00/P0001"]}),
        }
        for topic, (task, sources) in required.items():
            with self.subTest(topic=topic):
                group = next(t for t in self.packet["topics"] if t["topic"] == topic)
                articles = {a["citation_id"]: a for a in group["candidates"]}
                self.assertEqual("UNVERIFIED", group["applicability"])
                self.assertEqual((None, None), select_evidence(self.packet, task))
                for key, locators in sources.items():
                    self.assertIn(key, articles)
                    self.assertTrue(set(locators) <= {f["locator"] for f in articles[key]["fragments"]})
                if topic == "CONFIDENTIALITY":
                    self.assertEqual("000308:2", group["candidates"][0]["citation_id"])

    def test_abstention_not_legal_approval(self):
        r = validate_review_output(self.packet, self.synthetic_abstention())
        self.assertEqual("CITATION_TRACE_CHECKED_EXPERT_REVIEW_REQUIRED", r["status"])
        self.assertEqual("NOT_DETERMINED", r["legalValidity"])
        self.assertFalse(r["allowCommit"])

    def test_unknown_citation_and_unapproved_decision(self):
        p = self.synthetic_abstention(); p["findings"][0].update(status="CONTRACT_INVALID", citations=[{
            "citationId":"999:99","locator":"A9999.00","fragmentSha256":"a"*64}])
        issues = validate_review_output(self.packet,p)["issues"]
        self.assertIn("UNVERIFIED_CITATION:SCOPE",issues)
        self.assertIn("UNAUTHORIZED_LEGAL_DECISION:SCOPE",issues)

    def test_real_fragment_tracking_and_missing_conditions(self):
        p = self.synthetic_abstention()
        a = self.packet["topics"][0]["candidates"][0]
        fragment = next(f for f in a["fragments"] if f["original_text"].strip())
        p["findings"][0].update(status="POTENTIAL_RISK_NEEDS_REVIEW",citations=[{"citationId":a["citation_id"],
            "locator":fragment["locator"],"fragmentSha256":fragment["fragment_sha256"]}])
        self.assertIn("MISSING_EVIDENCE_OR_APPLICABILITY:SCOPE",validate_review_output(self.packet,p)["issues"])
        p["findings"][0]["applicationConditions"] = ["합성 검증용 적용 전제"]
        self.assertEqual([],validate_review_output(self.packet,p)["issues"])
        p["findings"][0]["citations"][0]["fragmentSha256"] = "f"*64
        self.assertIn("UNVERIFIED_CITATION:SCOPE",validate_review_output(self.packet,p)["issues"])

    def test_other_snapshot_and_missing_topic(self):
        p = self.synthetic_abstention(); p["snapshotSha256"] = "0"*64; p["findings"].pop()
        issues = validate_review_output(self.packet,p)["issues"]
        self.assertIn("STALE_OR_FOREIGN:snapshotSha256",issues); self.assertIn("MISSING_REVIEW_TOPICS",issues)


if __name__ == "__main__": unittest.main(verbosity=2)
