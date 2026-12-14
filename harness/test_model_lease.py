import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "project/scripts"))
from model_lease import LOCK, POLICY, handoff_dir, take_model_lease


@unittest.skipUnless(sys.platform == "win32", "Windows model runner")
class SharedModelLeaseTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.checkout = self.root / "checkout"
        self.shared = self.root / "shared"
        self.config = self.checkout / ".harness/local.json"
        self.config.parent.mkdir(parents=True)
        self.shared.mkdir()
        self.legacy = self.root / "previous.lease"
        self.legacy.write_bytes(b"legacy lease history")
        self.config.write_text(json.dumps({"handoff_dir": str(self.shared)}), encoding="utf-8")
        empty_env = patch.dict("os.environ", {"DDALKKAK_HANDOFF_DIR": ""})
        empty_env.start()
        self.addCleanup(empty_env.stop)

    def policy(self, active):
        (self.shared / POLICY).write_text(json.dumps({
            "handoff_dir": str(self.shared), "legacy_lease_file": str(self.legacy),
            "active": active, "participants": {"A": str(self.checkout)},
        }), encoding="utf-8")

    def test_unconfirmed_migration_cannot_create_a_lease(self):
        self.policy(False)
        with self.assertRaisesRegex(RuntimeError, "paused"), take_model_lease(checkout=self.checkout):
            self.fail("Model start was not blocked")
        self.assertFalse((self.shared / LOCK).exists())

    def test_conflicting_settings_fail_without_fallback(self):
        with patch.dict("os.environ", {"DDALKKAK_HANDOFF_DIR": str(self.root)}):
            with self.assertRaisesRegex(ValueError, "disagree"):
                handoff_dir(self.checkout)
        self.config.unlink()
        with self.assertRaisesRegex(ValueError, "Set DDALKKAK_HANDOFF_DIR"):
            handoff_dir(self.checkout)

    def test_pipeline_reuses_outer_lease_without_releasing_it(self):
        self.policy(True)
        def status():
            with (self.shared / LOCK).open("rb") as stream:
                stream.seek(1)
                return json.load(stream)["status"]

        with take_model_lease(checkout=self.checkout) as outer:
            with take_model_lease(checkout=self.checkout, reuse=True) as inner:
                self.assertEqual(outer["run_id"], inner["run_id"])
            self.assertEqual("ACTIVE", status())
        self.assertEqual("RELEASED", status())
        self.assertEqual(b"legacy lease history", self.legacy.read_bytes())

    def test_legacy_write_handle_prevents_new_lease(self):
        self.policy(True)
        with self.legacy.open("r+b"):
            with self.assertRaises(OSError), take_model_lease(checkout=self.checkout):
                self.fail("Legacy runner was allowed to overlap")
        self.assertFalse((self.shared / LOCK).exists())
