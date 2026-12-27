"""Explicitly reviewed local corpora. Never choose an export by file time."""
import json
from pathlib import Path

import legal_kb as kb
from legal_search import LegalSearch, load_snapshot

BASELINE = "4057fae47e7a4103bad6c78f79588c403856970c4cfc6d029939e8ead2a237e4"
DEC22 = "46dd655e36d6a7d7290077fe81486fb90790a9b3339267032801f976b94cae46"
DEC23 = "e7b33c0665f081e40cb07ff9ede8e5804ee9148add01cd1f233854a68ebb20fa"
# A new day needs its own source and DB review, even for unchanged articles.
REVIEWED = {
    "2026-12-21": (BASELINE, "1132692ca5c15bcf8f3e74eeb3e9a74cce60ab3b34267d023f4db9d10e15792a"),
    "2026-12-22": (DEC22, "a4c09d9f6ef0047a7f771aeca23205822feed9f704cd1d4d3349611863db29d8"),
    "2026-12-23": (DEC23, "acfc2e95479ac4834afcc2c9b26f92444660db9de30acd0fca3809f38f98b908"),
}


# Fresh official acquisition, verified against both pinned indexes, the isolated
# MySQL reimport and the original citations. New capture timestamps change batch IDs.
REACQUIRED = {
    "2026-12-21": "ecf1f66f271f137ea08e57b18cbe6a050fca641e9f998324a7e8391a9f830f17",
    "2026-12-22": "b955855f89874e5163ace500531a337e23d7b6e219b617da4500cab38b5ec407",
    # Reacquired on Dec 23. Verified against the baseline export, rankings and citations.
    "2026-12-23": "3cd0e5e2c84817c24d6b0dc198da9642b80a72d25f5b82de4582995164e77844",
}


def reviewed_batch(day, batch):
    return day in REVIEWED and (batch == REVIEWED[day][1] or batch == REACQUIRED.get(day, "")) and bool(batch)


_daily = None


def register_daily(day, sha):
    """Only called after independent source, export and reference checks."""
    global _daily
    kb.need(day not in REVIEWED or REVIEWED[day][0] == sha, "CONFLICT_WITH_REVIEWED_PIN")
    _daily = (day, sha)


def reviewed(day, sha):
    return isinstance(day, str) and ((day in REVIEWED and REVIEWED[day][0] == sha)
                                     or _daily == (day, sha))


def configured_index(env):
    data = kb.HERE / "data"
    stage = Path(env.get("CONTRACT_AI_STAGE", data / "initial-20261221"))
    exported = Path(env.get("CONTRACT_AI_DB_HEX", data / "snapshot-db.hex"))
    plan = Path(env.get("CONTRACT_AI_SOURCE_PLAN", kb.HERE / "source_plan.json"))
    expected = env.get("CONTRACT_AI_SNAPSHOT_SHA256")
    batch = kb.digest((stage / "batch.json").read_bytes())
    pin, day, articles, _ = load_snapshot(exported, stage, plan)
    kb.need(articles and pin == expected and reviewed(day, pin) and reviewed_batch(day, batch),
            "UNREVIEWED_LEGAL_SNAPSHOT")
    return LegalSearch(pin, day, articles)


def refresh_settings(directory):
    """Build process-local settings only from a completed isolated verification."""
    directory = directory.resolve()
    report = json.loads((directory / "verification.json").read_bytes())
    kb.need(report["status"] == "ISOLATED_DB_AND_CITATIONS_VERIFIED"
            and report["rankingsAndReferencesUnchanged"] is True
            and report["comparedTo"] == BASELINE and report["snapshot"] != BASELINE
            and reviewed(report["asOfKst"], report["snapshot"]), "REFRESH_NOT_VERIFIED")
    return {"CONTRACT_AI_SNAPSHOT_SHA256": report["snapshot"],
            "CONTRACT_AI_SOURCE_PLAN": str(directory.parent / "source_plan.json"),
            "CONTRACT_AI_STAGE": str(directory.parent / "bodies"),
            "CONTRACT_AI_DB_HEX": str(directory / "snapshot-db.hex")}
