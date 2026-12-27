"""Development only. Run source-limited Qwen trials against the verified local corpus."""
from copy import deepcopy
import argparse
import re
import secrets
import subprocess
import time

import hybrid_review_v2 as v2
import hybrid_review_v4 as v4
import legal_kb as kb
from legal_search import LegalSearch, load_snapshot
from local_trial_cases import TRANSFER_CASE, make_case
from run_offline_trial import OfflineTrial, rt

SNAPSHOT = "4057fae47e7a4103bad6c78f79588c403856970c4cfc6d029939e8ead2a237e4"
VERSION = "topic-trial-dev-2"
# Narrow development retrieval targets, never rules of applicability.
# Field, article/paragraph candidates, expected question cues and limits.
POLICIES = {
    "IP_TRANSFER": ("sourceCodeClause", {"000798:45": ("①",)},
           (r"소스\s*코드|자체\s*작성", r"저작재산권", r"양도|이전"),
           "소스코드 전달과 저작재산권 양도를 구분한다. 양도 여부만 질문한다. 양도를 전제하지 않는다."),
    "IP_LICENSE": ("sourceCodeClause", {"000798:46": ("①","②")},
           (r"소스\s*코드|자체\s*작성", r"이용|사용", r"허락|허용|범위|조건"),
           "소스코드 이용 허락의 범위나 조건만 질문한다. 허락을 전제하지 않는다."),
    "DEFECT": ("defectSupportClause", {"001706:667": ("①",)},
               (r"하자|오류", r"보수|수정", r"범위|기준|대상|어디까지|어떤"),
               "별도 합의 대상으로 남은 오류 수정 범위를 질문한다. 무상이나 기간을 전제하지 않는다."),
    "ACCEPTANCE": ("criteria", {"001590:9": ("①",)},
                   (r"CSV|예약", r"확인|검수|검사", r"목록|일치|기준|방법|절차"),
                   "저장된 검수 방법과 기대 결과에서 확인할 사항을 질문한다. 하도급 거래 여부는 미확인이다."),
}


def topic_for(task):
    return "IP" if task.startswith("IP_") else task


def permitted_paragraph(ref, fragment, targets):
    if not ref or ref["citationId"] not in targets:
        return False
    article = int(ref["citationId"].split(":")[1])
    for label in targets[ref["citationId"]]:
        number = {"①": 1, "②": 2}[label]
        locator = f"A{article:04d}.00/P{number:04d}"
        if ref["locator"] == fragment["locator"] == locator and fragment["text"].lstrip().startswith(label):
            return True
    return False


def restrict(task, payload, lookup, view):
    kb.need(payload["topic"] == topic_for(task), "FOREIGN_TOPIC")
    field, targets, _, _ = POLICIES[task]
    row = view.get(field)
    kb.need(row and row["state"] == "SAVED_DRAFT_VALUE", "TOPIC_FACT_UNRESOLVED")
    fields = payload["basisFields"]
    if field == "criteria":
        value = fields[field]
        fields = {field: value}
    else:
        value = fields["savedTerms"].get(field)
        fields = {"savedTerms": {field: value}}
    kb.need(bool(value), "TOPIC_FACT_EMPTY")
    payload["basisFields"] = fields
    payload["sourceDraftSections"] = {field: row}
    allowed, shown = {}, []
    for article in payload["evidence"]:
        take = False
        for f in article["fragments"]:
            alias = f["referenceId"]
            ref = lookup.get(alias)
            if permitted_paragraph(ref, f, targets):
                allowed[alias] = ref
                take = True
            elif ref:
                f["referenceRole"] = "CONTEXT_ONLY"
        if take:
            shown.append(article)
    kb.need(bool(allowed), "NO_MATCHING_TOPIC_EVIDENCE")
    payload["evidence"] = shown
    payload["coverage"].update(modelArticles=len(shown), eligibleFragments=len(allowed))
    return allowed, payload["sourceDraftSections"]


class TopicAdapter(v4.LegalAdapter):
    def __init__(self, task):
        self.task = task

    def prepare(self, payload, lookup, view):
        return restrict(self.task, payload, lookup, view)

    def extra_payload(self, topic, view):
        return {**v4.extra_payload(topic, view), "questionTask": POLICIES[self.task][3],
                "applicabilityCheckOptions": list(v4.check_options(topic)),
                "scope": "원문의 구체적인 표현을 포함해 물어본다. 해당 분야의 사실 확인 코드를 선택한다. 원문에 없는 조건이나 수치를 만들지 않는다. CONTEXT_ONLY는 인용하지 않는다."}


