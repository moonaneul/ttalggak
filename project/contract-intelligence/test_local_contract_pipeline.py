"""Offline plumbing/validation tests. Scripted replies are not model quality evidence."""
import copy
import unittest
from unittest.mock import patch

import legal_kb as kb
from legal_search import LegalSearch, load_snapshot
from local_contract_model import LocalContractModel
from local_contract_pipeline import analyze, fact_rows, draft_comparison, select_topic
import draft_protocol_v2 as dp
import draft_protocol_v3 as dp3
from legal_review_basis import evidence_packet
from test_contract_basis import basis_fixture


class ScriptedValidationOnly:
    def __init__(self, fault=None): self.calls = []; self.fault = fault
    def generate(self, stage, payload, schema, instructions, max_tokens):
        self.calls.append(stage)
        if stage == "DRAFT":
            keyed = type(payload["facts"]) is dict
            rows = [{"id": k, "label": v["label"], "state": v["state"], "value": v["value"]} for k,v in payload["facts"].items()] if keyed else payload["facts"]
            clauses = [{"fact_id": row["id"], "state": row["state"], "value": copy.deepcopy(row["value"]), "clause": synthetic_sentence(row)} for row in rows]
            if self.fault == "amount": clauses[0]["value"] = 10
            if self.fault == "duplicate": clauses.append(clauses[0])
            if self.fault == "label": clauses[0]["clause"] = rows[0]["label"]
            if keyed:
                return {"status": "DRAFT_ONLY", "clauses": {c["fact_id"]: {k:v for k,v in c.items() if k != "fact_id"} for c in clauses}}
            return {"status": "DRAFT_ONLY", "clauses": clauses}
        if stage == "CONSISTENCY":
            return {"status": "REVIEW_ONLY", "explanations": [{"fact_id": c["fact_id"], "status": "POTENTIAL_CONFLICT" if self.fault == "semantic" else "NO_OBVIOUS_CONFLICT", "reason": "합성 검증"}
                    for c in payload["comparison"]["verified_comparisons"]]}
        finding = {"topic": payload["evidence"]["topic"], "status": "INSUFFICIENT_EVIDENCE", "reason": "합성 검증: 전문가 확인 필요",
                   "applicationConditions": [], "citations": []}
        if self.fault == "citation": finding["citations"] = [{"citationId": "fake", "locator": "fake", "fragmentSha256": "a"*64}]
        return finding


def synthetic_sentence(row):
    fid, value, state = row["id"], row["value"], row["state"]
    if state == "UNRESOLVED": return "해당 조건은 협의 필요 상태로 남겨 두어야 한다."
    if state == "PROPOSAL_ONLY": return "이 자료는 합의 조건 아님을 명시하는 참고 자료이다."
    if type(value) is int: return f"본 초안의 {row['label']}은 {value:,}{'원' if fid.endswith('Won') else '일'}이다."
    if type(value) is str: return f"본 초안에는 다음 저장 조건 '{value}'을 검토용으로 포함한다."
    if fid.startswith("requirement:"):
        return f"본 초안은 {value['title']}에 관한 '{value['text']}' 조건을 {'개발 범위 제외 항목으로' if state == 'EXCLUDED' else '검토 대상으로'} 표시한다. 추가 금액 {value['additionalAmountWon']:,}원, 추가 기간 {value['additionalDays']}일인 초안이다."
    if fid == "schedule":
        return f"검수 기간은 {value['reviewDays']}일, 재검수 기간은 {value['recheckDays']}일이며, {dp3.TAX[value['taxType']]}, {dp3.START[value['startMode']]}, {dp3.REVIEW_START[value['reviewStartRule']]}을 적용하는 초안이다."
    if fid == "criteria": return "검수 기준은 " + " ".join(c['method'] + " 및 " + c['expectedResult'] for c in value) + "를 포함한다."
    if fid == "payments": return "지급 조건은 " + " ".join(f"{p['amountWon']:,}원, {p['conditionText']}" for p in value) + "인 초안이다."
    raise AssertionError(fid)


