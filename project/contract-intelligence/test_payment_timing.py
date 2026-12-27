"""Regression checks for payment deadlines, citation relevance and isolated jobs."""
import json
import threading
import unittest
from legal_snapshots import BASELINE
from copy import deepcopy

import contract_transport as wire
import legal_kb as kb
from local_trial_cases import make_case, TRANSFER_CASE, SECOND_CASE
from payment_timing import observe, quality, timing_fragment
from payment_jobs import PaymentJobs
from run_offline_trial import parse_completion


class TimingTest(unittest.TestCase):
    def test_payment_question_shape_is_local_to_generation(self):
        import re
        from payment_timing import Adapter
        import hybrid_review_v4 as v4
        for lookup in ({}, {"E001":{}}):
            view = {"paymentClause":"작성한 조건"}
            schema = Adapter.schema("PAYMENT",lookup,view)
            for branch in schema.get("anyOf",[schema]):
                pattern = branch["properties"]["contractQuestion"]["pattern"]
                self.assertTrue(re.fullmatch(pattern,"합격일을 언제로 정했나요?"))
                for invalid in ("지급 의무가 있습니다.", "왜요? 언제요?", "가"*251+"?"):
                    self.assertFalse(re.fullmatch(pattern,invalid))
        self.assertNotIn("pattern",v4.STRING)

    def test_rejected_model_text_is_withheld_but_outage_still_fails(self):
        from unittest.mock import Mock, patch
        jobs = PaymentJobs(Mock)
        try:
            with patch("payment_jobs.analyze_v5", side_effect=kb.Blocked("LEGAL_NOT_A_BOUNDED_QUESTION")):
                self.assertEqual(jobs.run({},None), {"status":"HELD","question":None,"applicationCheck":None,"citations":[]})
            for code in ("MODEL_LOOPBACK_CONNECTION_FAILED", "MODEL_IDENTITY_MISMATCH", "SOURCE_DRAFT_MISMATCH"):
                with patch("payment_jobs.analyze_v5", side_effect=kb.Blocked(code)):
                    with self.assertRaises(kb.Blocked):
                        jobs.run({},None)
        finally:
            jobs.close()

    def test_no_date_vs_text_relative_term_vs_date_field(self):
        row=make_case(TRANSFER_CASE)["payments"][0]
        self.assertEqual("NO_DATE_OR_RECOGNIZED_TIMING",observe([row])["state"])
        self.assertTrue(observe([row])["mentionsApproval"])
        self.assertEqual("NO_SAVED_PAYMENT",observe([])["state"])
        for text in ("납품 후 7영업일 이내 지급","검수 후 3일 내 지급","인수 즉시 지급","매월 25일 지급"):
            row["conditionText"]=text
            self.assertEqual("TEXT_TIMING_REQUIRES_REVIEW",observe([row])["state"])
        row.update(dueDate="2027-03-11",conditionText="검수 후 송금")
        self.assertEqual("DATED",observe([row])["state"])

    def test_wrong_fragment_types_excluded_for_payment_timing(self):
        self.assertFalse(timing_fragment("보수 또는 보수액의 약정이 없는 때에는 관습에 의하여 지급하여야 한다."))
        self.assertFalse(timing_fragment("여행자는 약정한 시기에 대금을 지급하여야 한다."))
        self.assertFalse(timing_fragment("하도급대금의 지급기일 전에 구매대금이나 사용대가의 전부를 지급하게 하는 행위"))
        self.assertTrue(timing_fragment("보수는 약정한 시기에 지급하여야 한다."))

    def test_actual_generic_H4_question_and_wrong_premise_held(self):
        timing=observe(make_case(TRANSFER_CASE)["payments"])
        for text in ["대금을 지급하는 당사자의 실제 거래 형태와 별도 지급 합의가 존재하는지 확인해 주세요?",
                     "내부 결재가 지연될 경우 지급이 발생하지 않는다는 점을 명확히 하여야 하는가?",
                     "내부 결재 없이 7일 이내 지급할 기한을 정했나요?"]:
            raw={"contractQuestion":text,"status":"POTENTIAL_RISK_NEEDS_REVIEW","focusCode":"PAYMENT_TRIGGER"}
            self.assertEqual("HELD_FOR_REVIEW",quality(timing,raw)["status"])

    def test_cli_framing_requires_marker_and_exact_object(self):
        self.assertEqual({"a":1},parse_completion(b'{"a":1} [end of text]'))
        for raw in (b'{"a":1}', b'{"a":1} partial [end of text]', b'{"a":1,"a":2} [end of text]'):
            with self.assertRaises((kb.Blocked,ValueError)): parse_completion(raw)

    def test_changed_contract_and_concurrent_work_do_not_reuse_results(self):
        from types import SimpleNamespace
        jobs=PaymentJobs(None)
        release=threading.Event()
        def pending(*args):
            release.wait(5)
            return {"status":"HELD","question":None,"applicationCheck":None,"citations":[]}
        jobs.run=pending
        idx=SimpleNamespace(snapshot=BASELINE,as_of="2026-12-21")
        basis=make_case(SECOND_CASE)
        try:
            self.assertEqual("RUNNING",jobs.read(basis,idx,True)["status"])
            self.assertEqual("RUNNING",jobs.read(basis,idx,True)["status"])
            self.assertEqual(1,len(jobs.jobs))
            for field in ("actorRole","guard"):
                other=deepcopy(basis)
                if field=="actorRole": other[field]="DEVELOPER"
                else: other[field]["rowVersion"]+=1
                with self.assertRaisesRegex(wire.TransportError,"REVIEW_EXPIRED_OR_CHANGED"): jobs.read(other,idx,False)
                with self.assertRaisesRegex(wire.TransportError,"LOCAL_REVIEW_BUSY"): jobs.read(other,idx,True)
            release.set()
            jobs.running.result(timeout=2)
            self.assertIsNone(jobs.read(basis,idx,False)["question"])
            key=next(iter(jobs.jobs))
            jobs.expire(key,jobs.running)
            with self.assertRaises(wire.TransportError): jobs.read(basis,idx,False)
        finally:
            release.set()
            jobs.close()

    def test_unsaved_payment_and_model_failure_do_not_supply_results(self):
        from types import SimpleNamespace
        jobs=PaymentJobs(lambda: (_ for _ in ()).throw(kb.Blocked("MODEL_ERROR")))
        idx=SimpleNamespace(snapshot=BASELINE,as_of="2026-12-21")
        try:
            with self.assertRaisesRegex(wire.TransportError,"SAVED_PAYMENT_REQUIRED"):
                jobs.read(make_case("application-incomplete"),idx,True)
            with self.assertRaisesRegex(wire.TransportError,"LOCAL_PAYMENT_REVIEW_FAILED"):
                b=make_case(SECOND_CASE)
                jobs.read(b,idx,True)
                if jobs.running: jobs.running.exception(timeout=2)
                jobs.read(b,idx,False)
        finally: jobs.close()
