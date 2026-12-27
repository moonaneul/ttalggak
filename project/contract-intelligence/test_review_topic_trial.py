"""Local development gates. No inference, no DB writes."""
from copy import deepcopy
import unittest
import hybrid_review_v2 as v2
import hybrid_review_v4 as v4
import payment_timing
from legal_review_basis import evidence_packet, TOPICS
import review_topic_trial as trial
from local_trial_cases import make_case, TRANSFER_CASE
import source_bound_contract as sb
import legal_kb as kb


class TopicGate(unittest.TestCase):
    def test_prompt_isolation(self):
        for topic in TOPICS:
            prompt = payment_timing.Adapter.prompt_for(topic)
            self.assertEqual(topic == "PAYMENT", "paymentTiming" in prompt)
            if topic != "PAYMENT":
                self.assertEqual(v4.PROMPT, prompt)

    def test_joint_ip_question_is_not_supported_by_one_article(self):
        raw = dict(status="POTENTIAL_RISK_NEEDS_REVIEW", applicabilityCheckCode="MORE_FACTS_REQUIRED",
                   contractQuestion="소스코드 전달 조건에서 저작권의 양도 또는 이용허락이 명시되어 있나요?")
        outcome = trial.assess("IP_TRANSFER", raw, {"citations":[{"citationId":"000798:45"}]})
        self.assertIn("QUESTION_AND_REFERENCE_MISMATCH", outcome["issues"])
        self.assertEqual("HELD", outcome["state"])

    def test_contract_party_relationship_unknown(self):
        raw = dict(status="POTENTIAL_RISK_NEEDS_REVIEW", applicabilityCheckCode="ACTUAL_INSPECTION",
                   contractQuestion="예약 CSV 목록이 일치하는지 어떤 방법으로 검수하나요?")
        outcome = trial.assess("ACCEPTANCE", raw, {"citations":[{"citationId":"001590:9"}]})
        self.assertEqual(["SUBCONTRACT_RELATION_UNVERIFIED"], outcome["issues"])
        self.assertFalse(outcome["allowCommit"])

    def test_missing_or_foreign_field_halts_before_inference(self):
        for topic, state in (("IP", "UNRESOLVED"), ("IP", "PROPOSAL_ONLY"), ("DEFECT","SAVED_DRAFT_VALUE")):
            with self.assertRaises(kb.Blocked):
                trial.restrict("IP_LICENSE", {"topic":topic}, {}, {"sourceCodeClause":{"state":state}})

    def test_nonselected_notice_period_and_unverified_roles_held(self):
        for phrase in ("10일 이내에", "열흘 이내에", "원사업자가", "수급사업자가"):
            raw = dict(status="POTENTIAL_RISK_NEEDS_REVIEW", applicabilityCheckCode="ACTUAL_INSPECTION",
                       contractQuestion=f"예약 목록 일치 검수 후 {phrase} 통지하나요?")
            outcome = trial.assess("ACCEPTANCE", raw, {"citations":[{"citationId":"001590:9"}]})
            self.assertIn("POSSIBLE_UNSUPPORTED_PREMISE", outcome["issues"])
            self.assertEqual("HELD", outcome["state"])

    def test_label_cannot_override_a_different_locator(self):
        ref = {"citationId":"001590:9", "locator":"A0009.00/P0001"}
        fragment = {"locator":"A0009.00/P0002", "text":"①"}
        self.assertFalse(trial.permitted_paragraph(ref, fragment, {"001590:9":("①",)}))

    def test_verified_snapshot_fact_and_paragraph_isolation(self):
        data = kb.HERE/"data"
        if not (data/"snapshot-db.hex").exists():
            self.skipTest("Verified DB snapshot unavailable")
        snap, date, articles, _ = trial.load_snapshot(data/"snapshot-db.hex", data/"initial-20261221", kb.HERE/"source_plan.json")
        self.assertEqual(trial.SNAPSHOT, snap)
        basis = make_case(TRANSFER_CASE)
        before = deepcopy(basis)
        view = sb.model_render_view(sb.assemble(basis))
        packet = evidence_packet(basis, trial.LegalSearch(snap,date,articles), date)
        for task, (field, targets, _, _) in trial.POLICIES.items():
            topic = trial.topic_for(task)
            evidence = next(t for t in packet["topics"] if t["topic"] == topic)
            _, shown, refs, coverage = v2.review_evidence(evidence)
            payload = {"basisFields":deepcopy(basis), "topic":topic, "coverage":coverage, "evidence":shown}
            lookup, facts = trial.restrict(task, payload, refs, view)
            self.assertEqual([field], list(facts))
            self.assertEqual(set(targets), {r["citationId"] for r in lookup.values()})
            self.assertEqual(sum(map(len, targets.values())), len(lookup))
            self.assertNotIn(b"paymentClause", kb.canonical(payload))
            self.assertEqual(lookup.keys(), {f["referenceId"] for a in payload["evidence"]
                                             for f in a["fragments"] if f["referenceRole"]=="SOURCE_EXCERPT_SELECTABLE"})
            with self.assertRaisesRegex(kb.Blocked, "NO_MATCHING_TOPIC_EVIDENCE"):
                trial.restrict(task, payload, {}, view)
        self.assertEqual(before, basis)
