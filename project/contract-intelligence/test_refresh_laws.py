"""Offline parser and integrity tests only. No API result is inferred from these."""
from copy import deepcopy
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import warnings
import xml.etree.ElementTree as ET

import legal_kb as kb
import refresh_laws as refresh
import verify_law_refresh as verification
from test_legal_kb import synthetic_row, synthetic_xml


class RefreshChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan,_ = kb.load_plan(kb.HERE / "source_plan.json")
        cls.law = cls.plan["versions"][0]

    def listing(self, *rows):
        root = ET.Element("LawSearch")
        ET.SubElement(root,"totalCnt").text = str(len(rows))
        for row in rows:
            law = ET.SubElement(root,"law")
            for field, tag in (("law_id","법령ID"),("name","법령명한글"),("mst","법령일련번호"),
                               ("effective","시행일자"),("promulgated","공포일자"),("revision_type","제개정구분명")):
                ET.SubElement(law,tag).text = row[field]
        return ET.tostring(root,encoding="utf-8")

    def parse(self, xml):
        return kb.current_row(xml,self.law,self.plan["as_of_kst"],"synthetic-only")

    def test_name_and_id_required(self):
        other=self.plan["versions"][1]
        self.assertEqual(self.law,self.parse(self.listing(other,self.law)))
        with self.assertRaisesRegex(kb.Blocked,"LAW_ID_MISMATCH"):
            self.parse(self.listing(dict(self.law,law_id=other["law_id"])))

    def test_missing_ambiguous_or_partial_list(self):
        for data in (self.listing(), self.listing(self.law,self.law),
                     self.listing(self.law).replace(b"<totalCnt>1",b"<totalCnt>2")):
            with self.assertRaises(kb.Blocked):
                self.parse(data)

    def test_dates_version_and_metadata(self):
        for key,value in (("mst",""),("effective","20261222"),("promulgated","20261341"),
                          ("revision_type",""),("promulgated","20261223")):
            with self.subTest(field=key), self.assertRaises(kb.Blocked):
                self.parse(self.listing(dict(self.law,**{key:value})))

    def test_invalid_xml(self):
        for data in (b'<!DOCTYPE root><root/>',b'<html/>',b'<LawSearch>'):
            with self.assertRaises(kb.Blocked):
                self.parse(data)

    def test_reject_ambiguous_or_nested_version_fields(self):
        raw = self.listing(self.law)
        for extra in ("<법령ID>001706</법령ID>", "<법령일련번호>42</법령일련번호>"):
            with self.assertRaisesRegex(kb.Blocked, "INVALID_LIST_FIELD"):
                self.parse(raw.replace(b"</law>", extra.encode() + b"</law>"))
        with self.assertRaisesRegex(kb.Blocked, "INVALID_LIST_FIELD"):
            self.parse(raw.replace(b"<totalCnt>1", b"<totalCnt><n>1</n>"))

    def test_only_selected_metadata_contributes_to_evidence(self):
        law = synthetic_row()
        for secret in ("sample+one", "sample+two"):
            root = ET.fromstring(self.listing(law))
            root.set("request", secret)
            ET.SubElement(root, "OC").text = secret
            ET.SubElement(root.find("law"), "법령상세링크").text = (
                "/lawService.do?target=eflaw&OC=" + secret.replace("+", "%2B"))
            raw = ET.tostring(root, encoding="utf-8")
            day = self.plan["as_of_kst"]
            report = {"asOfKst":day, "lists":[], "listAttempts":0, "bodyAttempts":0}
            output = io.StringIO()
            with tempfile.TemporaryDirectory() as tmp, redirect_stdout(output), redirect_stderr(output), \
                    patch.object(kb, "_request_xml", side_effect=[raw, synthetic_xml(law, secret)]), \
                    patch.object(refresh, "today", return_value=day), patch.object(refresh.time, "sleep"):
                folder = Path(tmp)
                with self.assertRaisesRegex(kb.Blocked, "BODY_COLLECTION_STOPPED"):
                    refresh.refresh({law["law_id"]:(law,)}, secret, folder, report)
                self.assertEqual(report["lists"][0]["row"], law)
                self.assertEqual(report["lists"][0]["rowSha256"], kb.content_hash(law))
                plan = json.loads((folder/"source_plan.json").read_bytes())
                self.assertEqual(plan["source_evidence_sha256"], [kb.content_hash(law)])
                batch = json.loads((folder/"bodies"/"batch.json").read_bytes())
                self.assertEqual(batch["error_code"], "CREDENTIAL_ECHO_IN_SOURCE_RESPONSE")
                self.assertFalse(list(folder.rglob("*.xml")))
                saved = b"".join(p.read_bytes() for p in folder.rglob("*") if p.is_file())
                for token in (secret, secret.replace("+", "%2B"), kb.digest(raw), "법령상세링크"):
                    self.assertNotIn(token.encode(), saved + kb.canonical(report) + output.getvalue().encode())

    def test_selected_numeric_echo_stops_before_output(self):
        raw = self.listing(dict(self.law, mst="12345678"))
        for token in (b"12345678", b"123&#52;5678", b"123%345678"):
            with self.assertRaisesRegex(kb.Blocked, "CREDENTIAL_ECHO_IN_SOURCE_RESPONSE"):
                kb.current_row(raw.replace(b"12345678", token), self.law, self.plan["as_of_kst"], "12345678")

    def test_body_preserved_or_blocked_including_encoded_echo(self):
        row = synthetic_row()
        clean = synthetic_xml(row)
        with patch.object(kb, "_request_xml", return_value=clean):
            self.assertEqual(kb.fetch(row, "example+oc"), clean)
        for text in ("example+oc", "example%2boc", "example%252Boc", "example&#43;oc", "example%26%2343%3Boc"):
            with patch.object(kb, "_request_xml", return_value=synthetic_xml(row, text)), \
                    self.assertRaisesRegex(kb.Blocked, "CREDENTIAL_ECHO_IN_SOURCE_RESPONSE"):
                kb.fetch(row, "example+oc")

    def test_http_error_is_safe_in_actual_report_and_console(self):
        token = "test-only-hidden"
        error = urllib.error.HTTPError("https://invalid.example/?OC="+token, 401, token, {}, None)
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, patch.object(refresh, "DATA", Path(tmp)), \
                patch.object(refresh, "baseline", return_value={"001706":(self.law,)}), \
                patch.dict(refresh.os.environ, {"LAW_API_OC":token}), \
                patch.object(refresh.sys, "argv", ["refresh_laws.py","--confirmed-approval"]), \
                patch.object(kb.urllib.request, "build_opener") as opener, redirect_stdout(output), redirect_stderr(output):
            opener.return_value.open.side_effect = error
            self.assertEqual(refresh.main(), 1)
            opener.return_value.open.assert_called_once()
            report, = Path(tmp).rglob("report.json")
            data = report.read_bytes()
            self.assertEqual(json.loads(data)["error"], "HTTP_401")
            self.assertNotIn(token.encode(), data + output.getvalue().encode())

    def test_credential_joined_by_xml_parser_is_blocked(self):
        row = synthetic_row()
        raw = synthetic_xml(row, "sample<![CDATA[+]]>hidden")
        with self.assertRaisesRegex(kb.Blocked, "CREDENTIAL_ECHO_IN_SOURCE_RESPONSE"):
            kb.parse_version(raw, row, secret="sample+hidden")

    def test_no_plaintext_prompt_fallback(self):
        with patch.object(refresh, "baseline", return_value={}), \
                patch.dict(refresh.os.environ, {"LAW_API_OC":""}), \
                patch.object(refresh.sys, "argv", ["refresh_laws.py","--confirmed-approval"]), \
                patch.object(refresh.sys.stdin, "isatty", return_value=True), \
                patch.object(refresh.getpass, "getpass", side_effect=lambda _: warnings.warn(
                    "unsafe", refresh.getpass.GetPassWarning)), \
                patch.object(kb, "_request_xml") as request, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(refresh.main(), 1)
            request.assert_not_called()
            self.assertIn("HIDDEN_INPUT_UNAVAILABLE", output.getvalue())

    def test_day_boundary(self):
        yesterday=(date.fromisoformat(refresh.today())-timedelta(days=1)).isoformat()
        with self.assertRaisesRegex(kb.Blocked,"KST_DAY_CHANGED"):
            refresh.check_day(yesterday)


