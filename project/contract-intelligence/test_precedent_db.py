"""Offline regression tests for the review-only precedent import."""
import tempfile
import unittest
from pathlib import Path

import legal_kb as kb
import precedent_db as db
import verify_contract_cases as cases


def observation(number):
    day, _, serial, scope = cases.CASES[number]
    length, digest = cases.BODY_OBSERVATIONS[number]
    return dict(caseNo=number, caseId=serial, decided=day, scope=scope,
                source="https://www.law.go.kr/LSW/precInfoP.do?mode=0&precSeq=" + serial,
                bodyChars=length, bodyTextSha256=digest, checkedAt="2026-12-22T01:27:35+00:00",
                softwareTerms=[], status="IDENTITY_CHECKED_REVIEW_REQUIRED")


class PrecedentImportTest(unittest.TestCase):
    def setUp(self):
        self.rows = [observation(number) for number in cases.CASES]

    def test_report_must_be_pinned_before_parsing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            path.write_bytes(b"untrusted")
            with self.assertRaisesRegex(kb.Blocked, "REPORT_HASH_MISMATCH"):
                db.import_sql(path)

    def test_incomplete_or_duplicate(self):
        for rows in (self.rows[:-1], self.rows[:-1] + self.rows[:1]):
            with self.assertRaises(kb.Blocked):
                db.encode_rows(rows)

    def test_mixed_or_modified_material(self):
        for field, value in (("caseNo", "97다45259"), ("caseId", "116435"),
                             ("source", "https://example.org/?OC=secret"), ("contractId", 1),
                             ("body", "010-0000-0000"), ("bodyTextSha256", "0" * 64),
                             ("scope", "PROGRAM_SUPPLY"), ("checkedAt", "2026-12-22"),
                             ("decided", "20200101"), ("status", "APPROVED")):
            with self.subTest(field=field), self.assertRaises(kb.Blocked):
                db.encode_rows([{**self.rows[0], field: value}, *self.rows[1:]])

    def test_only_metadata_is_exported(self):
        rows = db.encode_rows(self.rows)
        self.assertEqual(4, len(rows))
        self.assertEqual("대법원", rows[0][2])
        self.assertEqual(cases.BODY_OBSERVATIONS["95다7932"][1], rows[0][6])
        self.assertEqual("NON_SOFTWARE_COMPARISON", rows[-1][4])
