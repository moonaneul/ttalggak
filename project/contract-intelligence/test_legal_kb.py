"""Synthetic software tests, never attributed to the real law API."""
import json
import tempfile
import unittest
from pathlib import Path

import legal_kb as kb


def synthetic_row(effective="20260101", scope="CURRENT"):
    return {"name": "합성검증법", "law_id": "099999", "mst": "999999", "effective": effective,
            "promulgated": "20250101", "revision_type": "합성", "kind": "STATUTE", "scope": scope}


def synthetic_xml(row, phrase="검증용 내용 'quote'"):
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<법령><기본정보><법령ID>{int(row['law_id'])}</법령ID><법령명_한글>{row['name']}</법령명_한글><시행일자>{row['effective']}</시행일자><공포일자>{row['promulgated']}</공포일자><제개정구분>합성</제개정구분></기본정보>
<조문><조문단위><조문번호>1</조문번호><조문여부>전문</조문여부><조문내용>제1장 총칙</조문내용></조문단위>
<조문단위><조문번호>1</조문번호><조문여부>조문</조문여부><조문제목>합성 시험</조문제목><조문시행일자>{row['effective']}</조문시행일자><조문내용>{phrase}</조문내용>
<항><항번호>①</항번호><항내용>첫 항</항내용><호><호번호>1.</호번호><호내용>첫 호</호내용><목><목번호>가.</목번호><목내용>첫 목</목내용></목></호></항>
<항><호><호번호>2.</호번호><호내용>번호 없는 항 컨테이너의 호</호내용></호></항></조문단위>
<조문단위><조문번호>1</조문번호><조문가지번호>2</조문가지번호><조문여부>조문</조문여부><조문제목>가지조</조문제목><조문내용>가지조 내용</조문내용></조문단위>
<조문단위><조문번호>2</조문번호><조문여부>조문</조문여부><조문내용>삭제</조문내용></조문단위></조문></법령>'''.encode("utf-8")


def make_fixture(folder):
    """Make a fully synthetic complete batch for local SQL-only tests."""
    rows = [synthetic_row(), synthetic_row("20250101", "HISTORY_SAMPLE")]
    plan = {"baseline_sha": kb.SHA, "as_of_kst": "2026-12-21", "versions": rows,
            "scope": "SYNTHETIC_TEST_NOT_OFFICIAL_DATA"}
    path = folder / "test-plan.json"
    path.write_bytes(kb.canonical(plan))
    stage = folder / "stage"
    stage.mkdir()
    records = []
    for row in rows:
        raw = synthetic_xml(row)
        version, frags, skipped = kb.parse_version(raw, row)
        fn = f"{row['law_id']}_{row['mst']}_{row['effective']}.xml"
        (stage/fn).write_bytes(raw)
        records.append({"source": row, "file": fn, "source_url": kb.source_url(row), "raw_sha256": kb.digest(raw),
                        "content_sha256": version["content_sha256"], "fragments": len(frags), "skipped": skipped,
                        "fetched_at_utc": "2026-12-21T00:00:00+00:00"})
    (stage/"batch.json").write_bytes(kb.canonical({"status":"COMPLETE","plan":plan,"plan_sha256":kb.digest(path.read_bytes()),"versions":records}))
    return path, stage


class ParserTest(unittest.TestCase):
    def setUp(self):
        self.row = synthetic_row()

    def test_hierarchy(self):
        v, fs, skipped = kb.parse_version(synthetic_xml(self.row), self.row)
        by = {f["locator"]: f for f in fs}
        self.assertEqual(7, len(fs))
        self.assertEqual("①", by["A0001.00/P0001"]["official_label"])
        self.assertEqual("A0001.00/P0001/I0001", by["A0001.00/P0001/I0001/S0001"]["parent_locator"])
        self.assertEqual("A0001.00", by["A0001.00/I0001"]["parent_locator"])
        self.assertEqual("2.", by["A0001.00/I0001"]["official_label"])
        self.assertEqual(1, skipped["unnumbered_wrappers"])
        self.assertEqual(1, skipped["non_article_units"])
        self.assertIn("A0001.02", by)
        self.assertEqual("삭제", by["A0002.00"]["original_text"])
        self.assertEqual(64, len(v["content_sha256"]))

    def test_wrong_version(self):
        with self.assertRaisesRegex(kb.Blocked, "EFFECTIVE_DATE_MISMATCH"):
            kb.parse_version(synthetic_xml(self.row), synthetic_row("20250101"))

    def test_incorrect_law(self):
        with self.assertRaisesRegex(kb.Blocked, "LAW_ID_MISMATCH"):
            kb.parse_version(synthetic_xml(self.row), {**self.row,"law_id":"000001"})

    def test_duplicate_article_fails(self):
        raw = synthetic_xml(self.row)
        # Construct a real duplicate element, not a different branch.
        import xml.etree.ElementTree as ET
        root = ET.fromstring(raw); articles = root.find("조문")
        articles.append(ET.fromstring(ET.tostring(articles[1], encoding="utf-8")))
        with self.assertRaisesRegex(kb.Blocked, "DUPLICATE_FRAGMENT_LOCATOR"):
            kb.parse_version(ET.tostring(root, encoding="utf-8"), self.row)

    def test_unsafe_xml_rejected(self):
        with self.assertRaisesRegex(kb.Blocked, "UNSAFE_XML_DECLARATION"):
            kb.parse_version(b'<!DOCTYPE foo [<!ENTITY x "y">]><foo/>', self.row)

    def test_hash_stable_and_diff_detected(self):
        v1, *_ = kb.parse_version(synthetic_xml(self.row), self.row)
        v2, *_ = kb.parse_version(synthetic_xml(self.row), self.row)
        v3, *_ = kb.parse_version(synthetic_xml(self.row,"다른 내용"), self.row)
        self.assertEqual(v1,v2)
        self.assertNotEqual(v1["content_sha256"],v3["content_sha256"])

    def test_same_mst_different_dates_and_sql(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            plan, stage = make_fixture(folder)
            p, _, versions = kb.validate_batch(stage, plan, allow_synthetic=True)
            self.assertEqual(2,len(versions))
            self.assertEqual(versions[0][3]["mst"], versions[1][3]["mst"])
            self.assertNotEqual(versions[0][3]["effective_on"],versions[1][3]["effective_on"])
            out = folder/"test.generated.sql"
            self.assertEqual(0,kb.export_sql(stage,plan,out,allow_synthetic=True))
            sql = out.read_text(encoding="utf-8")
            self.assertNotIn("검증용 내용",sql)
            self.assertNotIn("quote",sql)
            self.assertIn("START TRANSACTION;",sql)
            self.assertTrue(sql.endswith("COMMIT;\n"))
            self.assertEqual(1,sql.count("INSERT INTO legal_snapshot_version"))
            self.assertIn("content_sha256=IF(content_sha256=VALUES(content_sha256),content_sha256,NULL)",sql)

    def test_synthetic_plan_cannot_enter_normal_collection_or_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan, stage = make_fixture(Path(tmp))
            with self.assertRaisesRegex(kb.Blocked, "SYNTHETIC_PLAN_NOT_ALLOWED"):
                kb.load_plan(plan)
            with self.assertRaisesRegex(kb.Blocked, "SYNTHETIC_PLAN_NOT_ALLOWED"):
                kb.export_sql(stage, plan, Path(tmp) / "test.sql")

    def test_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan,stage = make_fixture(Path(tmp))
            path = next(stage.glob("*.xml"))
            path.write_bytes(path.read_bytes()+b" ")
            with self.assertRaisesRegex(kb.Blocked,"RAW_DIGEST_MISMATCH"):
                kb.validate_batch(stage,plan,allow_synthetic=True)

    def test_partial_batch_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan,stage = make_fixture(Path(tmp))
            path=stage/"batch.json"
            value=json.loads(path.read_text(encoding="utf-8"));value["status"]="BLOCKED_API";path.write_bytes(kb.canonical(value))
            with self.assertRaisesRegex(kb.Blocked,"INCOMPLETE_OR_WRONG_BATCH"):
                kb.validate_batch(stage,plan,allow_synthetic=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
