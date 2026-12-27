"""One local Qwen payment analysis at a time. No contract persistence."""
from concurrent.futures import ThreadPoolExecutor
from threading import Lock, Timer
from copy import deepcopy
import logging

import legal_kb as kb
from payment_timing import analyze_v5, observe
from legal_snapshots import reviewed


# A rejected question must never expose model text or citations. Infrastructure,
# snapshot and source failures remain errors, distinct from an unusable answer.
_HELD_OUTPUT = frozenset({
    "LEGAL_NOT_A_BOUNDED_QUESTION", "LEGAL_QUESTION_CONTAINS_STATUTE_OR_DEFINITIVE_CLAIM",
    "MISSING_PRIMARY_LEGAL_REFERENCE", "ADDITIONAL_REFERENCE_WITHOUT_PRIMARY",
    "INVALID_OR_FOREIGN_LEGAL_REFERENCE", "MODEL_LEGAL_CITATION_VALIDATION_FAILED:PAYMENT",
    "MODEL_LEGAL_REVIEW_VALIDATION_FAILED", "MODEL_OUTPUT_SCHEMA_MISMATCH",
    "MODEL_OUTPUT_INVALID_JSON", "INVALID_CODED_LEGAL_SCHEMA",
})


def held_payment():
    return {"status":"HELD","question":None,"applicationCheck":None,"citations":[]}


class PaymentJobs:
    def __init__(self, model_factory, *, clauses_enabled=False):
        self.clauses_enabled = clauses_enabled
        self.factory = model_factory
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="contract-payment")
        self.lock = Lock()
        self.jobs = {}
        self.running = None

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)
        with self.lock: self.jobs.clear()

    def expire(self,key,future):
        with self.lock:
            if self.jobs.get(key) is future: self.jobs.pop(key)
            if self.running is future and future.done(): self.running=None

    def run(self,basis,index):
        model = self.factory()
        model.preflight()
        try:
            result = analyze_v5(basis,index,model,single_topic="PAYMENT",targeted=True,legal_only=True)
        except kb.Blocked as exc:
            if str(exc) not in _HELD_OUTPUT:
                raise
            logging.getLogger(__name__).warning("Payment output withheld (%s)", str(exc))
            return held_payment()
        kb.need(not result["legalGuard"]["issues"] and not result["sourceComparison"]["issues"],"REVIEW_GUARD_FAILED")
        if result["paymentQuality"]["issues"]:
            return held_payment()
        focused = result["legalFocusBindings"][0]
        finding = result["legalReview"]["findings"][0]
        return {"status":"REVIEW_REQUIRED","question":focused["contractQuestion"],
                "applicationCheck":focused["applicationQuestion"],"citations":finding["citations"]}

    def read(self,basis,index,start):
        from contract_transport import TransportError
        if not basis["payments"]: raise TransportError(422,"SAVED_PAYMENT_REQUIRED")
        if not reviewed(index.as_of,index.snapshot):
            raise TransportError(503,"PAYMENT_SNAPSHOT_UNAVAILABLE")
        return self._read(basis,index,start,"PAYMENT",None)

    def clause(self,basis,index,start,task,packet,links=None):
        from contract_transport import TransportError
        import clause_review as cr
        if not self.clauses_enabled: raise TransportError(503,"CLAUSE_REVIEW_DISABLED")
        value=cr.source(basis,task)
        if not value and not (task in cr.SIGNALS and value==[]): raise TransportError(422,"CLAUSE_SOURCE_REQUIRED")
        if not reviewed(index.as_of,index.snapshot): raise TransportError(503,"CLAUSE_SNAPSHOT_UNAVAILABLE")
        if not cr.has_options(basis,task):
            return {"topic":task,"basisDigest":kb.content_hash(basis),"snapshotSha256":index.snapshot,
                    "legalValidity":"NOT_DETERMINED","allowCommit":False,"status":"NO_MATCH","check":None,"citations":[]}
        if (packet.get("snapshotSha256") != index.snapshot or packet.get("asOfKst") != index.as_of
                or packet.get("basisDigest") != kb.content_hash(basis)):
            raise TransportError(503,"CLAUSE_PACKET_MISMATCH")
        return self._read(basis,index,start,task,packet,links)

    def run_clause(self,basis,packet,task,links=None):
        import clause_review as cr
        model=self.factory()
        model.preflight()
        return cr.analyze(basis,packet,task,model,links=links)

    def _read(self,basis,index,start,task,packet,links=None):
        from contract_transport import TransportError
        key=(kb.content_hash(basis),index.snapshot,index.as_of,task,kb.content_hash(links))
        with self.lock:
            f=self.jobs.get(key)
            if f is None:
                if not start: raise TransportError(409,"REVIEW_EXPIRED_OR_CHANGED")
                if self.running and not self.running.done(): raise TransportError(429,"LOCAL_REVIEW_BUSY")
                if len(self.jobs)>=16: raise TransportError(429,"LOCAL_REVIEW_BUSY")
                if task=="PAYMENT":
                    f=self.pool.submit(self.run,deepcopy(basis),index)
                else:
                    f=self.pool.submit(self.run_clause,deepcopy(basis),packet,task,deepcopy(links))
                self.running=f
                self.jobs[key]=f
                timer=Timer(360,self.expire,args=(key,f))
                timer.daemon=True
                timer.start()
            if not f.done():
                details={"status":"RUNNING","citations":[]}
                if task=="PAYMENT": details.update(question=None,applicationCheck=None)
                else: details["check"]=None
            else:
                try: details=f.result()
                except Exception as exc:
                    # Stable diagnostic only. Never log request, question, token or traceback.
                    tag = type(exc).__name__
                    logging.getLogger(__name__).warning("Contract review unavailable (%s)", tag)
                    self.jobs.pop(key,None)
                    if self.running is f: self.running=None
                    raise TransportError(503,"LOCAL_"+task+"_REVIEW_FAILED") from None
            result={**details,"topic":task,"basisDigest":key[0],"snapshotSha256":index.snapshot,
                    "legalValidity":"NOT_DETERMINED","allowCommit":False}
            if task=="PAYMENT": result["timing"]=observe(basis["payments"])
            return result
