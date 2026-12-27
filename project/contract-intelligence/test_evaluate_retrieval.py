"""Test scorer mechanics only. No holdout data or actual model output."""
import json
import unittest
from types import SimpleNamespace

import legal_kb as kb
from evaluate_holdout import score
from legal_search import MODES


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.index = SimpleNamespace(as_of="2000-01-01",snapshot="a"*64,
                                     articles=[SimpleNamespace(key="test-label")], retrieve=self.retrieve)
        self.cases = [{"id":str(i), "topic":"SCOPE", "query":"private-test-"+str(i),
                       "relevant":["test-label"]} for i in range(24)]
        self.doc = {"scope":"REVIEWER_FROZEN_RETRIEVAL_V1","asOfKst":self.index.as_of,
                    "snapshotSha256":self.index.snapshot,"cases":self.cases}

    def retrieve(self, query, mode, k, as_of):
        candidates = [] if query.startswith("empty") else [{"citation_id":"test-label"}]
        return {"snapshot_sha256":self.index.snapshot,"as_of_kst":as_of,"candidates":candidates,
                "status":"CANDIDATES_REQUIRE_REVIEW" if candidates else "NEEDS_REVIEW",
                "reason":"APPLICABILITY_UNVERIFIED" if candidates else "NO_LEXICAL_MATCH"}

    def report(self):
        raw = kb.canonical(self.doc)
        return score(self.index,raw,kb.digest(raw))

    def test_denominators_and_aggregate_only(self):
        self.cases[0].update(query="empty one",relevant=[])
        self.cases[1].update(relevant=[])
        report = self.report()
        for mode in MODES:
            result = report["summary"][mode]
            self.assertEqual((22,1,1,1),tuple(result[k] for k in ("labeled_count","hit_rate","macro_recall","mrr")))
            self.assertEqual((2,0.5,1),tuple(result[k] for k in ("no_candidate_count","abstention_rate","false_returns")))
        for marker in ("private-test","test-label","empty one","SCOPE"):
            self.assertNotIn(marker,json.dumps(report))

    def test_absent_group_is_not_a_perfect_or_zero_score(self):
        self.assertIsNone(self.report()["summary"]["contract"]["abstention_rate"])
        for c in self.cases:
            c.update(relevant=[])
        result = self.report()["summary"]["contract"]
        for key in ("hit_rate","macro_recall","mrr"):
            self.assertIsNone(result[key])
        self.assertEqual(24,result["false_returns"])

    def test_version_and_frozen_hash(self):
        with self.assertRaisesRegex(kb.Blocked,"HOLDOUT_HASH_MISMATCH"):
            score(self.index,kb.canonical(self.doc),"0"*64)
        self.doc["snapshotSha256"]="b"*64
        with self.assertRaisesRegex(kb.Blocked,"HOLDOUT_VERSION_MISMATCH"):
            self.report()

    def test_identity_and_overlap(self):
        dev = json.loads((kb.HERE/"retrieval_dev_cases.json").read_bytes())["cases"][0]["query"]
        for update, reason in (({"query":dev.replace(" ","")+"!!"},"DEVELOPMENT_QUERY_REUSED"),
                               ({"query":"영업비밀 보호 비밀유지 의무 침해"},"DEVELOPMENT_QUERY_REUSED"),
                               ({"query":"PRIVATE TEST 1"},"DUPLICATE_HOLDOUT_QUERY"),
                               ({"id":"1"},"INVALID_OR_DUPLICATE_ID"),
                               ({"relevant":["unknown"]},"EVALUATION_LABEL_ABSENT_FROM_CORPUS")):
            original = self.cases[0]
            self.cases[0] = dict(original,**update)
            with self.assertRaisesRegex(kb.Blocked,reason):
                self.report()
            self.cases[0] = original
        self.cases.pop()
        with self.assertRaisesRegex(kb.Blocked,"INSUFFICIENT_HOLDOUT_CASES"):
            self.report()

    def test_wrong_date_is_not_counted_as_abstention(self):
        self.index.retrieve=lambda *a,**kw: dict(self.retrieve(*a,**kw),reason="UNVERIFIED_AS_OF")
        self.cases[0].update(query="empty stale",relevant=[])
        with self.assertRaisesRegex(kb.Blocked,"INVALID_RETRIEVAL_STATE"):
            self.report()
