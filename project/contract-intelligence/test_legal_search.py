"""Software checks; real snapshot checks run only with a local collected batch."""
import json
from pathlib import Path
import tempfile
import unittest

import legal_kb as kb
from legal_search import Article, LegalSearch, load_snapshot, snapshot_query


class SearchTest(unittest.TestCase):
    def setUp(self):
        # Synthetic software-only fixture. Never put in the official DB or a
        # legal model prompt. The production loader rejects synthetic plans.
        self.index = LegalSearch("a" * 64, "2026-12-21", [Article(
            "099999", "999999", "2026-01-01", "합성시험법", 1, 0, "2026-01-01", "합성 문장",
            "https://example.invalid/", "b" * 64, "c" * 64,
            ({"original_text": "합성문서 검색 검증용 테스트 문장", "locator": "A0001.00"},))])

    def test_exact_source_not_rewritten(self):
        result = self.index.retrieve("검색 검증", "bigram")
        self.assertEqual("CANDIDATES_REQUIRE_REVIEW", result["status"])
        self.assertEqual("UNVERIFIED", result["candidates"][0]["applicability"])
        self.assertEqual("합성문서 검색 검증용 테스트 문장", result["candidates"][0]["fragments"][0]["original_text"])

    def test_wrong_date_refuses(self):
        result = self.index.retrieve("검증", as_of="2025-01-01")
        self.assertEqual("UNVERIFIED_AS_OF", result["reason"])
        self.assertFalse(result["candidates"])

    def test_no_match_abstains(self):
        result = self.index.retrieve("zzzzqzxqzz", "hybrid")
        self.assertEqual("NO_LEXICAL_MATCH", result["reason"])
        self.assertFalse(result["candidates"])

    def test_query_and_k_limits(self):
        for query in ("", "x" * 513):
            with self.assertRaises(kb.Blocked): self.index.retrieve(query)
        with self.assertRaises(kb.Blocked): self.index.retrieve("검색", k=21)

    def test_sql_injection_rejected(self):
        with self.assertRaises(kb.Blocked): snapshot_query("' OR 1=1")
        statement = snapshot_query("a" * 64)
        self.assertIn("d.provider='MOLEG_LAW_OPEN_DATA'", statement)
        self.assertIn("v.document_id=d.document_id", statement)


class ActualSnapshotTest(unittest.TestCase):
    stage = kb.HERE / "data" / "initial-20261221"
    exported = kb.HERE / "data" / "snapshot-db.hex"
    plan = kb.HERE / "source_plan.json"

    @classmethod
    def setUpClass(cls):
        if not cls.exported.is_file() or not (cls.stage / "batch.json").is_file():
            raise unittest.SkipTest("Local actual data not present; no API or fake fallback")
        cls.snapshot, cls.date, cls.articles, cls.excluded = load_snapshot(cls.exported, cls.stage, cls.plan)

    def test_pinned_source_only(self):
        self.assertEqual(12, len({a.law_id for a in self.articles}))
        self.assertEqual(2500, len(self.articles))
        self.assertEqual(106, self.excluded["deleted_article"])
        self.assertEqual({"284415"}, {a.mst for a in self.articles if a.law_id == "001706"})
        self.assertTrue(all(a.effective_on <= self.date for a in self.articles))

    def test_scope_search_regression_and_other_development_rankings(self):
        index = LegalSearch(self.snapshot, self.date, self.articles)
        cases = json.loads((kb.HERE / "retrieval_dev_cases.json").read_bytes())["cases"]
        for case in cases:
            with self.subTest(case=case["id"]):
                found = index.retrieve(case["query"], "contract", 5, self.date)["candidates"]
                if case["topic"] == "개발범위":
                    self.assertTrue(set(case["relevant"]) <= {a["citation_id"] for a in found})
                else:
                    self.assertEqual(found, index.retrieve(case["query"], "bigram", 5, self.date)["candidates"])

    def test_scope_variants_keep_original_sources_and_date_guard(self):
        index = LegalSearch(self.snapshot, self.date, self.articles)
        sources = {a.key:a for a in self.articles}
        for query in ("외주 개발 계약의 범위와 납품할 결과물 완성 기준은?",
                      "홈페이지 구축 용역의 과업 내용과 완성 후 대가를 약정한다",
                      "도급인이 보수를 주고 수급인이 완성할 업무 범위"):
            with self.subTest(query=query):
                found = index.retrieve(query, "contract", 5, self.date)["candidates"]
                ids = {a["citation_id"] for a in found}
                self.assertEqual(len(ids), 5)
                self.assertTrue({"001706:664", "000751:38"} <= ids)
                self.assertEqual(index.retrieve(query, "contract", 1, self.date)["candidates"], found[:1])
                for a in found:
                    self.assertEqual(a, sources[a["citation_id"]].evidence(a["retrieval_score"]))
                    self.assertEqual(a["applicability"], "UNVERIFIED")
                self.assertEqual(index.retrieve(query, "contract", 5, "2000-01-01")["candidates"], [])

    def test_other_kinds_of_scope_do_not_trigger_contract_expansion(self):
        index = LegalSearch(self.snapshot, self.date, self.articles)
        for query in ("개발한 프로그램의 사용 허락 범위", "도급 계약의 보수 지급 시기", "계약 범위", "zzzzqzxqzz",
                      "외주 개발 업무 범위 변경과 추가비용", "도급 과업 내용 조정에 따른 기간 연장"):
            self.assertEqual(index.retrieve(query, "contract")["candidates"],
                             index.retrieve(query, "bigram")["candidates"])

    def test_db_partial_export_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "partial.hex"
            with self.exported.open(encoding="ascii") as source:
                p.write_text(source.readline(), encoding="ascii")
            with self.assertRaisesRegex(kb.Blocked, "INCOMPLETE_DB_EXPORT"):
                load_snapshot(p, self.stage, self.plan)

    def test_tampered_db_row_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "tampered.hex"
            with self.exported.open(encoding="ascii") as source:
                row = json.loads(bytes.fromhex(source.readline()))
            row["original_text"] += "tamper"
            p.write_text(kb.canonical(row).hex() + "\n", encoding="ascii")
            with self.assertRaisesRegex(kb.Blocked, "DB_FRAGMENT_MISMATCH"):
                load_snapshot(p, self.stage, self.plan)


if __name__ == "__main__":
    unittest.main(verbosity=2)
