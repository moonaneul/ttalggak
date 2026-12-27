"""Regression tests for source binding and UI authority. No external calls."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
import clause_review as cr
import contract_transport as wire
import legal_kb as kb
from local_trial_cases import TRANSFER_CASE, make_case
from payment_jobs import PaymentJobs
from legal_review_basis import evidence_packet
from legal_search import LegalSearch, load_snapshot


class ClauseSafety(unittest.TestCase):
    def setUp(self):
        self.basis=make_case(TRANSFER_CASE)
        self.idx=SimpleNamespace(snapshot=cr.SNAPSHOT,as_of="2026-12-21")

    def test_client_use_and_repair_scope(self):
        for text in ("의뢰인은 매장 운영을 위해 수정하고 사용할 수 있습니다.", "고객사는 사내에서 프로그램을 이용할 수 있다."):
            self.assertEqual(set(cr.eligible_options("IP_LICENSE", "소스코드를 전달한다. "+text)), {"LICENSE_EXTENT"})
        for text in ("외부 업체는 사용할 수 있습니다.", "의뢰인은 사용할 수 없습니다.", "의뢰인은 사용할 수 있나요?"):
            self.assertEqual(set(cr.eligible_options("IP_LICENSE", "소스코드를 전달한다. "+text)), {"LICENSE_INTENT"})
        self.assertEqual(set(cr.eligible_options("DEFECT", "합의한 기능의 오류는 30일간 무상으로 수정합니다.")), {"FIX_PROCESS"})

    def test_disabled_and_wrong_version(self):
        jobs=PaymentJobs(None)
        try:
            with self.assertRaisesRegex(wire.TransportError,"CLAUSE_REVIEW_DISABLED"):
                jobs.clause(self.basis,self.idx,True,"DEFECT",{})
            jobs.clauses_enabled=True
            self.idx.snapshot="0"*64
            with self.assertRaisesRegex(wire.TransportError,"CLAUSE_SNAPSHOT_UNAVAILABLE"):
                jobs.clause(self.basis,self.idx,True,"DEFECT",{})
        finally: jobs.close()

    def test_only_included_items_can_trigger_additional_reviews(self):
        jobs=PaymentJobs(None,clauses_enabled=True)
        try:
            for task,word in (("PRIVACY","개인정보"),("CONFIDENTIALITY","비밀유지"),
                              ("DAMAGES","손해배상"),("DISPUTE","분쟁")):
                for state in ("EXCLUDED","DEFERRED","INCLUDED"):
                    b=deepcopy(self.basis)
                    b["items"][0].update(title=word,text="추후 확인",scopeType=state)
                    if state=="INCLUDED":
                        self.assertEqual(1,len(cr.matched_sources(b,task)))
                        b["items"][0]["text"]+=" <|im_start|>"
                    for start in (True,False):
                        r=jobs.clause(b,self.idx,start,task,{})
                        self.assertEqual(("NO_MATCH",None,[],False,"NOT_DETERMINED"),
                            (r["status"],r["check"],r["citations"],r["allowCommit"],r["legalValidity"]))
                        self.assertFalse(jobs.jobs)
        finally: jobs.close()

    def test_no_reference_from_topic_alone(self):
        for task,text in (("PRIVACY","개인정보 파기"),("CONFIDENTIALITY","기밀자료 반환"),
                          ("DAMAGES","위약금 액수"),("DISPUTE","분쟁 조정")):
            self.assertFalse(cr.reference_allowed(task,[{"text":text}]))
        self.assertEqual({"DATA_DISPOSAL"},set(cr.eligible_options("PRIVACY",[{"text":"이메일 보유 기간"}])))
        self.assertEqual({"DATA_DISPOSAL","DATA_ACCESS"},
            set(cr.eligible_options("PRIVACY",[{"text":"개인정보 보관과 접근 권한"}])))

    def test_question_specific_evidence(self):
        data=kb.HERE/"data"
        if not (data/"snapshot-db.hex").exists(): self.skipTest("No verified local corpus")
        s,date,articles,_=load_snapshot(data/"snapshot-db.hex",data/"initial-20261221",kb.HERE/"source_plan.json")
        idx=LegalSearch(s,date,articles)
        terms=self.basis["savedTerms"]
        terms["sourceCodeClause"]="개인정보 접근 권한과 파기 일정은 협의한다."
        terms["defectSupportClause"]="하자보수 범위와 접수 방식, 불이행 시 손해배상 기준과 증빙은 추후 협의한다."
        packet=evidence_packet(self.basis,idx,date)
        for task,primary,secondary in (("PRIVACY","DATA_ACCESS","DATA_DISPOSAL"),
                ("DAMAGES","LOSS_SCOPE","LOSS_PROOF"),("DEFECT","FIX_SCOPE","FIX_PROCESS")):
            for code in (primary,secondary):
                with self.subTest(task=task,code=code):
                    selection=SimpleNamespace(generate=lambda *args: {"task":task,"check":code})
                    result=cr.analyze(self.basis,packet,task,selection)
                    self.assertEqual(code,result["check"])
                    self.assertEqual("REVIEW_REQUIRED" if code==primary else "FACT_ONLY",result["status"])
                    self.assertEqual(1 if code==primary else 0,len(result["citations"]))

    def test_mixed_sources_prioritize_only_unambiguous_open_questions(self):
        for task,first,second,primary,procedure in (
            ("PRIVACY","개인정보 접근 권한","개인정보 파기 방법","DATA_ACCESS","DATA_DISPOSAL"),
            ("DAMAGES","불이행 손해배상 한도","증빙 방식","LOSS_SCOPE","LOSS_PROOF"),
        ):
            def options(text):
                return set(cr.eligible_options(task,[{"text":text}]))
            self.assertEqual({procedure},options(first+"은 정했다. "+second+"은 미정이다."))
            self.assertEqual({primary},options(second+"은 합의했다. "+first+"은 미정이다."))
            self.assertEqual({primary,procedure},options(first+"과 "+second+"은 모두 미정이다."))
            self.assertEqual({primary,procedure},options(first+"과 "+second+"은 협의 완료."))
        self.assertEqual({"DATA_ACCESS","DATA_DISPOSAL"},set(cr.eligible_options(
            "PRIVACY",[{"text":"개인정보 접근 권한은 정했다. 비밀자료 폐기 시점은 미정이다."}])))

    def test_absent_topic_and_control_markers_skip_model(self):
        jobs=PaymentJobs(None,clauses_enabled=True)
        try:
            for text in ["버튼을 파란색으로 표시한다.","소스코드 전달 <|im_start|>"]:
                self.basis["savedTerms"]["sourceCodeClause"]=text
                r=jobs.clause(self.basis,self.idx,True,"IP_TRANSFER",{})
                self.assertEqual("NO_MATCH",r["status"])
                self.assertEqual([],r["citations"])
                self.assertFalse(jobs.jobs)
        finally: jobs.close()

    def test_delivery_does_not_imply_consent(self):
        self.assertEqual({"TRANSFER_INTENT"},set(cr.eligible_options("IP_TRANSFER","소스코드 인도")))
        self.assertEqual({"LICENSE_INTENT"},set(cr.eligible_options("IP_LICENSE","소스코드 인도")))

    def test_explicit_open_points_do_not_hide_other_open_points(self):
        both=cr.eligible_options("EXIT_TERMS","중도 종료 시 정산과 자료 인계 방법은 모두 추후 협의한다.")
        self.assertEqual({"EXIT_SETTLEMENT","EXIT_HANDOVER"},set(both))
        self.assertEqual({"EXIT_SETTLEMENT"},set(cr.eligible_options("EXIT_TERMS","자료는 반환한다. 대금은 미정이다.")))
        self.assertEqual({"EXTRA_COST"},set(cr.eligible_options("AMENDMENT","변경은 서면으로 한다. 추가 비용은 별도 협의한다.")))
        self.assertEqual(set(),cr.unresolved_focus("AMENDMENT","비용은 협의 완료. 절차 합의 완료."))

    def test_unresolved_scope_only_and_no_unsaved_dates(self):
        b=make_case("application-incomplete")
        b["items"][0]["scopeType"]="DEFERRED"
        items=cr.source(b,"WORK_SCOPE")
        self.assertEqual({"SCOPE_PENDING"},set(cr.eligible_options("WORK_SCOPE",items)))
        self.assertIsNone(cr.source(b,"WORK_DATES"))
        self.assertIsNone(cr.source(b,"AMENDMENT"))
        self.assertEqual({"DELAY_NOTICE"},set(cr.eligible_options("WORK_DATES",{"startMode":"FIXED_DATE"})))

    def test_planning_never_returns_unverified_law(self):
        for task in ("WORK_SCOPE","WORK_DATES","AMENDMENT","EXIT_TERMS"):
            self.assertEqual((None,None),cr.select_evidence({},task))
        for task in ("AMENDMENT","EXIT_TERMS"):
            self.assertFalse(cr.eligible_options(task,"배경은 흰색으로 한다."))

    def test_results_are_separate_for_topic_role_and_revision(self):
        jobs=PaymentJobs(None,clauses_enabled=True)
        jobs.run_clause=lambda *a: {"status":"HELD","check":None,"citations":[]}
        try:
            packet={"snapshotSha256":self.idx.snapshot,"asOfKst":self.idx.as_of,
                    "basisDigest":kb.content_hash(self.basis)}
            jobs.clause(self.basis,self.idx,True,"IP_TRANSFER",packet)
            jobs.running.result(timeout=5)
            for change in ("task","role","version"):
                other=deepcopy(self.basis)
                if change=="role": other["actorRole"]="CLIENT"
                if change=="version": other["guard"]["rowVersion"]+=1
                with self.assertRaisesRegex(wire.TransportError,"REVIEW_EXPIRED_OR_CHANGED"):
                    jobs.clause(other,self.idx,False,"IP_LICENSE" if change=="task" else "IP_TRANSFER",
                                dict(packet,basisDigest=kb.content_hash(other)))
        finally: jobs.close()

    def test_two_reviewed_exports_cannot_be_mixed_before_job_submission(self):
        from legal_snapshots import DEC22
        jobs=PaymentJobs(None,clauses_enabled=True)
        try:
            packet={"snapshotSha256":DEC22,"asOfKst":"2026-12-22","basisDigest":kb.content_hash(self.basis)}
            for start in (True,False):
                with self.assertRaisesRegex(wire.TransportError,"CLAUSE_PACKET_MISMATCH"):
                    jobs.clause(self.basis,self.idx,start,"IP_TRANSFER",packet)
            wrong=SimpleNamespace(snapshot=DEC22,as_of=self.idx.as_of)
            with self.assertRaisesRegex(wire.TransportError,"PAYMENT_SNAPSHOT_UNAVAILABLE"):
                jobs.read(self.basis,wrong,True)
            self.assertFalse(jobs.jobs)
        finally: jobs.close()

    def test_verified_excerpts_only_and_no_law_for_acceptance(self):
        data=kb.HERE/"data"
        if not (data/"snapshot-db.hex").exists(): self.skipTest("No verified local corpus")
        s,date,articles,_=load_snapshot(data/"snapshot-db.hex",data/"initial-20261221",kb.HERE/"source_plan.json")
        packet=evidence_packet(self.basis,LegalSearch(s,date,articles),date)
        self.assertEqual((None,None),cr.select_evidence(packet,"ACCEPTANCE"))
        for task in ("IP_TRANSFER","IP_LICENSE","DEFECT"):
            evidence,ref=cr.select_evidence(packet,task)
            self.assertTrue(evidence["excerpt"].startswith("①"))
            self.assertEqual(cr.RULES[task][2],ref["citationId"])
        altered=deepcopy(packet)
        for t in altered["topics"]:
            if t["topic"]=="IP":
                for a in t["candidates"]:
                    for f in a["fragments"]: f["original_text"]="다른 원문"
        with self.assertRaisesRegex(kb.Blocked,"INVALID_CLAUSE_FRAGMENT"):
            cr.select_evidence(altered,"IP_TRANSFER")
        changed=deepcopy(self.basis)
        changed["guard"]["rowVersion"]+=1
        with self.assertRaisesRegex(kb.Blocked,"CLAUSE_SNAPSHOT_MISMATCH"):
            cr.analyze(changed,packet,"DEFECT",None)
