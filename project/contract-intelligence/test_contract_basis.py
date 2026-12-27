"""Synthetic source-preservation tests only; no legal or model accuracy claim."""
import copy
import unittest

import contract_basis as cb
import legal_kb as kb


def basis_fixture(saved=False, direct=False):
    origin = {"postingItemId": "101", "draftItemId": None, "threadId": "41", "replyId": "42",
              "originalAnswerState": "INCLUDED", "originalAnswerText": "합성 응답 원문"}
    proposal = {"postingRevisionId": "21", "applicationRevisionId": "22", "applicationVersion": 3,
                "invitationId": None, "invitationSnapshotHash": None, "applicationHash": "b"*64,
                "workPlan": "합성 업무계획", "additionalCosts": "아직 협의", "availableStartProposal": "2027-01-01"}
    if direct:
        origin = {k: None for k in origin}; origin["draftItemId"] = "opaque-draft-item-abc"
        proposal = {k: None for k in proposal}; proposal.update(invitationId="31",invitationSnapshotHash="d"*64)
    origin["sourceItem"] = {"sourceId": origin["draftItemId"] if direct else origin["postingItemId"],
                            "title":"합성 기존 원문 제목", "text":"합성 기존 공고/초대 원문", "kind":"FEATURE",
                            "audience":"COMMON", "knowledgeState":"KNOWN", "scopeState":None if direct else "included"}
    item = {"requirementId": "9007199254740993", "title": "합성 기능", "text": "테스트 범위 3개\n원문 유지", "kind": "FUNCTION", "scopeType": "INCLUDED",
            "additionalAmountWon": 0 if direct else 200_000, "additionalDays": 0 if direct else 2, "origin": origin}
    base = {"schemaVersion": cb.VERSION, "dataBoundary": cb.BOUNDARY, "guard": {"workspaceId":"1","revisionId":"2","rowVersion":7,"stateEpoch":9,"snapshotHash":"a"*64},
            "actorRole":"CLIENT","basisFormat":"direct-invitation-contract-v1" if direct else "proposal-contract-draft-v1",
            "baseAmountWon":1_000_000,"baseDurationDays":10,"amountWon":1_000_000+item["additionalAmountWon"],"durationDays":10+item["additionalDays"],
            "items":[item],"proposalContext":proposal,"savedTerms":{},"schedule":None,"criteria":[],"payments":[],"agreementState":"DRAFT_TERMS_INCOMPLETE"}
    if saved:
        base.update(agreementState="SAVED_DRAFT_TERMS", savedTerms={"paymentClause":"합성 납품 후 지급", "additionalCosts":"명시된 조건 외 별도 협의",
                    "sourceCodeClause":"당사자 협의사항", "defectSupportClause":"합성 하자 조건", "cancellationClause":"합성 해지 조건"},
                    schedule={"taxType":"INCLUDED","startMode":"AGREED_START","startDate":None,"deliveryDueDate":None,
                              "reviewDays":5,"recheckDays":3,"reviewStartRule":"SUBMISSION","explicitReviewDate":None},
                    criteria=[{"criterionId":"3","requirementId":item["requirementId"],"inspectorType":"CLIENT","method":"합성 검수 방법",
                               "expectedResult":"합성 결과","environmentJson":"{\"note\":\"합성 환경\"}","required":True}],
                    payments=[{"sequenceNo":1,"amountWon":base["amountWon"],"conditionText":"합성 납품 후 지급","dueDate":None}])
    return base


