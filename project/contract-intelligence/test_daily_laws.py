"""Operator tests use a private publication directory. Never call the provider."""
import json
from contextlib import nullcontext
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import daily_laws as daily
import legal_kb as kb
import legal_snapshots as pins
import refresh_laws as refresh


class DailyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.enterContext(patch.multiple(daily, ROOT=root, ACTIVE=root/"active.json", STATUS=root/"status.json"))
        self.enterContext(patch.object(daily, "exclusive", nullcontext))
        self.enterContext(patch("law_credential.read_oc", return_value="test"))
        self.enterContext(patch.object(refresh, "baseline", return_value={}))
        self.enterContext(patch.object(refresh, "today", return_value="2026-12-24"))
        self.acquire = self.enterContext(patch.object(refresh, "acquire"))
        self.enterContext(patch.object(pins, "_daily", None))

    def test_same_day_reuse_no_calls(self):
        daily.atomic(daily.ACTIVE, dict(asOfKst=refresh.today(), snapshot="a"*64, folder="x"))
        with patch.object(daily,"checked_index") as check:
            self.assertEqual(daily.update()["status"],"VERIFIED")
            check.assert_called_once()
        self.acquire.assert_not_called()

    def test_change_and_conflict_hold_without_publishing(self):
        daily.atomic(daily.ACTIVE, dict(asOfKst="2026-12-23"))
        before = daily.ACTIVE.read_bytes()
        self.acquire.return_value = (daily.ROOT, {"status":"CHANGES_REQUIRE_REVIEW",
            "comparison":[dict(state="NON_LEGAL_ONLY"),dict(state="VERSION_CHANGED",modified=["A1"])]})
        with patch.object(daily.verify,"verify") as verify:
            for _ in range(2):
                r = daily.update()
                self.assertEqual(r["status"],"REVIEW_REQUIRED")
                self.assertEqual(r["changes"],[dict(state="VERSION_CHANGED",modified=["A1"])])
            self.acquire.assert_called_once()
            verify.assert_not_called()
        self.assertEqual(daily.ACTIVE.read_bytes(),before)
        with self.assertRaisesRegex(kb.Blocked,"NOT_VERIFIED_TODAY"):
            daily.DailyIndex().current()

    def test_outage_and_db_error_never_publish(self):
        self.acquire.return_value = (daily.ROOT, dict(status="BLOCKED_API",stage="LIST",error="NETWORK_TimeoutError"))
        self.assertEqual(daily.update()["status"],"ERROR")
        self.acquire.return_value = (daily.ROOT, dict(status="SOURCES_MATCH_DB_CHECK_REQUIRED"))
        with patch.object(daily.verify,"verify",side_effect=RuntimeError("sensitive")):
            self.assertEqual(daily.update()["status"],"ERROR")
        self.assertNotIn("sensitive",daily.STATUS.read_text())
        self.assertFalse(daily.ACTIVE.exists())

    def test_date_rollover_rejects_cached_index_then_reloads(self):
        cache = daily.DailyIndex()
        cache.record = dict(status="VERIFIED",asOfKst="2026-12-23")
        cache.index = SimpleNamespace(snapshot=pins.DEC23,as_of="2026-12-23")
        daily.atomic(daily.ACTIVE,cache.record)
        with self.assertRaisesRegex(kb.Blocked,"NOT_VERIFIED_TODAY"):
            cache.current()
        next_index = SimpleNamespace(snapshot="a"*64,as_of=refresh.today())
        daily.atomic(daily.ACTIVE,dict(status="VERIFIED",asOfKst=refresh.today()))
        with patch.object(daily,"checked_index",return_value=next_index) as check:
            self.assertIs(cache.current(),next_index)
            self.assertIs(cache.current(),next_index)
            check.assert_called_once()

    def test_transient_retry_bounded_and_not_for_auth(self):
        with patch.object(daily.time, "sleep") as wait, patch.object(daily, "update") as update:
            update.return_value = dict(status="ERROR",code="NETWORK_TimeoutError")
            daily.scheduled()
            self.assertEqual((update.call_count,wait.call_count),(3,2))
            update.return_value = dict(status="ERROR",code="HTTP_403")
            daily.scheduled()
            self.assertEqual((update.call_count,wait.call_count),(4,2))

    def test_non_legal_changes_ignored(self):
        contact = "<doc><기본정보><전화번호>111</전화번호></기본정보></doc>"
        self.assertEqual(refresh.xml_content(contact.encode()),refresh.xml_content(contact.replace("111","222").encode()))
        a = daily.refresh.xml_content(b'<doc><a x="2" y="3">abc</a><annex>1</annex></doc>')
        b = daily.refresh.xml_content(b'<doc>\n<a y="3" x="2">abc</a> <annex>1</annex>\n</doc>')
        self.assertEqual(a,b)
        self.assertNotEqual(a,daily.refresh.xml_content(b'<doc><a x="2" y="3">abc</a><annex>2</annex></doc>'))


class LocalProofTest(unittest.TestCase):
    @unittest.skipUnless(daily.ACTIVE.exists(), "Verified local daily export required")
    def test_real_record_and_tampering(self):
        record = json.loads(daily.ACTIVE.read_bytes())
        with patch.object(refresh,"today",return_value=record["asOfKst"]):
            index = daily.checked_index(record,refresh.today())
            self.assertEqual(index.snapshot,record["snapshot"])
            for name in ("export","batch","report","snapshot"):
                with self.assertRaises(kb.Blocked):
                    daily.checked_index(dict(record,**{name:"0"*64}),refresh.today())
            record["proof"]["current"][0]["content_sha256"]="0"*64
            self.assertNotEqual(daily.expected(record["proof"],daily.ANCHOR),pins.DEC23)