def assess(task, raw, finding):
    topic = topic_for(task)
    issues = []
    q = raw["contractQuestion"]
    if raw["status"] == "INSUFFICIENT_EVIDENCE":
        issues.append("INSUFFICIENT_EVIDENCE")
    if not all(re.search(p, q, re.I) for p in POLICIES[task][2]) or q in v4.check_options(topic).values():
        issues.append("QUESTION_NOT_SPECIFIC")
    if re.search(r"\d|무상|유상|의무|반드시|자동으로|무효|위법|귀속된|양도된|양도하였|보장|해야\s*(?:하|합)|이내에|원사업자|수급사업자", q):
        issues.append("POSSIBLE_UNSUPPORTED_PREMISE")
    if raw["applicabilityCheckCode"] not in v4.TOPIC_CHECKS[topic]:
        issues.append("GENERIC_CHECK")
    if topic == "ACCEPTANCE":
        issues.append("SUBCONTRACT_RELATION_UNVERIFIED")
    if topic == "IP":
        cited = {c["citationId"] for c in finding["citations"]}
        if (cited != set(POLICIES[task][1]) or
                re.search("양도|이전|귀속", q) and "000798:45" not in cited or
                re.search("사용|이용|허락", q) and "000798:46" not in cited):
            issues.append("QUESTION_AND_REFERENCE_MISMATCH")
    return {"state": "HELD" if issues else "REVIEW_REQUIRED", "issues": issues,
            "allowCommit": False, "legalValidity": "NOT_DETERMINED"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--topics", nargs="+", choices=POLICIES, default=list(POLICIES))
    args = parser.parse_args()
    kb.need(len(set(args.topics)) == len(args.topics), "DUPLICATE_TOPIC")
    rt.hardware_gate()
    data = kb.HERE / "data"
    snap, date, articles, _ = load_snapshot(data/"snapshot-db.hex", data/"initial-20261221", kb.HERE/"source_plan.json")
    kb.need(snap == SNAPSHOT, "UNREVIEWED_SNAPSHOT")
    index = LegalSearch(snap, date, articles)
    basis = make_case(TRANSFER_CASE)
    run = data / ("topic-dev-" + time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3))
    run.mkdir()
    print(run, flush=True)
    model = OfflineTrial(run)
    report = {"scope":"SYNTHETIC_DEVELOPMENT_ONLY", "case":TRANSFER_CASE, "protocolVersion":VERSION,
              "snapshotSha256":snap, "basisDigest":kb.content_hash(basis), "modelSha256":rt.MODEL_SHA,
              "policySha256":kb.content_hash(POLICIES), "externalApiCalls":0, "allowCommit":False,
              "attempts":model.attempts, "topics":{}, "requested":args.topics}
    for task in args.topics:
        topic = topic_for(task)
        result = report["topics"][task] = {"state":"STARTED", "stages":{}}
        def save(key, detail):
            result["stages"][key] = deepcopy(detail)
            (run/"partial.json").write_bytes(kb.canonical(report))
        try:
            r = v2.analyze_v2(basis, index, model, single_topic=topic, targeted=True,
                              legal_only=True, checkpoint=save, legal_adapter=TopicAdapter(task),
                              protocol_version=VERSION)
            kb.need(r["reviewedTopicCount"] == 1 and not r["legalGuard"]["issues"], "LEGAL_BINDING")
            finding = r["legalReview"]["findings"][0]
            result.update(assess(task, r["legalReviewRaw"][0], finding), finding=finding)
        except kb.Blocked as exc:
            result.update(state="BLOCKED", issues=[str(exc)])
        except (ValueError, subprocess.TimeoutExpired, OSError) as exc:
            result.update(state="BLOCKED", issues=[type(exc).__name__])
        finally:
            (run/"report.json").write_bytes(kb.canonical(report))
        print(task, result["state"], result.get("issues"), flush=True)
        if result["state"] == "BLOCKED":
            return 1
    return int(any(r["state"] == "HELD" for r in report["topics"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
