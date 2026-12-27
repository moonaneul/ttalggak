"""Explicit synthetic-only local Qwen trial. No live contract input or external API."""
from __future__ import annotations

import argparse
from hashlib import sha256
import os
from pathlib import Path

import legal_kb as kb
from legal_review_basis import TOPICS
from legal_search import LegalSearch, load_snapshot
from local_contract_model import LocalContractModel
from local_contract_pipeline import analyze
from draft_protocol_v3 import VERSION as DRAFT_PROTOCOL
from hybrid_contract_pipeline import analyze_hybrid, VERSION as HYBRID_V1_PROTOCOL
from hybrid_review_v2 import analyze_v2, VERSION as HYBRID_V2_PROTOCOL
from hybrid_review_v3 import analyze_v3, VERSION as HYBRID_V3_PROTOCOL
from hybrid_review_v4 import analyze_v4, VERSION as HYBRID_V4_PROTOCOL
from payment_timing import analyze_v5, VERSION as HYBRID_PROTOCOL
from local_trial_cases import CASES, make_case, purpose


def hash_file(path):
    with path.open("rb") as stream:
        digest = sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""): digest.update(chunk)
    return digest.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirmed-synthetic-local", action="store_true")
    p.add_argument("--confirmed-team-artifact-and-independent-server", action="store_true")
    p.add_argument("--model-file", required=True, type=Path)
    p.add_argument("--expected-model-sha", required=True)
    p.add_argument("--alias", required=True)
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--case", choices=CASES, default="application-saved")
    p.add_argument("--topic", choices=tuple(TOPICS) + ("ALL",), default="PAYMENT")
    p.add_argument("--workflow", choices=("direct-draft", "hybrid-v1", "hybrid-v2", "hybrid-v3", "hybrid-v4", "hybrid-source-bound"), default="hybrid-source-bound")
    p.add_argument("--test-stage", choices=("full", "review-legal", "legal-only"), default="full")
    p.add_argument("--out", required=True, type=Path, help="New directory under ignored data/ in this module")
    args = p.parse_args()
    model = None; report = {}
    try:
        kb.need(args.confirmed_synthetic_local and args.confirmed_team_artifact_and_independent_server, "LOCAL_MODEL_APPROVAL_REQUIRED")
        kb.need(args.test_stage == "full" or args.workflow in ("hybrid-source-bound", "hybrid-v3", "hybrid-v4"), "TARGETED_MODE_REQUIRES_CURRENT_HYBRID")
        out = args.out.resolve(); data = (kb.HERE / "data").resolve()
        kb.need(out.is_relative_to(data) and out != data and not out.exists(), "NEW_PRIVATE_DATA_RUN_DIRECTORY_REQUIRED")
        model = LocalContractModel(args.port, args.alias, os.environ.get("CONTRACT_AI_LOCAL_MODEL_TOKEN", ""), args.expected_model_sha,
                                   timeout=180, capture_synthetic=True)
        kb.need(args.model_file.is_file() and args.model_file.suffix.lower() == ".gguf", "TEAM_GGUF_MODEL_FILE_REQUIRED")
        kb.need(hash_file(args.model_file) == args.expected_model_sha, "MODEL_ARTIFACT_SHA_MISMATCH")
        snapshot, as_of, articles, _ = load_snapshot(data / "snapshot-db.hex", data / "initial-20261221", kb.HERE / "source_plan.json")
        index = LegalSearch(snapshot, as_of, articles)
        out.mkdir(parents=True, exist_ok=False)
        report = {"scope": "SYNTHETIC_DEVELOPMENT_ONLY", "case": args.case, "topic": args.topic, "modelAlias": args.alias,
                  "workflow": args.workflow, "testStage": args.test_stage, "casePurpose": purpose(args.case),
                  "protocolVersion": {"hybrid-source-bound":HYBRID_PROTOCOL, "hybrid-v4":HYBRID_V4_PROTOCOL, "hybrid-v3":HYBRID_V3_PROTOCOL, "hybrid-v2":HYBRID_V2_PROTOCOL, "hybrid-v1":HYBRID_V1_PROTOCOL, "direct-draft":DRAFT_PROTOCOL}[args.workflow],
                  "artifactSha256": args.expected_model_sha, "serverWeightsAttestation": "USER_CONFIRMED_NOT_INDEPENDENTLY_ATTESTED",
                  "snapshotSha256": snapshot, "externalApiCalls": 0, "externalApiCostUsd": 0, "allowCommit": False, "stageCheckpoints": {}}
        def checkpoint(stage, data):
            report["stageCheckpoints"][stage] = data
            temp = out / "report.partial.tmp"
            temp.write_bytes(kb.canonical({**report, "status": "RUNNING_NOT_ACCEPTED", "inferenceAttempts": model.attempts}))
            temp.replace(out / "report.partial.json")
        try:
            model.preflight()
            basis = make_case(args.case)
            report["syntheticBasisDigest"] = kb.content_hash(basis)
            topic = None if args.topic == "ALL" else args.topic
            if args.workflow in ("hybrid-source-bound", "hybrid-v3", "hybrid-v4"):
                current_handler = {"hybrid-source-bound":analyze_v5, "hybrid-v4":analyze_v4, "hybrid-v3":analyze_v3}[args.workflow]
                report["result"] = current_handler(basis, index, model, single_topic=topic, targeted=args.test_stage != "full", legal_only=args.test_stage == "legal-only", checkpoint=checkpoint)
            elif args.workflow == "hybrid-v2":
                report["result"] = analyze_v2(basis, index, model, single_topic=topic, checkpoint=checkpoint)
            else:
                handler = analyze_hybrid if args.workflow == "hybrid-v1" else analyze
                report["result"] = handler(basis, index, model, single_topic=topic)
            report["status"] = report["result"]["status"]
        except kb.Blocked as exc:
            report.update(status="BLOCKED_MODEL_TRIAL", error=str(exc))
        finally:
            report["inferenceAttempts"] = model.attempts
            (out / "report.json").write_bytes(kb.canonical(report))
        print(f"{report['status']}: attempts={len(model.attempts)}; report={out / 'report.json'}")
        return 0 if report["status"] in ("PARTIAL_SYNTHETIC_TRIAL_REVIEW_REQUIRED", "STRUCTURE_CHECKED_EXPERT_REVIEW_REQUIRED",
                                        "HYBRID_PARTIAL_REVIEW_REQUIRED", "HYBRID_FULL_REVIEW_REQUIRED", "HYBRID_TARGETED_REVIEW_REQUIRED",
                                        "HYBRID_LEGAL_ONLY_REVIEW_REQUIRED") else 1
    except (kb.Blocked, OSError) as exc:
        print("BLOCKED_MODEL_CONFIGURATION: " + (str(exc) if isinstance(exc, kb.Blocked) else "REQUIRED_LOCAL_FILE_UNAVAILABLE"))
        return 1


if __name__ == "__main__": raise SystemExit(main())
