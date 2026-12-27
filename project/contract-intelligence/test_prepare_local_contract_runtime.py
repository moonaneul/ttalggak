"""Offline tests only; no public downloads and no model process started."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import legal_kb as kb
import prepare_local_contract_runtime as rt


class InstallerTest(unittest.TestCase):
    def metadata(self):
        return ([{"path": rt.MODEL_NAME, "size": 2_500_000_000, "lfs": {"oid": rt.MODEL_SHA}}],
                {"tag_name": rt.RELEASE, "draft": False, "assets": [{"name": rt.ASSET_NAME, "size": 20_000_000,
                 "digest": "sha256:" + "a"*64, "browser_download_url": rt.ASSET_URL}]})

    def test_pinned_metadata(self):
        self.assertEqual((2_500_000_000, 20_000_000, "a"*64), rt.verified_metadata(*self.metadata()))
        tree, release = self.metadata(); tree[0]["lfs"]["oid"] = "b"*64
        with self.assertRaisesRegex(kb.Blocked, "MODEL_METADATA_MISMATCH"): rt.verified_metadata(tree, release)

    def test_runtime_rejects_unverified_digest_and_url(self):
        tree, release = self.metadata(); release["assets"][0]["digest"] = None
        with self.assertRaises(kb.Blocked): rt.verified_metadata(tree, release)
        tree, release = self.metadata(); release["assets"][0]["browser_download_url"] = "https://other.invalid/a.zip"
        with self.assertRaises(kb.Blocked): rt.verified_metadata(tree, release)

    def test_zip_traversal_rejected(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp); archive = base / "bad.zip"
            with ZipFile(archive, "w") as z: z.writestr("../escaped.exe", b"A")
            with self.assertRaisesRegex(kb.Blocked, "UNSAFE_RUNTIME_ARCHIVE_PATH"): rt.install_archive(archive, base / "runtime")
            self.assertFalse((base / "escaped.exe").exists())

    def test_install_and_reuse_then_tampering_detected(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp); archive = base / "good.zip"
            with ZipFile(archive, "w") as z:
                z.writestr("bin/llama-server.exe", b"fake offline test")
                z.writestr("bin/ggml.dll", b"fixture")
            target = base / "runtime"
            server = rt.install_archive(archive, target)
            self.assertEqual(server, rt.install_archive(archive, target))
            server.write_bytes(b"tampered")
            with self.assertRaisesRegex(kb.Blocked, "ARTIFACT_VERIFICATION_FAILED"): rt.install_archive(archive, target)


if __name__ == "__main__": unittest.main(verbosity=2)
