"""Offline RAG benchmark for the prepared synthetic data. No credentials required."""
from pathlib import Path
from collections import Counter
import json
import math
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parent / "data"


def records(file):
    return [json.loads(line) for line in (ROOT / file).read_text(encoding="utf-8").splitlines()]


def features(text):
    words = re.findall(r"[a-z0-9가-힣]+", unicodedata.normalize("NFKC", text).casefold())
    return Counter((1, token) for token in words) + Counter(
        (2, word[i:i+2]) for word in words for i in range(len(word)-1)
    )


def retrieve(corpus, project_id, version, query, selected_requirements=(), *, limit=3, method="lexical"):
    """Caller supplies project and version from authorized Java DB state."""
    docs = [d for d in corpus if d["project_id"] == project_id and d["version"] == version]
    forced = [d for d in docs if d["scope"] == "excluded" or
              set(d["related_requirement_ids"]).intersection(selected_requirements)]
    distribution = Counter()
    doc_terms = [(doc, features(doc["text"])) for doc in docs]
    avg_length = sum(given.total() for _, given in doc_terms) / max(1, len(docs))
    for _, given in doc_terms:
        distribution.update(given.keys())
    ask = features(query)
    scores = []
    for doc, given in doc_terms:
        if doc in forced:
            continue
        overlap = ask.keys() & given.keys()
        if method == "bm25":
            length_norm = 1.2 * (0.25 + 0.75 * given.total() / max(1, avg_length))
            value = sum((2 if k[0] == 1 else 1) *
                        math.log1p((len(docs) - distribution[k] + 0.5) / (distribution[k] + 0.5)) *
                        2.2 * given[k] / (given[k] + length_norm) for k in overlap)
        elif method == "lexical":
            value = sum(min(ask[k], given[k]) * math.log1p(len(docs) / distribution[k])
                        * (2 if k[0] == 1 else 1) for k in overlap)
        else:
            raise ValueError("unknown retrieval method")
        if value:
            scores.append((-value, doc["id"], doc))
    return forced + [r[2] for r in sorted(scores)[:limit]]


def evaluate(corpus, groups, limit):
    result = {}
    for name, group in groups:
        positive = 0
        matched = 0
        no_evidence_expected = 0
        unexpected_scope = 0
        for row in group:
            requested = row["expected"]["evidence_ids"]
            result_rows = retrieve(corpus, row["project_id"], row["version"], row["input"], limit=limit)
            ids = {d["id"] for d in result_rows}
            unexpected_scope += sum(d["project_id"] != row["project_id"] or d["version"] != row["version"]
                                    for d in result_rows)
            if requested:
                positive += 1
                matched += set(requested) <= ids
            else:
                no_evidence_expected += 1
        result[name] = dict(cases=len(group), positive_cases=positive,
                            required_evidence_all_matched=matched,
                            no_evidence_expected_cases=no_evidence_expected,
                            out_of_scope_results=unexpected_scope)
    return result


def main():
    corpus = records("corpus/synthetic.jsonl")
    groups = [(n, records(f"evaluation/{n}.jsonl")) for n in ("development", "final", "versioned")]
    _, dev = groups[0]
    attempts = [(n, evaluate(corpus, [("development", dev)], n)["development"])
                for n in (1, 2, 3, 4)]
    selected = max(attempts, key=lambda x: (x[1]["required_evidence_all_matched"], -x[0]))[0]
    result = evaluate(corpus, groups, selected)
    assert all(x["out_of_scope_results"] == 0 for x in result.values())
    assert len({d["id"] for d in corpus}) == len(corpus)
    assert len(groups[0][1]) == 20 and len(groups[1][1]) == 40
    dev_families = {r["project_id"] for r in groups[0][1]}
    final_families = {r["project_id"] for r in groups[1][1]}
    assert not dev_families & final_families
    assert not {r["input"] for r in groups[0][1]} & {r["input"] for r in groups[1][1]}
    assert not retrieve(corpus, "absent-project", "V1", "관리자")
    assert not retrieve(corpus, "SYN-R2-BOOK", "V3", "결제")
    marker = retrieve(corpus, "SYN-R2-BOOK", "V2", "", ["REQ-02"], limit=0)
    assert {d["id"] for d in marker} == {"V2-E2", "V2-E3"}
    matching = records("evaluation/matching.jsonl")
    for row in matching:
        expected = row["expected"]["candidate_ids_before_rank"]
        posting = row["posting"]
        eligible = [c["id"] for c in row["candidates"]
                    if c["active"] and c["opt_in"] and c["available"] and c["profile_valid"]
                    and c["domain_related"] and not c["already_applied"]
                    and c["id"] != posting["owner_profile_id"]]
        assert eligible == expected
        assert set(row["expected"]["reference_relevant_ids"]) <= set(eligible)
    corpus_ids = {x["id"]: x for x in corpus}
    for _, group in groups:
        for row in group:
            for eid in row["expected"]["evidence_ids"]:
                assert (corpus_ids[eid]["project_id"], corpus_ids[eid]["version"]) == (
                    row["project_id"], row["version"])
    missed = []
    for row in groups[1][1]:
        found = {d["id"] for d in retrieve(corpus, row["project_id"], row["version"],
                                          row["input"], limit=selected)}
        missing = sorted(set(row["expected"]["evidence_ids"]) - found)
        if missing:
            missed.append({"evaluation_id": row["id"], "missing_evidence_ids": missing})
    full_context = {}
    for name, group in groups:
        with_evidence = [row for row in group if row["expected"]["evidence_ids"]]
        complete = 0
        for row in with_evidence:
            scoped = {d["id"] for d in corpus if d["project_id"] == row["project_id"]
                      and d["version"] == row["version"]}
            complete += set(row["expected"]["evidence_ids"]) <= scoped
        full_context[name] = {"positive_cases": len(with_evidence), "all_evidence_in_context": complete}
    return {"status":"passed_structure_and_scope", "ranker":"local Korean word and character bigram search",
            "selection":"selected search limit from development only", "selected_search_limit":selected,
            "always_include":"authorized excluded or selected requirements",
            "development_tuning":attempts,"results":result,"corpus_records":len(corpus),
            "matching_eligibility_fixtures_validated":len(matching),"final_retrieval_misses":missed,
            "short_contract_full_context_reference":full_context,
            "not_run":["LLM classification","generation","production authorization","semantic leakage review","peer review"]}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(main(), ensure_ascii=False, indent=2))
