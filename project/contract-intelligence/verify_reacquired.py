"""Offline checks of one official acquisition across two already reviewed plans."""
import argparse
from datetime import datetime
import json
from pathlib import Path

import legal_kb as kb
from legal_search import snapshot_digest
import legal_snapshots as pins
import verify_law_refresh as verify


def project(folder, source, planfile, count):
    plan, digest = kb.load_plan(planfile)
    versions = source["versions"][:count]
    kb.need(len(versions) == count and [v["source"] for v in versions] == plan["versions"],
            "ACQUISITION_PLAN_MISMATCH")
    data = kb.canonical(dict(source, versions=versions, plan=plan, plan_sha256=digest))
    folder.mkdir(exist_ok=True)
    for name, raw in [(v["file"], (folder.parent / "all" / v["file"]).read_bytes()) for v in versions] + [("batch.json", data)]:
        dest = folder / name
        if not dest.exists():
            with dest.open("xb") as out:
                out.write(raw)
        kb.need(dest.read_bytes() == raw, "EXISTING_PROJECTION_DIFFERS")
    inputs = kb.validate_batch(folder, planfile)
    pin = snapshot_digest(*inputs)
    kb.need(pins.reviewed(plan["as_of_kst"], pin), "SNAPSHOT_NOT_REVIEWED")
    return pin, kb.digest(data)


def check(folder):
    r = json.loads((folder / "receipt.json").read_bytes())
    original = kb.HERE / "source_plan.json"
    source, _, rows = kb.validate_batch(folder / "all", folder / "baseline_plan.json")
    kb.need(source == json.loads(original.read_bytes()) and len(rows) == 14, "SOURCE_PLAN_MISMATCH")
    batch = json.loads((folder / "all/batch.json").read_bytes())
    path = folder / "source_plan.json"
    plan, _ = kb.load_plan(path)
    day = plan["as_of_kst"]
    kb.need(day == r["asOfKst"] and r["listAttempts"] == len(r["lists"]) == 12 and r["bodyAttempts"] == 14
            and [x["row"] for x in r["lists"]] == plan["versions"]
            and [x["rowSha256"] for x in r["lists"]] == plan["source_evidence_sha256"]
            == [kb.content_hash(x) for x in plan["versions"]], "LIST_INTEGRITY")
    times = [datetime.fromisoformat(t) for t in [r["started"]] + [x["utc"] for x in r["lists"]]
             + [x["fetched_at_utc"] for x in batch["versions"]] + [batch["finished_at_utc"]]]
    kb.need(times == sorted(times) and all(t.tzinfo and t.astimezone(kb.KST).date().isoformat() == day
                                          for t in times), "ACQUISITION_DATES")
    prior, first = project(folder/"baseline", batch, original, 14)
    pin, second = project(folder/"bodies", batch, path, 12)
    kb.need(prior == pins.BASELINE and pin == pins.DEC22, "REVIEW_REQUIRED")
    print("Reacquired batch hashes", first, second, flush=True)
    verify.verify_index(folder, pin, day, baseline_stage=folder/"baseline")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    check(parser.parse_args().folder.resolve())