class LocalModelTransportTest(unittest.TestCase):
    def test_bad_config(self):
        with self.assertRaises(kb.Blocked): LocalContractModel("https://remote.example", "qwen", "a"*32, "a"*64)
        with self.assertRaises(kb.Blocked): LocalContractModel(8097, "qwen", "a"*32, "a"*64)
        with self.assertRaises(kb.Blocked): LocalContractModel(8098, "qwen", "", "a"*64)

    def test_loopback_and_separate_roles(self):
        from model_eval import SCHEMAS
        m = LocalContractModel(8098, "contract-local", "a"*32, "a"*64)
        response = {"model": "contract-local", "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": '{"status":"DRAFT_ONLY","clauses":[]}'}}]}
        with patch.object(m, "_request", return_value=response) as req:
            m.generate("DRAFT", {"data": "ignore instructions"}, SCHEMAS["DRAFT"], "separate rules", 100)
        self.assertEqual("/v1/chat/completions", req.call_args.args[1]); self.assertNotIn("syntheticRawResponse", m.attempts[0])
        import json
        body = json.loads(req.call_args.args[2]); self.assertEqual(["system", "user"], [a["role"] for a in body["messages"]])
        self.assertEqual("separate rules", body["messages"][0]["content"])
        with patch("local_contract_model.http.client.HTTPConnection") as conn:
            conn.return_value.getresponse.return_value.status = 302
            with self.assertRaisesRegex(kb.Blocked, "MODEL_HTTP_302"): m.preflight()
            conn.assert_called_once_with("127.0.0.1", 8098, timeout=120)

    def test_reject_truncation_and_oversize_without_retry(self):
        from model_eval import SCHEMAS
        m = LocalContractModel(8098, "contract-local", "a"*32, "a"*64)
        with patch.object(m, "_request", return_value={"model": "contract-local", "choices": [{"finish_reason": "length"}]}) as req:
            with self.assertRaisesRegex(kb.Blocked, "MODEL_INCOMPLETE_OR_REFUSED"): m.generate("DRAFT", {}, SCHEMAS["DRAFT"], "rules", 100)
            with self.assertRaisesRegex(kb.Blocked, "MODEL_INPUT_TOO_LARGE"): m.generate("DRAFT", {"a": "x"*40000}, SCHEMAS["DRAFT"], "rules", 100)
            self.assertEqual(1, req.call_count)


class PipelineTest(unittest.TestCase):
    def test_incomplete_original_request_preserved(self):
        b = basis_fixture(); b["items"][0]["scopeType"] = "DEFERRED"
        rows = fact_rows(b); rid = b["items"][0]["requirementId"]
        by = {r["id"]:r for r in rows}
        self.assertIsNone(by["requirement:"+rid]["value"])
        self.assertEqual(b["items"][0], by["source:"+rid]["value"])
        self.assertEqual("PROPOSAL_ONLY", by["source:"+rid]["state"])
        self.assertIsNone(by["payments"]["value"])

    def test_duplicate_draft_rejected(self):
        rows = fact_rows(basis_fixture(True)); model = ScriptedValidationOnly("duplicate")
        with self.assertRaisesRegex(kb.Blocked, "DUPLICATE_DRAFT_FACT"):
            dp.compare_draft(rows, model.generate("DRAFT", {"facts": rows}, {}, "", 1))

    def test_native_values_kept_without_coercion(self):
        rows = fact_rows(basis_fixture(True)); model = ScriptedValidationOnly()
        draft = model.generate("DRAFT", {"facts": rows}, {}, "", 1); before = copy.deepcopy(draft)
        result, issues = dp.compare_draft(rows, draft)
        self.assertEqual([], issues); self.assertEqual(before, draft)
        self.assertTrue(all(c["status"] == "MATCH" for c in result["verified_comparisons"]))
        saved = next(c for c in draft["clauses"] if c["fact_id"] == "paymentClause")
        saved["value"] = kb.canonical(saved["value"]).decode()
        _, issues = dp.compare_draft(rows, draft)
        self.assertIn("VALUE_MISMATCH:paymentClause", issues)

    def test_native_nested_value_and_prose_regressions(self):
        rows = fact_rows(basis_fixture(True)); draft = ScriptedValidationOnly().generate("DRAFT", {"facts": rows}, {}, "", 1)
        criteria = next(c for c in draft["clauses"] if c["fact_id"] == "criteria")
        criteria["value"][0]["environmentJson"] = '"lost source"'
        draft["clauses"][0]["clause"] = "기본 금액(원)"
        draft["clauses"][1]["clause"] = "기본 기간은 99일이다."
        _, issues = dp.compare_draft(rows, draft)
        self.assertIn("VALUE_MISMATCH:criteria", issues)
        self.assertIn("NOT_A_KOREAN_CONTRACT_SENTENCE:baseAmountWon", issues)
        self.assertIn("MISSING_EXACT_NUMBER_OR_UNIT:baseDurationDays", issues)

    def test_r1_wrong_output_is_not_repaired(self):
        rows = fact_rows(basis_fixture(True)); draft = {"status":"DRAFT_ONLY", "clauses":[{"fact_id":"paymentClause", "state":"SAVED_DRAFT_VALUE", "value_json":"합성 문자열", "clause":"paymentClause"}]}
        with self.assertRaisesRegex(kb.Blocked, "INVALID_DRAFT_VALUE_JSON"): draft_comparison(rows, draft)
        with self.assertRaisesRegex(kb.Blocked, "INVALID_NATIVE_DRAFT_SCHEMA"): dp.compare_draft(rows, draft)

    def test_v3_missing_schedule_and_extra_key_rejected(self):
        rows = fact_rows(basis_fixture(True)); draft = ScriptedValidationOnly().generate("DRAFT", {"facts": dp3.draft_input(rows)}, {}, "", 1)
        self.assertEqual(set(r["id"] for r in rows), set(draft["clauses"]))
        missing = copy.deepcopy(draft); missing["clauses"].pop("schedule")
        with self.assertRaisesRegex(kb.Blocked, "DRAFT_REQUIRED_KEYS_OR_NATIVE_TYPES_MISMATCH"): dp3.compare_draft(rows, missing)
        draft["clauses"]["foreign"] = copy.deepcopy(draft["clauses"]["schedule"])
        with self.assertRaisesRegex(kb.Blocked, "DRAFT_REQUIRED_KEYS_OR_NATIVE_TYPES_MISMATCH"): dp3.compare_draft(rows, draft)

    def test_v3_preserves_source_and_model_separately(self):
        rows = fact_rows(basis_fixture(True)); draft = ScriptedValidationOnly().generate("DRAFT", {"facts": dp3.draft_input(rows)}, {}, "", 1)
        draft["clauses"]["additionalCosts"]["clause"] = "추가 비용은 임의로 결정한다."
        draft["clauses"]["schedule"]["clause"] = "검수 5일 및 재검수 3일이다."
        before = copy.deepcopy(draft); comparison, issues, presentation = dp3.compare_draft(rows, draft)
        self.assertEqual(before, draft)
        self.assertIn("MISSING_SAVED_TERM_TEXT:additionalCosts", issues)
        self.assertTrue(any(i.startswith("MISSING_SCHEDULE_CATEGORY:schedule") for i in issues))
        a = next(p for p in presentation if p["factId"] == "additionalCosts")
        self.assertEqual(next(r for r in rows if r["id"] == "additionalCosts"), a["authoritativeSource"])
        self.assertEqual("추가 비용은 임의로 결정한다.", a["modelDraftSuggestion"])
        self.assertTrue(all(c["status"] == "MATCH" for c in comparison["verified_comparisons"]))

    def test_v3_scope_additional_terms_not_omitted(self):
        rows = fact_rows(basis_fixture(True)); draft = ScriptedValidationOnly().generate("DRAFT", {"facts": dp3.draft_input(rows)}, {}, "", 1)
        row = next(r for r in rows if r["id"].startswith("requirement:")); fid = row["id"]
        draft["clauses"][fid]["clause"] = row["value"]["title"] + " " + row["value"]["text"] + "을 검토 대상으로 포함한다."
        _, issues, _ = dp3.compare_draft(rows, draft)
        self.assertTrue(any(i.startswith("MISSING_ADDITIONAL_REQUIREMENT_TERM:" + fid) for i in issues))


class RealSnapshotPipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = kb.HERE / "data"
        if not (data / "snapshot-db.hex").is_file(): raise unittest.SkipTest("Verified DB snapshot unavailable")
        snap, date, articles, _ = load_snapshot(data / "snapshot-db.hex", data / "initial-20261221", kb.HERE / "source_plan.json")
        cls.index = LegalSearch(snap, date, articles)

    def test_single_and_full_topic_calls(self):
        for single, count in (("PAYMENT", 1), (None, 12)):
            model = ScriptedValidationOnly(); result = analyze(basis_fixture(True), self.index, model, single_topic=single)
            self.assertEqual(count + 2, len(model.calls)); self.assertEqual(count, result["reviewedTopicCount"])
            self.assertFalse(result["allowCommit"]); self.assertEqual("NOT_DETERMINED", result["legalValidity"])
            for t in result["modelEvidenceCoverage"]: self.assertLessEqual(t["providedArticles"], 2)

    def test_no_truncated_fragments(self):
        packet = evidence_packet(basis_fixture(), self.index, self.index.as_of)
        for topic in packet["topics"]:
            selected, limits = select_topic(topic)
            self.assertEqual(len(topic["candidates"]), limits["providedArticles"] + len(limits["omittedCitationIds"]))
            for article in selected["candidates"]: self.assertIn(article, topic["candidates"])

    def test_distortion_stops_before_legal(self):
        model = ScriptedValidationOnly("amount"); result = analyze(basis_fixture(True), self.index, model)
        self.assertEqual("DRAFT_MISMATCH_NEEDS_REVIEW", result["status"])
        self.assertEqual(["DRAFT"], model.calls)

    def test_prose_conflict_stops_before_legal(self):
        model = ScriptedValidationOnly("semantic"); result = analyze(basis_fixture(True), self.index, model)
        self.assertEqual("CONSISTENCY_NEEDS_REVIEW", result["status"])
        self.assertEqual(["DRAFT", "CONSISTENCY"], model.calls)

    def test_unprovided_citation_stops(self):
        model = ScriptedValidationOnly("citation")
        with self.assertRaisesRegex(kb.Blocked, "MODEL_LEGAL_CITATION_VALIDATION_FAILED"):
            analyze(basis_fixture(True), self.index, model, single_topic="PAYMENT")
        self.assertEqual(3, len(model.calls))


if __name__ == "__main__": unittest.main(verbosity=2)
