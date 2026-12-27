import json
from pathlib import Path
import tempfile
import unittest

import legal_kb as kb
import precedent_excerpt as excerpts


class ExcerptTests(unittest.TestCase):
    def test_unreviewed_input_fails_before_parsing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "review.json"
            for raw in [b"", b"OC=test", b'{"contractId":1}', b"x" * 65537]:
                path.write_bytes(raw)
                with self.assertRaisesRegex(kb.Blocked, "UNREVIEWED_EXCERPTS"):
                    excerpts.prepare(path)

    def test_review_scope_and_tamper_detection(self):
        path = kb.HERE / "data/precedents-vwz6qzyz/review-v1.json"
        if not path.is_file():
            self.skipTest("Local reviewed excerpts required")
        _, rows = excerpts.prepare(path)
        self.assertEqual(4, len(rows))
        self.assertEqual([["REFERENCE", "CITED"], ["REFERENCE", "CITED"], ["RELATED"], ["RELATED"]],
                         [[link["relation"] for link in json.loads(row[-1])] for row in rows])
        records = json.loads(path.read_bytes())
        with tempfile.TemporaryDirectory() as folder:
            modified = Path(folder) / "review.json"
            for key, value in [("excerpt", "010-0000-0000"), ("caseId", "116435"),
                               ("source", "?OC=test"), ("contractId", 123), ("later", [])]:
                changed = [{**records[0], key: value}, *records[1:]]
                modified.write_text(json.dumps(changed, ensure_ascii=False, indent=2), encoding="utf8")
                with self.assertRaisesRegex(kb.Blocked, "UNREVIEWED_EXCERPTS"):
                    excerpts.prepare(modified)

    def test_missing_readback_is_rejected(self):
        with self.assertRaisesRegex(kb.Blocked, "EXCERPT_READBACK_MISMATCH"):
            excerpts.verify(lambda query: "", [("113983",)])
