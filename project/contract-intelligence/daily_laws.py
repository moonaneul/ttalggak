"""Daily operator job and read-only hot reload for the local contract service."""
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time
from contextlib import contextmanager

import legal_kb as kb
import legal_snapshots as pins
from legal_search import LegalSearch, load_snapshot
import refresh_laws as refresh
import verify_law_refresh as verify

ROOT = refresh.DATA / "daily"
ACTIVE = ROOT / "active.json"
STATUS = ROOT / "status.json"
ANCHOR = "2026-12-23"


def atomic(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(kb.canonical(value))
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)


@contextmanager
def exclusive():
    # An OS lock is released even if the PC is shut down during verification.
    import msvcrt
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / "refresh.lock").open("a+b") as lock:
        deadline = time.monotonic() + 240
        while True:
            try:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                kb.need(time.monotonic() < deadline, "REFRESH_BUSY")
                time.sleep(1)
        yield


def proof_for(folder):
    plan = json.loads((folder / "source_plan.json").read_bytes())
    batch = json.loads((folder / "bodies/batch.json").read_bytes())
    current = [{"key": list(kb.version_key(v["source"])), "content_sha256": v["content_sha256"]}
               for v in batch["versions"]]
    del plan["as_of_kst"]
    return {"plan": plan, "current": current}


def expected(proof, day):
    # Verify the metadata against the independently reviewed snapshot. Never use
    # this calculation as proof of collection; verify_sources checks all 24 calls.
    plan = dict(proof["plan"], as_of_kst=day)
    return kb.content_hash({"as_of_kst": day, "current": proof["current"],
                            "plan_sha256": kb.content_hash(plan)})


def manifest(out):
    folder = out.parent
    report = json.loads((out / "verification.json").read_bytes())
    return {"status": "VERIFIED", "asOfKst": report["asOfKst"], "snapshot": report["snapshot"],
            "proof": proof_for(folder), "folder": folder.name, "verification": out.name,
            "batch": kb.digest((folder / "bodies/batch.json").read_bytes()),
            "report": kb.digest((out / "verification.json").read_bytes()),
            "export": kb.digest((out / "snapshot-db.hex").read_bytes())}


def checked_index(record, day):
    kb.need(day == refresh.today() == record["asOfKst"] and day >= ANCHOR
            and record["status"] == "VERIFIED", "NOT_VERIFIED_TODAY")
    kb.need(re.fullmatch("law-refresh-" + day + r"-[a-z0-9_]+", record["folder"])
            and re.fullmatch(r"verification-[a-z0-9_]+", record["verification"]), "BAD_VERIFICATION_PATH")
    folder = refresh.DATA / record["folder"]
    out = folder / record["verification"]
    kb.need(out.resolve() == out and manifest(out) == record, "DAILY_FILES_CHANGED")
    snapshot, collected = verify.verify_sources(folder)
    proof = record["proof"]
    kb.need(collected == day and expected(proof, ANCHOR) == pins.DEC23
            and expected(proof, day) == snapshot == record["snapshot"], "UNREVIEWED_CORPUS")
    report = json.loads((out / "verification.json").read_bytes())
    kb.need(report["status"] == "ISOLATED_DB_AND_CITATIONS_VERIFIED"
            and report["rankingsAndReferencesUnchanged"] is True and report["comparedTo"] == pins.BASELINE
            and report["casesSha256"] == kb.digest((kb.HERE / "retrieval_dev_cases.json").read_bytes())
            and report["counts"]["version"] == 14 and report["counts"]["fragment"] == 14225,
            "DAILY_VERIFICATION_INVALID")
    pin, actual, articles, excluded = load_snapshot(out / "snapshot-db.hex", folder / "bodies",
                                                    folder / "source_plan.json")
    kb.need((actual, pin) == (day, snapshot) and len(articles) == report["articleCount"] == 2500
            and excluded == report["excluded"], "DAILY_EXPORT_INVALID")
    index = LegalSearch(pin, actual, articles)
    kb.need(verify.citations(index) == report["references"], "DAILY_REFERENCES_CHANGED")
    refresh.check_day(day)
    return index