class ContractBasisTest(unittest.TestCase):
    def test_application_and_direct_shape(self):
        for saved in (False, True):
            for direct in (False, True):
                b = basis_fixture(saved, direct)
                self.assertEqual(b, cb.validate_basis(b))
                self.assertEqual("9007199254740993", cb.prepare_preview(b)["facts"]["items"][0]["requirementId"])

    def test_preview_no_auto_confirmation_and_proposal_separate(self):
        b = basis_fixture()
        b["items"][0]["scopeType"] = "DEFERRED"
        p = cb.prepare_preview(b)
        self.assertIn("requirement:9007199254740993", p["unresolved"])
        self.assertIsNone(p["facts"]["schedule"])
        self.assertNotIn("workPlan", p["facts"])
        self.assertEqual("합성 업무계획", p["proposalContext"]["workPlan"])
        self.assertEqual("DRAFT_ONLY_REQUIRES_USER_REVIEW", p["status"])

    def test_valid_consistency_not_contract_approval(self):
        b = basis_fixture(True)
        r = cb.review_consistency(b, cb.prepare_preview(b))
        self.assertEqual("STRUCTURED_FACTS_MATCH_ONLY", r["status"])
        self.assertFalse(r["allowCommit"])

    def test_exact_original_text_and_copy(self):
        b = basis_fixture(True)
        p = cb.prepare_preview(b)
        self.assertEqual("테스트 범위 3개\n원문 유지", p["facts"]["items"][0]["text"])
        p["facts"]["items"][0]["text"] = "변조"
        self.assertNotEqual(b["items"][0]["text"], p["facts"]["items"][0]["text"])
        self.assertIn("FACT_MISMATCH:items", cb.review_consistency(b,p)["issues"])

    def test_amount_duration_and_scope_distortion(self):
        b = basis_fixture(True); p = cb.prepare_preview(b)
        p["facts"]["amountWon"] *= 10; p["facts"]["durationDays"] += 1
        p["facts"]["items"][0]["scopeType"] = "EXCLUDED"
        self.assertEqual({"FACT_MISMATCH:amountWon","FACT_MISMATCH:durationDays","FACT_MISMATCH:items"}, set(cb.review_consistency(b,p)["issues"]))

    def test_missing_requirements_detected(self):
        b = basis_fixture(); p = cb.prepare_preview(b); p["facts"]["items"] = []
        self.assertIn("FACT_MISMATCH:items", cb.review_consistency(b,p)["issues"])

    def test_original_request_retained_and_foreign_origin_rejected(self):
        b = basis_fixture(); p = cb.prepare_preview(b)
        self.assertEqual("합성 기존 공고/초대 원문", p["facts"]["items"][0]["origin"]["sourceItem"]["text"])
        b["items"][0]["origin"]["sourceItem"]["sourceId"] = "999"
        with self.assertRaisesRegex(kb.Blocked,"ORIGINAL_REQUEST_ORIGIN_MISMATCH"): cb.validate_basis(b)

    def test_other_project_or_version(self):
        b = basis_fixture(); p = cb.prepare_preview(b); b["guard"]["workspaceId"] = "999"
        self.assertIn("STALE_OR_FOREIGN_BASIS", cb.review_consistency(b,p)["issues"])
        b = basis_fixture(); p = cb.prepare_preview(b); b["guard"]["rowVersion"] += 1
        self.assertIn("BASIS_DIGEST_MISMATCH", cb.review_consistency(b,p)["issues"])

    def test_illegal_status_and_legal_claim(self):
        b = basis_fixture(); p = cb.prepare_preview(b); p["status"] = "CONFIRMED"; p["legalReviewStatus"] = "VALID"
        r = cb.review_consistency(b,p)
        self.assertIn("UNAUTHORIZED_STATE_CHANGE",r["issues"]);self.assertIn("UNVERIFIED_LEGAL_CLAIM",r["issues"])

    def test_invalid_base_arithmetic(self):
        b = basis_fixture(); b["amountWon"] += 1
        with self.assertRaisesRegex(kb.Blocked,"AMOUNT_OR_DURATION_MISMATCH"): cb.validate_basis(b)

    def test_boolean_amount_is_not_integer(self):
        b = basis_fixture(); b["amountWon"] = True
        with self.assertRaisesRegex(kb.Blocked,"INVALID_AMOUNT"): cb.validate_basis(b)

    def test_no_unsourced_additional_amount(self):
        b = basis_fixture(); b["items"][0]["origin"]["threadId"] = b["items"][0]["origin"]["replyId"] = None
        with self.assertRaisesRegex(kb.Blocked,"UNSOURCED_ADDITIONAL_TERMS"): cb.validate_basis(b)

    def test_no_saved_defaults_when_unsupplemented(self):
        b = basis_fixture(); b["schedule"] = basis_fixture(True)["schedule"]
        with self.assertRaisesRegex(kb.Blocked,"UNSAVED_TERMS_MUST_NOT_BE_FACTS"): cb.validate_basis(b)

    def test_payment_conflict(self):
        b = basis_fixture(True); b["payments"][0]["amountWon"] += 1
        with self.assertRaisesRegex(kb.Blocked,"PAYMENT_CONFLICT"): cb.validate_basis(b)

    def test_criteria_out_of_scope_and_missing(self):
        b = basis_fixture(True); b["criteria"][0]["requirementId"] = "99"
        with self.assertRaisesRegex(kb.Blocked,"DUPLICATE_OR_OUT_OF_SCOPE_CRITERION"): cb.validate_basis(b)
        b = basis_fixture(True); b["criteria"] = []
        with self.assertRaisesRegex(kb.Blocked,"MISSING_ACCEPTANCE_CRITERIA"): cb.validate_basis(b)

    def test_fixed_date_mismatch(self):
        b = basis_fixture(True); b["schedule"].update(startMode="FIXED_DATE",startDate="2027-01-01",deliveryDueDate="2027-01-13")
        cb.validate_basis(b)
        b["schedule"]["deliveryDueDate"] = "2027-01-12"
        with self.assertRaisesRegex(kb.Blocked,"DELIVERY_DATE_MISMATCH"): cb.validate_basis(b)

    def test_boundary_and_unapproved_fields(self):
        b = basis_fixture(); b["dataBoundary"] = "EXTERNAL_OK"
        with self.assertRaisesRegex(kb.Blocked,"INVALID_LOCAL_DATA_BOUNDARY"): cb.validate_basis(b)
        b = basis_fixture(); b["unexpectedPersonalData"] = "synthetic"
        with self.assertRaisesRegex(kb.Blocked,"INVALID_BASIS_SHAPE"): cb.validate_basis(b)

    def test_oversized_basis_no_truncation(self):
        b = basis_fixture(); b["items"][0]["text"] = "x" * 241000
        with self.assertRaisesRegex(kb.Blocked,"AI_INPUT_TOO_LARGE_NO_TRUNCATION"): cb.validate_basis(b)


if __name__ == "__main__": unittest.main(verbosity=2)
