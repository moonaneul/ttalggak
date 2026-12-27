"""Exercise the preview service and optionally score real local model outputs."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

from followup import compare_request
from intake import source_suggestions
from acceptance import choose_steps, directly_relevant_field
from document_assistant import comparison_key, explicit_fields
from pipeline import OPENER, load_rows
from quantity_conditions import allowed_upload_failure, changed_quantity
from result_conditions import direct_result_clause
from run_ai import api_server, model_server
from time_conditions import decide_window


DATA = Path(__file__).resolve().parent / "data"
DEMO = json.loads((DATA / "corpus/education-demo.json").read_text(encoding="utf-8"))
GOLD = load_rows(DATA, "evaluation/education-change-gold.jsonl")


def request_for(case):
    return {"project_id": DEMO["project_id"], "requested_version": case["requested_version"],
            "active_version": case["active_version"], "user_text": case["input"],
            "evidence": DEMO["versions"][case["active_version"]]}


def outcome(expected, actual):
    payload = expected.get("payload") or request_for(expected)
    originals = {row["id"]: row["text"] for row in payload["evidence"]}
    return (expected["classification"] == actual["classification"]
            and expected["handling"] == actual["handling"]
            and set(expected["evidence_ids"]) == set(actual["evidence_ids"])
            and {citation["id"] for citation in actual["citations"]} == set(actual["evidence_ids"])
            and all(
                citation["offset_unit"] == "unicode_code_point"
                and citation["id"] in originals
                and 0 <= citation["start"] < citation["end"] <= len(originals[citation["id"]])
                and originals[citation["id"]][citation["start"]:citation["end"]] == citation["text"]
                for citation in actual["citations"]
            ))


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.token = secrets.token_urlsafe(24)
        self.server = api_server(0, DATA, 0, self.token)
        self.worker = Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.worker.join)
        self.addCleanup(self.server.shutdown)

    def post(self, action, payload, token=None):
        request = Request(f"http://127.0.0.1:{self.server.server_port}/preview/v1/drafts",
                          data=json.dumps({"action": action, "payload": payload}).encode(),
                          headers={"X-Internal-Token": self.token if token is None else token})
        with OPENER.open(request, timeout=5) as response:
            return json.load(response)

    def test_education_gold_and_code_point_citations(self):
        # Known replies exercise the adapter. This test does not measure model accuracy.
        replies = [("CHANGE", [2]), ("IN_SCOPE", [2]), ("UNCLEAR", []), ("MIXED", [1, 2])]
        for i, case in enumerate(GOLD):
            def model(payload, count, labels, port):
                label, refs = replies[i]
                return {"label": label, "refs": refs, "answer": "테스트 응답"}

            with self.subTest(id=case["id"]), patch(
                "run_ai.compare_request", side_effect=lambda p, *, port: compare_request(p, port=port, model_call=model)
            ):
                result = self.post("compare_request", request_for(case))
                self.assertTrue(outcome(case, result))
                if i == 1:
                    citation = result["citations"][0]
                    self.assertEqual(citation["end"], len(citation["text"]))
                    self.assertTrue(citation["text"].startswith("📄"))
                if i == 4:
                    self.assertFalse(result["model_used"])

    def test_rejects_other_project_evidence_and_invalid_token(self):
        payload = request_for(GOLD[0])
        with self.assertRaises(HTTPError) as invalid:
            self.post("compare_request", payload, token="wrong")
        self.assertEqual(invalid.exception.code, 403)
        payload["evidence"] = [{**payload["evidence"][0], "project_id": "OTHER"}]
        with self.assertRaises(HTTPError) as other:
            self.post("compare_request", payload)
        self.assertEqual(other.exception.code, 400)

    def test_model_failure_stays_in_review(self):
        with patch("run_ai.compare_request", side_effect=lambda p, *, port: compare_request(
            p, port=port, model_call=self.unavailable_model
        )):
            result = self.post("compare_request", request_for(GOLD[0]))
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["handling"], "model_unavailable")
        self.assertEqual(result["evidence_ids"], [])

    @staticmethod
    def unavailable_model(*args):
        raise TimeoutError

    def test_label_review_points_to_original_source(self):
        existing = {row["id"]: row for row in load_rows(DATA, "evaluation/development.jsonl")}
        reviewed = load_rows(DATA, "evaluation/development-label-review.jsonl")
        evidence = {row["id"]: row for row in load_rows(DATA, "corpus/synthetic.jsonl")}
        self.assertEqual(len(reviewed), len(existing))
        self.assertEqual({row["id"] for row in reviewed}, set(existing))
        for label in reviewed:
            case = existing[label["id"]]
            self.assertEqual(label["classification"], case["expected"]["classification"])
            self.assertEqual(set(label["evidence_ids"]), set(case["expected"]["evidence_ids"]))
            for key in label["evidence_ids"]:
                self.assertEqual((evidence[key]["project_id"], evidence[key]["version"]),
                                 (case["project_id"], case["version"]))

    def test_change_suites_use_separate_contract_families(self):
        used_ids = {DEMO["project_id"]}
        datasets = ("independent-change-gold.jsonl", "unseen-change-gold.jsonl", "frozen-check-gold.jsonl",
                    "time-rule-holdout-gold.jsonl", "time-rule-frozen-gold.jsonl")
        for dataset in datasets:
            path = DATA / "evaluation" / dataset
            if not path.exists():
                continue
            rows = load_rows(path.parent, path.name)
            self.assertEqual(len(rows), len({row["id"] for row in rows}))
            families = {case["payload"]["project_id"] for case in rows}
            self.assertFalse(used_ids & families)
            used_ids |= families
            for row in rows:
                payload = row["payload"]
                self.assertNotIn("classification", payload)
                self.assertLessEqual(set(row["evidence_ids"]), {item["id"] for item in payload["evidence"]})
                self.assertTrue(all(
                    (item["project_id"], item["version"]) == (payload["project_id"], payload["active_version"])
                    for item in payload["evidence"]
                ))

    def test_consult_does_not_repeat_known_fields(self):
        result = self.post("consult", {"text": "교육센터 신청 페이지", "known_fields": ["audience", "budget"]})
        self.assertNotIn("audience", result["missing_fields"])
        self.assertNotIn("budget", result["missing_fields"])
        self.assertIn("primary_action", {item["field"] for item in result["questions"]})

    def test_consult_rejects_non_source_and_wrong_field_quotes(self):
        text = "🐳 회원이 목록을 조회합니다. 예산은 90만원입니다."

        def proposed(*args, **kwargs):
            return {"items": [
                {"field": "budget", "quote": "회원이 목록을 조회합니다."},
                {"field": "budget", "quote": "예산은 100만원입니다."},
                {"field": "budget", "quote": "예산은 90만원입니다."},
            ]}

        suggestions = source_suggestions(text, ["budget", "audience", "delivery_date"], 0, model=proposed)
        self.assertEqual(len(suggestions), 1)
        item = suggestions[0]
        self.assertEqual(item["field"], "budget")
        self.assertEqual(text[item["start"]:item["end"]], "예산은 90만원입니다.")

    def test_recommendation_uses_eligible_evidence(self):
        for case in load_rows(DATA, "evaluation/matching.jsonl"):
            with self.subTest(id=case["id"]):
                actual = self.post("recommend", {key: case[key] for key in ("posting", "candidates")})
                ranked = [row["profile_id"] for row in actual["candidates"]]
                self.assertTrue(set(ranked) <= set(case["expected"]["candidate_ids_before_rank"]))
                self.assertLessEqual(len(ranked), 5)
                if case["expected"]["reference_relevant_ids"]:
                    self.assertIn(ranked[0], case["expected"]["reference_relevant_ids"])

    def test_extract_and_compare_keeps_source_values(self):
        docs = [{"id": "offer", "text": "📄 제안서\n금액: 150만원\n범위: 신청 관리"},
                {"id": "contract", "text": "금액: 200만원\n범위: 신청 관리"}]
        extracted = self.post("extract_conditions", {"documents": docs})
        self.assertEqual(extracted["missing_fields"], ["schedule"])
        item = extracted["fields"]["amount"][0]
        self.assertEqual(docs[0]["text"][item["start"]:item["end"]], "150만원")
        result = self.post("compare_conditions", {"documents": docs})
        self.assertEqual(result["conflicts"], ["amount"])
        self.assertEqual([x["value"] for x in result["fields"]["amount"]], ["150만원", "200만원"])

    def test_compares_equivalent_amount_and_calendar_date(self):
        docs = [{"id": "offer", "text": "금액: 1,500,000원\n일정: 2026년 12월 24일"},
                {"id": "contract", "text": "금액: 150만원\n일정: 2026-12-24"}]
        result = self.post("compare_conditions", {"documents": docs})
        self.assertEqual(result["conflicts"], [])
        self.assertEqual([x["value"] for x in result["fields"]["amount"]], ["1,500,000원", "150만원"])

    def test_preserves_ambiguous_amount_and_date(self):
        docs = [{"id": "offer", "text": "금액: 150만원(부가세 별도)\n일정: 12월 24일까지"},
                {"id": "contract", "text": "금액: 150만원\n일정: 2026-12-24"}]
        result = self.post("compare_conditions", {"documents": docs})
        self.assertEqual(result["conflicts"], ["amount", "schedule"])

    def test_acceptance_returns_guidance_only(self):
        result = self.post("acceptance_guide", {"criteria": [
            {"id": "XLSX", "expected_result": "엑셀에 선택한 회차의 신청자만 들어 있다",
             "procedure": "회차를 선택하고 다운로드를 누릅니다"}]})
        check = result["checks"][0]
        self.assertEqual(check["criterion_id"], "XLSX")
        self.assertEqual(check["missing"], ["test_input", "environment"])
        self.assertNotIn("passed", check)

    def test_acceptance_draft_keeps_contract_and_holds_steps_without_model(self):
        fixture = load_rows(DATA, "evaluation/acceptance-guide-gold.jsonl")[0]
        result = self.post("acceptance_draft", fixture["payload"])
        check, = result["checks"]
        self.assertEqual(check["expected_result"], fixture["payload"]["criteria"][0]["expected_result"])
        self.assertEqual(check["reason"], "model_unavailable")
        self.assertEqual(check["steps"], [])
        self.assertTrue(check["agreement_citations"])

    def test_document_draft_returns_no_invented_values_without_model(self):
        fixture = load_rows(DATA, "evaluation/document-assistant-gold.jsonl")[0]
        result = self.post("document_draft", fixture["payload"])
        self.assertEqual(result["model_status"], "unavailable")
        self.assertEqual(set(result["missing_fields"]), {"amount", "schedule", "scope"})
        self.assertTrue(all(not entries for entries in result["fields"].values()))

    def test_document_totals_normalize_only_comparable_values(self):
        proposal = "총 개발비 185만원, 부가세 포함."
        signed = "계약 금액 1,850,000원, 부가세 포함."
        self.assertEqual(comparison_key("amount", proposal), comparison_key("amount", signed))
        self.assertNotEqual(comparison_key("amount", proposal),
                            comparison_key("amount", signed.replace("포함", "별도")))
        self.assertNotEqual(comparison_key("amount", proposal),
                            comparison_key("amount", "선급금 185만원, 부가세 포함."))

    def test_document_reads_named_delivery_period_and_ignores_historical_amount(self):
        self.assertEqual(list(explicit_fields("납품 기간 | 계약일로부터 30일")), ["schedule"])
        self.assertEqual(list(explicit_fields("전년도 참고 사례의 개발비는 305만원이었다.")), [])
        self.assertEqual(list(explicit_fields("증빙 문서 보관 기간 | 30일")), [])

    def test_acceptance_keeps_the_exact_preparation_for_a_selected_check(self):
        preparation = {"id": "S", "quote": "20MB 테스트 음성 파일을 준비한다."}
        other = {"id": "S", "quote": "15MB 테스트 첨부 자료를 준비한다."}
        observe = {"id": "S", "quote": "녹음 자료 화면에서 파일을 업로드한다."}
        with patch("acceptance.ask_local_json", return_value={"refs": [3]}):
            self.assertEqual(choose_steps("녹음 파일 업로드는 20MB까지 지원한다.",
                                          [other, preparation, observe], 1), [preparation, observe])
        self.assertFalse(directly_relevant_field("이전 담당자는 수정할 수 없다.", "이전 담당자의 표시 이름을 수정한다."))
        self.assertTrue(directly_relevant_field("표시 이름을 수정할 수 있다.", "표시 이름을 수정한다."))
        self.assertFalse(directly_relevant_field("품목을 15개 담을 수 있다.", "첫 품목의 사진을 교체한다."))
        self.assertTrue(directly_relevant_field("등록한 상품 사진을 바꿀 수 있다.", "첫 품목의 사진을 교체한다."))

    def test_relative_time_checks_boundaries_and_asks_for_missing_time(self):
        rows = [{"id": "TIME-01", "project_id": "PROJECT", "version": "V1", "scope": "included",
                 "text": "담당자는 행사가 시작되기 45분 전부터 시작 15분 전까지 안내문을 편집할 수 있다.",
                 "related_requirement_ids": ["REQ-TIME"]}]
        for remaining, expected in ((45, "within_time"), (15, "within_time"), (14, "outside_time")):
            request = f"시작까지 {remaining}분 남았는데 담당자 계정에서 안내문을 편집할 수 없어요."
            self.assertEqual(decide_window(request, rows)[0], expected)
        result = self.post("compare_request", {
            "project_id": "PROJECT", "requested_version": "V1", "active_version": "V1",
            "user_text": "담당자인데 안내문을 편집할 수 없어요.", "evidence": rows,
        })
        self.assertEqual(result["decision_source"], "relative_time_rule")
        self.assertEqual(result["classification"], "needs_clarification")
        self.assertFalse(result["model_used"])
        self.assertIn("기준 시각", result["questions"][0])

    def test_time_rule_preserves_alternatives_and_reports_other_actions(self):
        row = {"id": "X", "scope": "included", "text": "안내문은 시작 30분 전까지 편집할 수 있다."}
        request = "20분 남았는데 안내문을 편집할 수 없어요."
        self.assertIsNone(decide_window(request, [row, {**row, "id": "Y"}]))
        self.assertIsNone(decide_window(request, [{**row, "text": "안내문은 시작 30분 전까지 편집할 수 없다."}]))
        self.assertIsNone(decide_window("20분 남았는데 안내문을 편집할 수 없어요. 문자 발송도 추가해 주세요.", [row]))
        self.assertIsNone(decide_window("20분 남았는데 일반 회원 계정에서 안내문을 편집할 수 없어요.", [row]))

    def test_time_rule_reads_repeated_event_and_requires_matching_reference(self):
        row = {"id": "X", "scope": "included",
               "text": "안내문은 개막 50분 전부터 개막 10분 전까지 편집할 수 있다."}
        request = "개막까지 50분 남았는데 안내문을 편집할 수 없어요."
        self.assertEqual(decide_window(request, [row])[0], "within_time")
        request = "개막 50분 전이고 안내문을 편집할 수 없어요."
        self.assertEqual(decide_window(request, [row])[0], "within_time")
        self.assertIsNone(decide_window(request, [{**row, "text": row["text"].replace("부터 개막", "부터 폐막")}]))

    def test_quantity_rule_distinguishes_scope_change_and_permitted_failure(self):
        cap = {"id": "CAP", "scope": "condition", "text": "증빙 문서는 최대 4개까지 첨부할 수 있다."}
        step = {"id": "STEP", "scope": "condition", "text": "상담 예약은 30분 단위로 접수한다."}
        self.assertEqual(changed_quantity("증빙 문서를 6개까지 첨부하게 해 주세요.", [cap]), cap)
        self.assertEqual(changed_quantity("상담 예약을 15분 단위로 바꿔 주세요.", [step]), step)
        self.assertIsNone(changed_quantity("증빙 문서 3개를 첨부할 수 없어요.", [cap]))
        self.assertIsNone(changed_quantity("증빙 사진을 6장까지 허용해 주세요.", [cap]))
        self.assertIsNone(changed_quantity("증빙 문서 6개를 첨부하게 해 주세요. 그리고 조회 오류도 고쳐 주세요.", [cap]))

    def test_permitted_upload_requires_single_file_and_same_unit(self):
        cap = {"id": "CAP", "scope": "condition", "text": "점검 보고서 파일은 최대 12MB까지 첨부할 수 있다."}
        other = {"id": "OUT", "scope": "excluded", "text": "점검 보고서 첨부 기능은 제외한다."}
        self.assertEqual(allowed_upload_failure("점검 보고서 12MB 파일이 첨부되지 않아요.", [cap]), cap)
        self.assertIsNone(allowed_upload_failure("점검 보고서 13MB 파일이 첨부되지 않아요.", [cap]))
        self.assertIsNone(allowed_upload_failure("점검 보고서 9GB 파일이 첨부되지 않아요.", [cap]))
        self.assertIsNone(allowed_upload_failure("점검 보고서 9MB 파일 두 개가 동시에 첨부되지 않아요.", [cap]))
        self.assertIsNone(allowed_upload_failure("점검 보고서 9MB 파일이 첨부되지 않아요.", [cap, other]))
        ocr = {"id": "OCR", "scope": "excluded", "text": "첨부한 점검 보고서의 OCR 색인은 제외한다."}
        self.assertEqual(allowed_upload_failure("점검 보고서 9MB 파일이 첨부되지 않아요.", [cap, ocr]), cap)

    def test_named_result_uses_the_clause_with_matching_context(self):
        direct = {"id": "D", "scope": "included", "text": "배출 신청이 완료되면 주민에게 접수 번호가 표시된다."}
        adjacent = {"id": "A", "scope": "included", "text": "운영 담당자는 접수 기록과 등록 시각을 볼 수 있다."}
        report = "폐기물 배출 신청이 끝났는데 접수 번호를 볼 수 없어요."
        self.assertEqual(direct_result_clause(report, [direct, adjacent]), direct)
        self.assertIsNone(direct_result_clause("접수 번호를 볼 수 없어요.", [direct, adjacent]))
        self.assertIsNone(direct_result_clause(report + " 그리고 문자 기능도 추가해 주세요.", [direct, adjacent]))

    def test_optional_semantic_recommendation_keeps_only_supported_keyword_candidates_without_model(self):
        flags = {"active": True, "opt_in": True, "available": True, "profile_valid": True,
                 "domain_related": True, "already_applied": False, "verified_skills": []}
        payload = {
            "posting": {"title": "연구실 이용권 인계", "owner_profile_id": "OWNER", "required_skills": []},
            "candidates": [
                {**flags, "id": "WORKFLOW",
                 "portfolio_items": [{"id": "P1", "text": "연구실 장비 운영 기록"}]},
                {**flags, "id": "ASSET",
                 "portfolio_items": [{"id": "P2", "text": "연구실 이용권 안내 포스터 편집"}]},
            ],
        }
        default = self.post("recommend", payload)
        enabled = self.post("recommend", {**payload, "semantic_review": True})
        self.assertEqual(set(row["profile_id"] for row in default["candidates"]), {"WORKFLOW", "ASSET"})
        self.assertEqual(enabled["semantic_status"], "unavailable")
        self.assertEqual([row["profile_id"] for row in enabled["candidates"]], ["WORKFLOW"])


def model_evaluation(device, java, cases=GOLD, build_request=request_for):
    rows = []
    with model_server("vulkan", "balanced", device) as (port, _):
        token = secrets.token_urlsafe(24)
        with api_server(port, DATA, 0, token) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                for case in cases:
                    body = json.dumps(
                        {"action": "compare_request", "payload": build_request(case)}, ensure_ascii=False
                    ).encode("utf-8")
                    if java:
                        response = subprocess.run(
                            [java, str(DATA.parent / "PreviewClient.java"), str(server.server_port)],
                            input=body, capture_output=True, check=True, timeout=85,
                            env={**os.environ, "SSAFY_LOOPBACK_TOKEN": token},
                        )
                        result = json.loads(response.stdout)
                    else:
                        request = Request(f"http://127.0.0.1:{server.server_port}/preview/v1/drafts",
                                          data=body, headers={"X-Internal-Token": token})
                        with OPENER.open(request, timeout=75) as response:
                            result = json.load(response)
                    rows.append({"id": case["id"], "match": outcome(case, result),
                                 "classification_match": case["classification"] == result["classification"],
                                 "handling_match": case["handling"] == result["handling"],
                                 "evidence_match": set(case["evidence_ids"]) == set(result["evidence_ids"]),
                                 "expected": {key: case[key] for key in ("classification", "handling", "evidence_ids")},
                                 "actual": result})
            finally:
                server.shutdown()
                worker.join()
    return {"cases": len(rows), "matches": sum(row["match"] for row in rows),
            "transport": "java_http_preview" if java else "python_http_preview", "results": rows}


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--model-report", type=Path)
    cli.add_argument("--device", default="Vulkan1")
    cli.add_argument("--java")
    cli.add_argument("--cases", type=Path, nargs="+", help="JSONL rows with payloads and expected values")
    cli.add_argument("--include-education", action="store_true")
    cli.add_argument("--require-perfect", action="store_true")
    args = cli.parse_args()
    if args.model_report:
        if args.cases:
            cases = [case for path in args.cases for case in load_rows(path.parent, path.name)]
            if args.include_education:
                cases = GOLD + cases
            report = model_evaluation(
                args.device, args.java, cases, lambda case: case.get("payload") or request_for(case)
            )
        else:
            report = model_evaluation(args.device, args.java)
        with args.model_report.open("x", encoding="utf-8") as output:
            json.dump(report, output, ensure_ascii=False, indent=2)
        print(f'{report["matches"]}/{report["cases"]} matched')
        if args.require_perfect and report["matches"] != report["cases"]:
            raise SystemExit(1)
    else:
        unittest.main(argv=[__file__])