@unittest.skipUnless((refresh.DATA/"initial-20261221"/"batch.json").exists(), "Local approved batch required")
class RecordedBatchChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=refresh.baseline()

    def test_real_snapshot_citation_locations_and_date_guard(self):
        db = refresh.DATA / "snapshot-db.hex"
        if not db.exists():
            self.skipTest("Local verified MySQL export required")
        snap, day, articles, _ = verification.load_snapshot(
            db, refresh.DATA / "initial-20261221", kb.HERE / "source_plan.json")
        refs = verification.citations(verification.LegalSearch(snap, day, articles))
        self.assertEqual(set(refs), {"PAYMENT","PRIVACY","DAMAGES","DISPUTE","DISPUTE_2",
                                    "IP_TRANSFER","IP_LICENSE","DEFECT"})
        self.assertNotEqual(refs["DISPUTE"]["locator"], refs["DISPUTE_2"]["locator"])

    def test_reject_tampered_refresh_before_db(self):
        candidates = sorted(refresh.DATA.glob("law-refresh-*/bodies/batch.json"))
        if not candidates:
            self.skipTest("Completed local refresh required")
        folder = candidates[-1].parents[1]
        original = json.loads((folder / "report.json").read_bytes())
        if original["status"] != "SOURCES_MATCH_DB_CHECK_REQUIRED":
            self.skipTest("Unchanged source set required")
        with tempfile.TemporaryDirectory() as tmp, patch.object(verification, "database") as database:
            batch = kb.validate_batch(folder / "bodies", folder / "source_plan.json")
            with patch.object(kb, "validate_batch", return_value=batch), patch.object(
                    refresh, "baseline", return_value=self.old):
                for key, value, reason in (
                        ("activated", True, "UNVERIFIED_REFRESH"),
                        ("candidateSnapshot", "0"*64, "UNVERIFIED_REFRESH"),
                        ("finished", "2000-01-01T00:00:00+00:00", "WRONG_COLLECTION_DATE"),
                        ("bodyAttempts", 11, "INCOMPLETE_REFRESH"),
                        ("comparison", [], "REVIEW_CHANGES_FIRST"),
                        ("lists", [dict(x,rowSha256="0"*64) for x in original["lists"]], "LIST_ROW_CHANGED")):
                    (Path(tmp)/"report.json").write_bytes(kb.canonical(dict(original, **{key:value})))
                    with self.subTest(key=key), self.assertRaisesRegex(kb.Blocked, reason):
                        verification.verify(Path(tmp))
            database.assert_not_called()

    def test_only_current_sources_and_no_drift(self):
        self.assertEqual(12,len(self.old))
        self.assertEqual(9372,sum(len(row[3]) for row in self.old.values()))
        for value in self.old.values():
            self.assertEqual("UNCHANGED",refresh.compare(value,value)["state"])

    def test_same_version_conflict_and_changed_locators(self):
        source=self.old["001706"]
        row,rec,version,parts=deepcopy(source)
        version["content_sha256"]="0"*64
        parts[0]["fragment_sha256"]="f"*64
        removed=parts.pop()
        result=refresh.compare(source,(row,rec,version,parts))
        self.assertEqual("CONFLICT_SAME_VERSION",result["state"])
        self.assertEqual([removed["locator"]],result["removed"])
        self.assertEqual([parts[0]["locator"]],result["modified"])

    def test_raw_drift_and_changed_identifier(self):
        source=self.old["001706"]
        row,rec,version,parts=deepcopy(source)
        rec["raw_sha256"]="0"*64
        self.assertEqual("RAW_CHANGED",refresh.compare(source,(row,rec,version,parts))["state"])
        row["mst"]="265307"
        self.assertEqual("VERSION_CHANGED",refresh.compare(source,(row,rec,version,parts))["state"])
        row["scope"]="HISTORY_SAMPLE"
        with self.assertRaisesRegex(kb.Blocked,"WRONG_SOURCE"):
            refresh.compare(source,(row,rec,version,parts))
