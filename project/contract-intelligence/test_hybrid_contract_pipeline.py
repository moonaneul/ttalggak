"""Offline hybrid boundary tests with real verified law snapshot where available.

Scripted model responses exercise software contracts, not model quality.
"""
import copy
import unittest

import legal_kb as kb
import source_bound_contract as sb
import hybrid_contract_pipeline as hp
from legal_search import LegalSearch, load_snapshot
from legal_review_basis import evidence_packet
from local_contract_pipeline import fact_rows
from test_contract_basis import basis_fixture


class SourceBoundTest(unittest.TestCase):
    def test_saved_exact_original_source_and_no_model_write(self):
        b = basis_fixture(True); before = copy.deepcopy(b); draft = sb.assemble(b)
        rendered = {s["factId"]: s for s in draft["sections"] + draft["referenceSections"]}
        self.assertEqual(14, len(rendered)); self.assertEqual(b, before)
        for r in fact_rows(b):
            self.assertEqual(r["value"], rendered[r["id"]]["sourceValue"])
            self.assertFalse(rendered[r["id"]]["editableByModel"])
        rid = "requirement:" + b["items"][0]["requirementId"]
        self.assertIn(b["items"][0]["text"], [x["text"] for x in rendered[rid]["blocks"]])
        self.assertIn(b["criteria"][0]["environmentJson"], [x["text"] for x in rendered["criteria"]["blocks"]])
        self.assertEqual("SOURCE_RENDER_EXACT_MATCH_ONLY", sb.compare_against_source(b, draft)["status"])
        self.assertFalse(sb.compare_against_source(b, draft)["aiAccuracyMeasured"])

    def test_incomplete_and_direct_never_infer_terms(self):
        for direct in (True, False):
            b = basis_fixture(False, direct); b["items"][0]["scopeType"] = "DEFERRED"
            d = sb.assemble(b); sections = {s["factId"]: s for s in d["sections"]}
            self.assertTrue(all(sections[k]["sourceValue"] is None for k in ("schedule", "criteria", "payments", "paymentClause")))
            self.assertIn("협의 필요", sections["schedule"]["stateLabel"])
            self.assertTrue(all(s["state"] == "PROPOSAL_ONLY" for s in d["referenceSections"]))
            self.assertEqual(2, len(d["referenceSections"]))

    def test_changed_amount_prose_and_stale_guard_rejected(self):
        b = basis_fixture(True); d = sb.assemble(b)
        d["sections"][0]["blocks"][0]["text"] = "1억 원"
        self.assertEqual(["SOURCE_DRAFT_FIELD_MISMATCH:sections"], sb.compare_against_source(b, d)["issues"])
        d = sb.assemble(b); b["guard"]["revisionId"] = "42"
        self.assertIn("SOURCE_DRAFT_FIELD_MISMATCH:guard", sb.compare_against_source(b, d)["issues"])

    def test_excluded_requirement_never_presented_as_included(self):
        b = basis_fixture(False); b["items"][0]["scopeType"] = "EXCLUDED"; d = sb.assemble(b)
        s = next(s for s in d["sections"] if s["factId"].startswith("requirement:"))
        self.assertEqual("EXCLUDED", s["state"]); self.assertIn("개발 범위 제외", s["stateLabel"])

    def test_suggestion_invalid_never_mutates_source(self):
        b = basis_fixture(True); rows = fact_rows(b); d = sb.assemble(b); before = copy.deepcopy(d)
        suggestions = {r["id"]: {"kind": "NO_SUGGESTION", "text": ""} for r in rows}
        suggestions["amountWon"] = {"kind": "WORDING_SUGGESTION", "text": "총액은 999999원이다."}
        got = hp.classify_suggestions(rows, {"status":"ADVISORY_ONLY", "suggestions":suggestions})
        bad = next(g for g in got if g["factId"] == "amountWon")
        self.assertEqual("REJECTED_NOT_APPLIED", bad["status"]); self.assertTrue(bad["issues"]); self.assertFalse(bad["applied"])
        self.assertEqual(before, d)


