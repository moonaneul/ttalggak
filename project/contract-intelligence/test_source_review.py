"""Local rejection and parser tests only. No legal API traffic or acceptance claims."""
import tempfile
import unittest
from pathlib import Path
import urllib.parse
from unittest.mock import patch

import audit_standard_forms as forms
import legal_kb as kb
import verify_contract_cases as cases


class SourceReviewTest(unittest.TestCase):
    def test_modified_input_is_not_parsed(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "archive.zip"
            file.write_bytes(b"changed")
            with self.assertRaisesRegex(kb.Blocked, "UNREVIEWED_INPUT"):
                forms.pinned(file, forms.ARCHIVES[0][1])

    def test_binary_and_text_equivalence_are_separate(self):
        original = [(67, b"text"), (69, b"x")]
        self.assertEqual([69], forms.compare(original, [(67, b"text"), (69, b"y")])["differentRecordTags"])
        for altered in ([(67, b"other"), (69, b"x")], [(67, b"text")], []):
            with self.assertRaises(kb.Blocked):
                forms.compare(original, altered)

    def test_no_xml_declarations_or_duplicates(self):
        for raw in [b"<!DOCTYPE root><root/>", b"<PrecSearch><totalCnt>0</totalCnt><totalCnt>1</totalCnt></PrecSearch>",
                    b"<PrecSearch><totalCnt>2</totalCnt></PrecSearch>", b"<html/>",
                    b"<PrecSearch><error>denied</error><totalCnt>0</totalCnt></PrecSearch>"]:
            with self.assertRaises(kb.Blocked):
                cases.listing(raw, "97다45259")

    def test_empty_coverage_is_not_evidence(self):
        self.assertEqual((None, 0), cases.listing(b"<PrecSearch><totalCnt>0</totalCnt></PrecSearch>", "97다45259"))

    def test_case_link_is_not_saved_and_identity_must_match(self):
        row = ("<prec><판례일련번호>116435</판례일련번호><법원명>대법원</법원명>"
               "<사건번호>97다45259</사건번호><사건명>채무부존재확인</사건명>"
               "<선고일자>1998.03.13</선고일자><판례상세링크>OC=TEST_VALUE</판례상세링크></prec>")
        def wrap(text, count=1):
            return f"<PrecSearch><totalCnt>{count}</totalCnt>{text}</PrecSearch>".encode()
        self.assertEqual(("116435", 1), cases.listing(wrap(row), "97다45259"))
        self.assertEqual(("116435", 1), cases.listing(wrap(row.replace("97다", "97 다 ")), "97다45259"))
        self.assertEqual((None, 1), cases.listing(wrap(row), "95다7932"))
        self.assertEqual((None, 1), cases.listing(wrap(row.replace("97다45259", "97다452590")), "97다45259"))
        for old in ("대법원", "1998", "채무부존재확인", "116435"):
            with self.assertRaises(kb.Blocked):
                cases.listing(wrap(row.replace(old, "invalid")), "97다45259")
        with self.assertRaises(kb.Blocked):
            cases.listing(wrap(row + row, 2), "97다45259")

    def test_reject_other_body_and_encoded_echo(self):
        raw = ("<PrecService><판례정보일련번호>116435</판례정보일련번호><법원명>대법원</법원명>"
               "<사건번호>97다45259</사건번호><사건명>채무부존재확인</사건명>"
               "<선고일자>19980313</선고일자><판례내용>%54EST_VALUE</판례내용></PrecService>").encode()
        with self.assertRaisesRegex(kb.Blocked, "BODY_ID_MISMATCH"):
            cases.detail(raw, "97다45259", "1", "TEST_VALUE")
        with self.assertRaisesRegex(kb.Blocked, "CREDENTIAL_ECHO"):
            cases.detail(raw, "97다45259", "116435", "TEST_VALUE")

    def test_request_stops_on_first_error(self):
        report = {"attempts": 0, "cases": []}
        with patch.object(kb, "_request_xml", side_effect=kb.Blocked("HTTP_403")) as send:
            with self.assertRaisesRegex(kb.Blocked, "HTTP_403"):
                cases.verify("TEST_VALUE", report)
        self.assertEqual(1, send.call_count)
        self.assertEqual(1, report["attempts"])
        self.assertNotIn("TEST_VALUE", str(report))
        url = send.call_args.args[0]
        self.assertNotIn("TEST_VALUE", url)
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        self.assertEqual([next(iter(cases.CASES))], query["nb"])
        self.assertEqual(["prec"], query["target"])

    def test_individual_queries_never_borrow_other_results_or_log_links(self):
        empty = b"<PrecSearch><totalCnt>0</totalCnt></PrecSearch>"
        other = ("<PrecSearch><totalCnt>1</totalCnt><prec><사건번호>97다45259</사건번호>"
                 "<판례상세링크>OC=TEST_VALUE</판례상세링크></prec></PrecSearch>").encode()
        report = {"attempts": 0, "cases": [], "allowRag": False}
        with patch.object(cases.time, "sleep"), patch("builtins.print") as output, patch.object(
                kb, "_request_xml", side_effect=[other, empty, empty, empty]) as send:
            cases.verify("TEST_VALUE", report)
        self.assertEqual(4, report["attempts"])
        for number, call in zip(cases.CASES, send.call_args_list, strict=True):
            url = urllib.parse.urlsplit(call.args[0])
            self.assertEqual("/DRF/lawSearch.do", url.path)
            self.assertEqual({"target": ["prec"], "nb": [number], "type": ["XML"], "display": ["20"]},
                             urllib.parse.parse_qs(url.query))
        self.assertEqual("COVERAGE_GAP", report["status"])
        self.assertEqual(list(cases.CASES), report["notFound"])
        self.assertEqual(["NUMBER_MISMATCH"] + ["EMPTY_LIST"] * 3, [x["result"] for x in report["lookups"]])
        self.assertFalse(report["cases"])
        self.assertNotIn("TEST_VALUE", str(report) + str(output.call_args_list))

    def test_only_matched_numbers_reach_body_and_partial_is_not_pass(self):
        # Protocol test only. These bytes cannot be used as case evidence.
        def response(number, detail=False):
            day, title, pinned, _ = cases.CASES[number]
            root, tag = ("PrecService", "판례정보일련번호") if detail else ("prec", "판례일련번호")
            row = (f"<{root}><{tag}>{pinned}</{tag}><법원명>대법원</법원명>"
                   f"<사건번호>{number}</사건번호><사건명>{title}</사건명><선고일자>{day}</선고일자>"
                   f"<판례내용>{'x' * 120}</판례내용></{root}>")
            return (row if detail else f"<PrecSearch><totalCnt>1</totalCnt>{row}</PrecSearch>").encode()

        for missing in (None, "97다45259"):
            report = {"attempts": 0, "cases": [], "allowRag": False}
            matched = [n for n in cases.CASES if n != missing]
            data = [response(n) if n != missing else b"<PrecSearch><totalCnt>0</totalCnt></PrecSearch>"
                    for n in cases.CASES] + [response(n, True) for n in matched]
            with patch.object(cases.time, "sleep"), patch("builtins.print"), patch.object(
                    kb, "_request_xml", side_effect=data) as send:
                cases.verify("TEST_VALUE", report)
            self.assertEqual("COVERAGE_GAP" if missing else "SOURCE_CHANGED_REVIEW_REQUIRED", report["status"])
            self.assertEqual(matched, report["changedBodies"])
            self.assertFalse(report["allowRag"])
            self.assertEqual(4 + len(matched), report["attempts"])
            self.assertEqual(matched, [row["caseNo"] for row in report["cases"]])
            for n, call in zip(matched, send.call_args_list[4:], strict=True):
                url = urllib.parse.urlsplit(call.args[0])
                self.assertEqual("/DRF/lawService.do", url.path)
                self.assertEqual([cases.CASES[n][2]], urllib.parse.parse_qs(url.query)["ID"])

    def test_original_report_only_and_no_network(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(kb, "_request_xml") as send:
            path = Path(directory) / "report.json"
            path.write_bytes(b'{"allowRag":true}')
            with self.assertRaisesRegex(kb.Blocked, "REPORT_HASH_MISMATCH"):
                cases.check_baseline(path)
            send.assert_not_called()

    def test_pinned_case_and_text_changes(self):
        self.assertEqual("113983", cases.CASES["95다7932"][2])
        self.assertEqual(set(cases.CASES), set(cases.BODY_OBSERVATIONS))
        rows = [{"caseNo": n, "bodyChars": size, "bodyTextSha256": digest}
                for n, (size, digest) in cases.BODY_OBSERVATIONS.items()]
        self.assertEqual([], cases.changed_bodies(rows))
        rows[0]["bodyChars"] += 1
        rows[1]["bodyTextSha256"] = rows[2]["bodyTextSha256"]
        self.assertEqual(["95다7932", "97다45259"], cases.changed_bodies(rows))