class DailyIndex:
    """Read a single atomic record per request, reload only after publication."""
    def __init__(self):
        self.lock = threading.Lock()
        self.record = self.index = None

    def current(self):
        with self.lock:
            day = refresh.today()
            record = json.loads(ACTIVE.read_bytes())
            kb.need(record["asOfKst"] == day and record["status"] == "VERIFIED", "NOT_VERIFIED_TODAY")
            if record != self.record:
                index = checked_index(record, day)
                kb.need(record == json.loads(ACTIVE.read_bytes()), "DAILY_PUBLICATION_CHANGED")
                pins.register_daily(index.as_of, index.snapshot)
                self.record, self.index = record, index
            return self.index


def status(day, state, **details):
    value = dict(asOfKst=day, status=state, checkedAt=kb.utc_now(), **details)
    atomic(STATUS, value)
    print(state, day, details.get("code", ""), flush=True)
    return value


def update():
    with exclusive():
        day = refresh.today()
        folder = None
        try:
            if ACTIVE.exists():
                record = json.loads(ACTIVE.read_bytes())
                if record["asOfKst"] == day:
                    checked_index(record, day)
                    return status(day, "VERIFIED", snapshot=record["snapshot"], folder=record["folder"])
            if STATUS.exists():
                prior = json.loads(STATUS.read_bytes())
                if prior["asOfKst"] == day and prior["status"] == "REVIEW_REQUIRED":
                    return prior
            status(day, "COLLECTING")
            from law_credential import read_oc
            old = refresh.baseline()
            secret = read_oc()
            kb.need(secret and secret.isprintable() and not any(c.isspace() for c in secret)
                    and not secret.startswith(("glpat-", "sk-", "https://", "http://")), "INVALID_OC")
            folder, report = refresh.acquire(old, secret)
            del secret
            refresh.check_day(day)
            if report["status"] in ("CHANGES_REQUIRE_REVIEW", "QUARANTINED_CONTENT_CONFLICT"):
                changes = [r for r in report["comparison"] if r["state"] not in refresh.EQUIVALENT]
                return status(day, "REVIEW_REQUIRED", folder=folder.name, changes=changes)
            if report["status"] != "SOURCES_MATCH_DB_CHECK_REQUIRED":
                code = report.get("error","ACQUISITION_FAILED")
                if code == "BODY_COLLECTION_STOPPED_SEE_BATCH":
                    code = json.loads((folder/"bodies/batch.json").read_bytes()).get("error_code",code)
                return status(day, "ERROR", folder=folder.name, code=code,
                              stage=report["stage"])
            status(day, "VERIFYING", folder=folder.name)
            os.environ.setdefault("CONTRACT_VERIFY_TMP", tempfile.gettempdir())
            out = verify.verify(folder)
            record = manifest(out)
            index = checked_index(json.loads(kb.canonical(record)), day)
            refresh.check_day(day)
            atomic(ACTIVE, record)
            return status(day, "VERIFIED", snapshot=index.snapshot, folder=folder.name)
        except Exception as exc:
            code = str(exc) if isinstance(exc, kb.Blocked) else type(exc).__name__
            state = "REVIEW_REQUIRED" if code == "ARTICLE_EFFECTIVITY_CHANGED" else "ERROR"
            return status(day, state, code=code, folder=folder.name if folder else None)


def scheduled():
    # A sleeping PC may reconnect after sign-in. Limit automatic retries to
    # transient provider failures; never retry a content or credential failure.
    result = update()
    for delay in (120, 600):
        if result["status"] != "ERROR" or not result["code"].startswith(("NETWORK_", "HTTP_50")):
            break
        time.sleep(delay)
        result = update()
    if result["status"] == "REVIEW_REQUIRED":
        import ctypes
        marker = ROOT / "review-notified.json"
        signature = kb.content_hash(result.get("changes", result.get("code")))
        if not marker.exists() or json.loads(marker.read_bytes()) != signature:
            names = ", ".join(c["name"] for c in result.get("changes", []))
            text = f"법령 변경을 확인해 자동 적용을 보류했습니다. {names}\n변경 내역을 검토해 주세요.\n{STATUS}"
            ctypes.windll.user32.MessageBoxTimeoutW(None, text, "딸깍 · 법령 검토 필요", 0x40, 0, 60000)
            atomic(marker, signature)
    return result


if __name__ == "__main__":
    try:
        result = scheduled()
        raise SystemExit({"VERIFIED": 0, "REVIEW_REQUIRED": 2}.get(result["status"], 1))
    except Exception as exc:
        raise SystemExit("DAILY_REFRESH_FAILED " + type(exc).__name__) from None
