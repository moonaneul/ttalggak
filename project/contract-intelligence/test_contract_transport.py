"""Wire tests with synthetic business facts and real verified statutory snapshot."""
import copy
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
from unittest.mock import Mock, patch
import unittest
import uuid
from datetime import date, timedelta

import legal_kb as kb
from legal_search import LegalSearch, load_snapshot
from test_contract_basis import basis_fixture
import contract_transport as wire
import legal_snapshots as snapshots


class WireTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stage = kb.HERE / "data" / "initial-20261221"
        exported = kb.HERE / "data" / "snapshot-db.hex"
        if not exported.is_file() or not (stage / "batch.json").is_file():
            raise unittest.SkipTest("No real local snapshot; no fake fallback")
        snap, as_of, articles, _ = load_snapshot(exported, stage, kb.HERE / "source_plan.json")
        cls.index = LegalSearch(snap, as_of, articles)

    def request(self, saved=False, direct=False):
        return {"schemaVersion": wire.SCHEMA, "task": wire.TASK, "requestId": str(uuid.uuid4()),
                "operation": "PREVIEW_ONLY", "asOfKst": self.index.as_of, "basis": basis_fixture(saved, direct)}

    def call(self, request):
        b = kb.canonical(request)
        return json.loads(wire.execute(b, hashlib.sha256(b).hexdigest(), self.index))

    def test_real_evidence_and_exact_business_facts(self):
        for saved in (False, True):
            for direct in (False, True):
                r = self.request(saved, direct); out = self.call(r)
                self.assertEqual(r["requestId"], out["requestId"])
                self.assertEqual(kb.content_hash(r), out["requestSha256"])
                self.assertFalse(out["modelCalled"]); self.assertFalse(out["allowCommit"])
                self.assertEqual(r["basis"]["items"], out["preview"]["facts"]["items"])
                self.assertEqual(r["basis"]["proposalContext"], out["preview"]["proposalContext"])
                e = out["legalEvidence"]
                self.assertEqual(self.index.snapshot, e["snapshotSha256"])
                self.assertEqual("NOT_EXECUTED", e["legalDecision"])
                self.assertEqual(12, len(e["topics"]))
                self.assertTrue(all(t["applicability"] == "UNVERIFIED" for t in e["topics"]))
                self.assertTrue(any(t["candidates"] for t in e["topics"]))

    def assert_error(self, body, code, status, index=None):
        with self.assertRaises(wire.TransportError) as exc:
            wire.execute(body, hashlib.sha256(body).hexdigest(), index or self.index)
        self.assertEqual((code, status), (exc.exception.code, exc.exception.status))

    def test_hash_mismatch(self):
        with self.assertRaisesRegex(wire.TransportError, "REQUEST_HASH_MISMATCH"):
            wire.execute(kb.canonical(self.request()), "0"*64, self.index)

    def test_duplicate_keys_nonfinite_and_non_utf8(self):
        for bad in (b'{"task":1,"task":2}', b'{"task":NaN}', b'\xff'):
            self.assert_error(bad, "INVALID_REQUEST", 422)

    def test_unknown_task_extra_fields_and_wrong_amount(self):
        for change in (lambda r:r.update(task="CONSULT"), lambda r:r.update(commit=True),
                       lambda r:r["basis"].update(amountWon=1), lambda r:r.update(requestId="1")):
            r=self.request(); change(r)
            self.assert_error(kb.canonical(r), "INVALID_REQUEST", 422)

    def test_analysis_unavailable_no_fallback(self):
        r=self.request(); r["operation"]="ANALYZE"
        self.assert_error(kb.canonical(r), "MODEL_NOT_CONFIGURED", 503)

    def test_wrong_date(self):
        r=self.request(); r["asOfKst"]="2025-01-01"
        self.assert_error(kb.canonical(r), "LEGAL_SNAPSHOT_UNAVAILABLE_FOR_DATE", 503)

    def test_yesterday_snapshot_cannot_be_used_for_today(self):
        r=self.request(saved=True)
        r["asOfKst"]=(date.fromisoformat(self.index.as_of)+timedelta(days=1)).isoformat()
        self.assert_error(kb.canonical(r), "LEGAL_SNAPSHOT_UNAVAILABLE_FOR_DATE", 503)

    def test_crossed_pin_even_with_matching_request_date_blocks_all_jobs(self):
        for day, pin in (("2026-12-22", snapshots.BASELINE), ("2026-12-21", snapshots.DEC22),
                         ("2026-12-22", "0"*64), ("2026-12-23", snapshots.DEC22),
                         ("2026-12-22", snapshots.DEC23), ("2026-12-24", snapshots.DEC23)):
            index = SimpleNamespace(as_of=day, snapshot=pin)
            jobs = Mock()
            for op in ("PREVIEW_ONLY", "PAYMENT_START", "DEFECT_START", "DEFECT_POLL"):
                request = dict(self.request(saved=True), asOfKst=day, operation=op)
                with self.subTest(day=day, op=op), self.assertRaisesRegex(wire.TransportError,
                        "LEGAL_SNAPSHOT_UNAVAILABLE_FOR_DATE"):
                    wire.execute(kb.canonical(request), kb.content_hash(request), index, jobs)
            self.assertEqual(jobs.mock_calls, [])

    def test_index_config_requires_the_exact_reviewed_batch(self):
        self.assertTrue(snapshots.reviewed(self.index.as_of, self.index.snapshot))
        with self.assertRaisesRegex(kb.Blocked, "UNREVIEWED_LEGAL_SNAPSHOT"):
            snapshots.configured_index({"CONTRACT_AI_SNAPSHOT_SHA256":snapshots.DEC22})
        with tempfile.TemporaryDirectory() as temp, patch.object(snapshots, "load_snapshot",
                return_value=(self.index.snapshot, self.index.as_of, self.index.articles, {})):
            (Path(temp)/"batch.json").write_bytes(b"{}")
            with self.assertRaisesRegex(kb.Blocked, "UNREVIEWED_LEGAL_SNAPSHOT"):
                snapshots.configured_index({"CONTRACT_AI_SNAPSHOT_SHA256":self.index.snapshot,
                                            "CONTRACT_AI_STAGE":temp})

    def test_refresh_rejects_unfinished_or_changed_exports(self):
        with tempfile.TemporaryDirectory() as temp:
            for field, value in (("status", "BLOCKED_API"), ("rankingsAndReferencesUnchanged", False),
                                 ("asOfKst","2026-12-21"), ("snapshot",snapshots.BASELINE)):
                report = {"status":"ISOLATED_DB_AND_CITATIONS_VERIFIED","rankingsAndReferencesUnchanged":True,
                          "comparedTo":snapshots.BASELINE,"snapshot":snapshots.DEC22,"asOfKst":"2026-12-22"}
                report[field] = value
                (Path(temp)/"verification.json").write_bytes(kb.canonical(report))
                with self.assertRaisesRegex(kb.Blocked, "REFRESH_NOT_VERIFIED"):
                    snapshots.refresh_settings(Path(temp))

    def test_verified_dec22_preview_and_wrong_days(self):
        self.check_verified_preview("2026-12-22", snapshots.DEC22)

    def test_verified_dec23_preview_and_wrong_days(self):
        self.check_verified_preview("2026-12-23", snapshots.DEC23)

    def check_verified_preview(self, verified_day, pin):
        paths = [p for p in (kb.HERE/"data").glob(f"law-refresh-{verified_day}-*/verification-*/verification.json")
                 if json.loads(p.read_bytes()).get("rankingsAndReferencesUnchanged") is True]
        if not paths:
            self.skipTest(f"Verified local {verified_day} export required")
        for path in paths:
            with self.subTest(export=path.parent.name):
                settings = snapshots.refresh_settings(path.parent)
                batch = kb.digest((Path(settings["CONTRACT_AI_STAGE"])/"batch.json").read_bytes())
                if not snapshots.reviewed_batch(verified_day, batch):
                    # New operator acquisitions must not be admitted by the manual path.
                    with self.assertRaisesRegex(kb.Blocked, "UNREVIEWED_LEGAL_SNAPSHOT"):
                        snapshots.configured_index(settings)
                    continue
                index = snapshots.configured_index(settings)
                request = dict(self.request(saved=True), asOfKst=verified_day)
                out = json.loads(wire.execute(kb.canonical(request),kb.content_hash(request),index))
                self.assertEqual(out["legalEvidence"]["snapshotSha256"],pin)
                self.assertEqual(out["legalEvidence"]["asOfKst"],verified_day)
                self.assertFalse(out["allowCommit"])
                for offset in (-1, 1):
                    request["asOfKst"] = (date.fromisoformat(verified_day) + timedelta(days=offset)).isoformat()
                    self.assert_error(kb.canonical(request),"LEGAL_SNAPSHOT_UNAVAILABLE_FOR_DATE",503,index)

    def test_missing_index(self):
        b=kb.canonical(self.request())
        with self.assertRaisesRegex(wire.TransportError,"LEGAL_SNAPSHOT_UNAVAILABLE_FOR_DATE"):
            wire.execute(b,hashlib.sha256(b).hexdigest(),None)

    def test_oversized_rejected(self):
        self.assert_error(b"x"*(wire.MAX_REQUEST+1),"REQUEST_TOO_LARGE",413)

    def test_separate_token(self):
        token=wire.validate_token("z"*64); wire.authenticate(token,token)
        for wrong in (None, "bad", "x"*64, "한글"*32):
            with self.assertRaisesRegex(wire.TransportError,"UNAUTHORIZED"):wire.authenticate(token,wrong)
        with self.assertRaisesRegex(wire.TransportError,"SERVICE_NOT_CONFIGURED"):wire.validate_token("")


if __name__ == "__main__": unittest.main(verbosity=2)