class ScriptedHybridOnly:
    def __init__(self, mode=None): self.calls=[]; self.mode=mode; self.payloads={}
    def generate(self, stage, payload, schema, instructions, max_tokens):
        self.calls.append(stage); self.payloads[stage] = copy.deepcopy(payload)
        if stage == "DRAFT_GUIDANCE":
            values = {i: {"kind":"NO_SUGGESTION", "text":""} for i in payload["facts"]}
            values["amountWon"] = {"kind":"WORDING_SUGGESTION", "text":"합성 오류 999999원이다."}
            if self.mode == "fail": raise kb.Blocked("MODEL_TEST_FAILURE")
            return {"status":"ADVISORY_ONLY", "suggestions":values}
        if stage == "CONSISTENCY":
            return {"status":"REVIEW_ONLY", "review":{i:{"status":"INSUFFICIENT_INFORMATION", "reason":"합성 소프트웨어 검증"} for i in payload["facts"]}}
        refs = [f["referenceId"] for a in payload["evidence"] for f in a["fragments"]]
        if self.mode == "foreign": refs = ["E999"]
        return {"topic":payload["topic"], "status":"INSUFFICIENT_EVIDENCE", "reason":"합성 소프트웨어 검증",
                "applicationConditions":[], "referenceIds":refs[:1]}


class HybridSnapshotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = kb.HERE / "data"
        if not (data / "snapshot-db.hex").is_file(): raise unittest.SkipTest("Verified DB snapshot unavailable")
        snap, date, articles, _ = load_snapshot(data / "snapshot-db.hex", data / "initial-20261221", kb.HERE / "source_plan.json")
        cls.index = LegalSearch(snap, date, articles)

    def test_three_separate_stages_and_exact_citation_binding(self):
        b = basis_fixture(True); scripted = ScriptedHybridOnly(); result = hp.analyze_hybrid(b, self.index, scripted, single_topic="PAYMENT")
        self.assertEqual(["DRAFT_GUIDANCE", "CONSISTENCY", "LEGAL:PAYMENT"], scripted.calls)
        self.assertEqual("HYBRID_PARTIAL_REVIEW_REQUIRED", result["status"]); self.assertFalse(result["allowCommit"])
        self.assertFalse(result["modelGeneratedAuthoritativeDraft"])
        self.assertEqual(sb.assemble(b), result["sourceBoundDraft"])
        self.assertNotIn("999999", str(scripted.payloads["LEGAL:PAYMENT"]))
        self.assertEqual("REJECTED_NOT_APPLIED", next(s for s in result["draftGuidance"] if s["factId"]=="amountWon")["status"])
        ref = result["legalReviewRaw"][0]["referenceIds"][0]; bound = result["legalReferenceBindings"][0]["references"][ref]
        self.assertEqual([bound], result["legalReview"]["findings"][0]["citations"])
        self.assertEqual([], result["legalGuard"]["issues"])

    def test_foreign_alias_and_api_failure_stop(self):
        b = basis_fixture(True)
        fail = ScriptedHybridOnly("fail")
        with self.assertRaisesRegex(kb.Blocked, "MODEL_TEST_FAILURE"): hp.analyze_hybrid(b, self.index, fail, single_topic="PAYMENT")
        self.assertEqual(["DRAFT_GUIDANCE"], fail.calls)
        foreign = ScriptedHybridOnly("foreign")
        with self.assertRaisesRegex(kb.Blocked, "INVALID_HYBRID_LEGAL_SCHEMA"): hp.analyze_hybrid(b, self.index, foreign, single_topic="PAYMENT")
        self.assertEqual(3, len(foreign.calls))

    def test_whole_articles_exact_fragment_aliases(self):
        packet = evidence_packet(basis_fixture(), self.index, self.index.as_of)
        for topic in packet["topics"]:
            selected, lean, refs, coverage = hp.compact_topic(topic)
            self.assertEqual(len(topic["candidates"]), coverage["providedArticles"]+len(coverage["omittedCitationIds"]))
            for a in selected["candidates"]: self.assertIn(a, topic["candidates"])
            for a in lean:
                for f in a["fragments"]:
                    r = refs[f["referenceId"]]
                    original = next(x for ar in selected["candidates"] if ar["citation_id"] == r["citationId"] for x in ar["fragments"] if x["locator"] == r["locator"])
                    self.assertEqual(original["original_text"], f["text"]); self.assertEqual(original["fragment_sha256"], r["fragmentSha256"])

    def test_all_twelve_topics(self):
        script = ScriptedHybridOnly(); result = hp.analyze_hybrid(basis_fixture(True), self.index, script)
        self.assertEqual(14, len(script.calls)); self.assertEqual(12, result["reviewedTopicCount"])
        self.assertEqual("HYBRID_FULL_REVIEW_REQUIRED", result["status"])


if __name__ == "__main__": unittest.main(verbosity=2)
