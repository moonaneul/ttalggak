"""Fail closed before retrieval even when the optional legal DB is absent."""
import hashlib
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

import contract_transport as wire
import legal_kb as kb
from legal_snapshots import DEC22
from test_contract_basis import basis_fixture


class SnapshotBoundaryTest(unittest.TestCase):
    def rejection(self, day, index):
        request = dict(schemaVersion=wire.SCHEMA, task=wire.TASK, requestId=str(uuid.uuid4()),
                       operation="PREVIEW_ONLY", asOfKst=day, basis=basis_fixture(saved=True))
        body = kb.canonical(request)
        with patch.object(wire, "evidence_packet") as search:
            with self.assertRaises(wire.TransportError) as caught:
                wire.execute(body, hashlib.sha256(body).hexdigest(), index)
            self.assertEqual((caught.exception.status, caught.exception.code),
                             (503, "LEGAL_SNAPSHOT_UNAVAILABLE_FOR_DATE"))
            search.assert_not_called()

    def test_no_database(self):
        self.rejection("2026-12-22", None)

    def test_previous_day_pin_cannot_roll_forward(self):
        self.rejection("2026-12-23", SimpleNamespace(as_of="2026-12-22", snapshot=DEC22))

    def test_unknown_digest_on_reviewed_day(self):
        self.rejection("2026-12-22", SimpleNamespace(as_of="2026-12-22", snapshot="0" * 64))

    def test_relabelled_index_cannot_use_an_old_pin(self):
        self.rejection("2026-12-23", SimpleNamespace(as_of="2026-12-23", snapshot=DEC22))
