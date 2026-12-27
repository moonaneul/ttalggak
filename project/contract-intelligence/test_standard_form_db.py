import json
from pathlib import Path
import tempfile
import unittest

import legal_kb as kb
import standard_form_db as db


class FormAuditTests(unittest.TestCase):
    def test_reject_unknown_or_mixed_data(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.json"
            for raw in (b'{"allow_training":true}', b'{"contractId":1}', b'{"forms":[]}'):
                path.write_bytes(raw)
                with self.assertRaisesRegex(kb.Blocked, "UNREVIEWED_INPUT"):
                    db.prepare(path)

    def test_official_comparison(self):
        path = kb.HERE / "data/standard-msit-31892.json"
        if not path.exists():
            self.skipTest("Local ministry comparison required")
        _, rows = db.prepare(path)
        self.assertEqual([3, 5], [row[1] for row in rows if row[5] == row[7]])
        self.assertEqual([4, 6], [row[1] for row in rows if row[5] != row[6]])
        metrics = [json.loads(row[9]) for row in rows]
        self.assertEqual([0, 0, 0, 5, 0, 5], [item["numberedChanges"] for item in metrics])
        self.assertEqual([True, True, True, False, True, False], [item["tag67Equal"] for item in metrics])
        self.assertEqual([0, 0, 28, 0, 25, 0], [item["deletes"] for item in metrics])

    def test_missing_readback(self):
        with self.assertRaisesRegex(kb.Blocked, "FORM_READBACK_MISMATCH"):
            db.verify(lambda query: "", [("missing",)])
