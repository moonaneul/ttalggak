"""Read-only legal retrieval from a verified MySQL snapshot, without model calls.

Only current versions in the pinned source plan may be searched. Candidates
are not findings of applicable law. The original fragments are never rewritten.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import unicodedata

import legal_kb as kb

FRAGMENT_FIELDS = ("locator", "parent_locator", "node_kind", "article_no", "article_branch",
                   "article_effective_on", "ordinal_in_parent", "official_label", "article_title",
                   "original_text", "fragment_sha256")
MODES = ("word", "bigram", "hybrid", "contract")


def scope_queries(query):
    """Only expand development work scope, not every mention of a range or contract."""
    text = re.sub(r"\s+", "", unicodedata.normalize("NFKC", query))
    if re.search(r"변경|조정|추가비용|기간연장", text) or not re.search(r"개발|구축|소프트웨어|용역|도급", text):
        return ()
    if not re.search(r"(계약|개발|업무|작업|과업|용역)(의|할)?범위|과업내용", text):
        return ()
    queries = ["계약의 목적과 범위 과업내용 계약서"]
    if re.search(r"도급|완성|결과물|산출물", text):
        queries.append("도급 일의 완성 결과 보수 지급 약정")
    return queries


def snapshot_digest(plan, plan_hash, versions):
    current = [{"key": kb.version_key(row), "content_sha256": v["content_sha256"]}
               for row, _, _, v, _, _ in versions if row["scope"] == "CURRENT"]
    return kb.content_hash({"as_of_kst": plan["as_of_kst"], "current": current, "plan_sha256": plan_hash})


def snapshot_query(snapshot):
    """A fixed read-only SQL query. A hex-encoded JSON row avoids locale/TSV loss."""
    kb.need(bool(re.fullmatch(r"[0-9a-f]{64}", snapshot)), "INVALID_SNAPSHOT_SHA")
    return f"""USE ddalkkak_legal;
SELECT HEX(CONVERT(JSON_OBJECT('snapshot_sha256',s.snapshot_sha256,'as_of_kst',CAST(s.as_of_kst AS CHAR),
'law_id',d.provider_document_id,'mst',v.master_seq,'effective_on',CAST(v.effective_on AS CHAR),
'law_name',v.law_name,'version_content_sha256',v.content_sha256,'locator',f.locator,
'parent_locator',f.parent_locator,'node_kind',f.node_kind,'article_no',f.article_no,
'article_branch',f.article_branch,'article_effective_on',CAST(f.article_effective_on AS CHAR),
'ordinal_in_parent',f.ordinal_in_parent,'official_label',f.official_label,'article_title',f.article_title,
'original_text',f.original_text,'fragment_sha256',f.fragment_sha256) USING utf8mb4))
FROM legal_snapshot s JOIN legal_snapshot_version sv ON sv.snapshot_id=s.snapshot_id
JOIN legal_document d ON d.document_id=sv.document_id
JOIN legal_version v ON v.version_id=sv.version_id AND v.document_id=d.document_id
JOIN legal_fragment f ON f.version_id=v.version_id
WHERE s.snapshot_sha256='{snapshot}' AND d.provider='MOLEG_LAW_OPEN_DATA'
ORDER BY d.provider_document_id,f.locator;
"""


@dataclass(frozen=True)
class Article:
    law_id: str
    mst: str
    effective_on: str
    law_name: str
    article_no: int
    article_branch: int
    article_effective_on: str | None
    title: str
    source_url: str
    raw_sha256: str
    version_content_sha256: str
    fragments: tuple

    @property
    def key(self):
        return f"{self.law_id}:{self.article_no}" + (f"-{self.article_branch}" if self.article_branch else "")

    @property
    def searchable_text(self):
        # Title and statute name are included; no invented semantic expansion.
        return " ".join((self.law_name, self.title, *(f["original_text"] for f in self.fragments)))

    def evidence(self, score):
        return {"citation_id": self.key, "law_id": self.law_id, "law_name": self.law_name,
                "mst": self.mst, "effective_on": self.effective_on, "article_no": self.article_no,
                "article_branch": self.article_branch, "article_effective_on": self.article_effective_on,
                "title": self.title, "source_url": self.source_url, "raw_sha256": self.raw_sha256,
                "version_content_sha256": self.version_content_sha256, "fragments": list(self.fragments),
                "retrieval_score": round(score, 6), "applicability": "UNVERIFIED"}


def load_snapshot(db_hex_path, stage, plan_path):
    """Verify each exported row against the actual complete, hash-checked API batch.

    Neither a synthetic plan nor a partial DB export can become a search corpus.
    """
    plan, plan_hash, versions = kb.validate_batch(stage, plan_path)
    snapshot = snapshot_digest(plan, plan_hash, versions)
    expected, sources = {}, {}
    for row, rec, _, version, fragments, _ in versions:
        if row["scope"] != "CURRENT":
            continue
        law_id = row["law_id"]
        sources[law_id] = (row, rec, version)
        for f in fragments:
            expected[(law_id, f["locator"])] = f
    grouped = defaultdict(list)
    with db_hex_path.open("r", encoding="ascii") as stream:
        for line in stream:
            row = json.loads(bytes.fromhex(line.strip()).decode("utf-8"))
            key = (row["law_id"], row["locator"])
            kb.need(key in expected, "UNEXPECTED_OR_DUPLICATE_DB_FRAGMENT")
            source, _, version = sources[row["law_id"]]
            kb.need(row["snapshot_sha256"] == snapshot and row["as_of_kst"] == plan["as_of_kst"]
                    and row["mst"] == source["mst"] and row["effective_on"] == version["effective_on"]
                    and row["law_name"] == version["name"]
                    and row["version_content_sha256"] == version["content_sha256"], "DB_VERSION_METADATA_MISMATCH")
            frag = {k: row[k] for k in FRAGMENT_FIELDS}
            kb.need(frag == expected.pop(key), "DB_FRAGMENT_MISMATCH")
            grouped[(row["law_id"], row["article_no"], row["article_branch"])].append(frag)
    kb.need(not expected, "INCOMPLETE_DB_EXPORT")
    articles, excluded = [], Counter()
    for (law, no, branch), frags in sorted(grouped.items()):
        row, rec, version = sources[law]
        root = [f for f in frags if f["node_kind"] == "ARTICLE"]
        kb.need(len(root) == 1, "INVALID_ARTICLE_ROOT")
        root = root[0]
        if root["article_effective_on"] and root["article_effective_on"] > plan["as_of_kst"]:
            excluded["future_article"] += 1
            continue
        if re.fullmatch(r"\s*(?:제\s*\d+\s*조(?:의\s*\d+)?\s*)?삭제(?:\s*<[^>]*>)?\s*", root["original_text"]) and len(frags) == 1:
            excluded["deleted_article"] += 1
            continue
        if not any(f["original_text"].strip() for f in frags):
            excluded["empty_article"] += 1
            continue
        # Exported rows were validated above; restore exact XML order below.
        articles.append(Article(law, row["mst"], version["effective_on"], version["name"], no, branch,
                                root["article_effective_on"], root["article_title"], rec["source_url"],
                                rec["raw_sha256"], version["content_sha256"], tuple(frags)))
    rank = {(r["law_id"], f["locator"]): i for r, _, _, _, fs, _ in versions if r["scope"] == "CURRENT" for i, f in enumerate(fs)}
    from dataclasses import replace
    articles = [replace(a, fragments=tuple(sorted(a.fragments, key=lambda f: rank[(a.law_id, f["locator"])]))) for a in articles]
    return snapshot, plan["as_of_kst"], articles, dict(excluded)


def tokens(value, mode):
    words = re.findall(r"[가-힣]+|[a-z0-9]+", unicodedata.normalize("NFKC", value).lower())
    if mode == "word":
        return words
    return [word[i:i+2] for word in words if re.fullmatch(r"[가-힣]+", word) for i in range(len(word)-1)] + [w for w in words if re.fullmatch(r"[a-z0-9]+", w)]


class BM25:
    def __init__(self, docs, mode):
        self.mode = mode
        self.n = len(docs)
        self.lengths = []
        self.postings = defaultdict(list)
        for i, doc in enumerate(docs):
            terms = Counter(tokens(doc, mode))
            self.lengths.append(sum(terms.values()))
            for term, count in terms.items():
                self.postings[term].append((i, count))
        self.average = sum(self.lengths) / max(self.n, 1)

    def score(self, query):
        scores = defaultdict(float)
        for token in set(tokens(query, self.mode)):
            posts = self.postings.get(token, ())
            if not posts:
                continue
            idf = math.log(1 + (self.n - len(posts) + .5) / (len(posts) + .5))
            for i, tf in posts:
                denom = tf + 1.5 * (.25 + .75 * self.lengths[i] / max(self.average, 1))
                scores[i] += idf * tf * 2.5 / denom
        return scores


# Common two-character matches alone do not establish a contract-law question.
LEGAL_CONTEXT = re.compile(
    r"계약|약정|도급|수급인|수급사업자|원사업자|발주자|채무|채권|법률|법령|법적|위법|적법|"
    r"청구|소송|재판|관할|분쟁|중재|손해배상|배상책임|위약|지체상금|담보책임|원상회복|"
    r"저작|지식재산|영업비밀|비밀유지|개인정보|부정경쟁|이용허락|사용허락|권리침해|"
    r"과업내용|하자보수|이행지체|이행기한|검수|인도시기|지급기일|지급기간|"
    r"(대금|보수|용역비|잔금|선금|선급금|기성금).{0,10}(지급|청구|미납|미수|받|정산|기한)|"
    r"(납품|외주|위탁|용역|결과물|목적물).{0,16}(완성|기한|검사|해제|해지|책임|대가|대금|변경)|"
    r"법원|소멸시효|부당이득|불법행위|증명책임|입증책임|준거법|초상권|복제권|"
    r"해약금|지연이자|임금체불|근로자|해고|환불의무|하자담보|"
    r"(돈|비용|외주비|작업비|월급|대금|보증금).{0,8}(못받|안주|밀렸|떼였|돌려받|반환|환급)|"
    r"(납품|외주|작업|개발|제작|주문).{0,16}(취소|환불|무단사용|거절|대가|정산|미지급)|"
    r"(환불|취소|해지|변상|배상).{0,8}(가능|요구|거부|의무|책임|기한)|"
    r"제\d+조(?:의\d+)?"
)


class LegalSearch:
    def __init__(self, snapshot, as_of, articles):
        self.snapshot, self.as_of, self.articles = snapshot, as_of, tuple(articles)
        docs = [a.searchable_text for a in self.articles]
        self.phrase_index = "\n".join(" ".join(doc.split()) for doc in docs)
        self.law_names = {re.sub(r"\s+", "", a.law_name) for a in self.articles if a.law_name}
        self.titles = {re.sub(r"\s+", "", a.title) for a in self.articles if a.title}
        self.words = BM25(docs, "word")
        self.bigrams = BM25(docs, "bigram")

    def _has_context(self, query):
        text = re.sub(r"\s+", "", unicodedata.normalize("NFKC", query))
        if LEGAL_CONTEXT.search(text) or text in self.titles or any(name in text for name in self.law_names):
            return True
        # Preserve short verbatim lookups, including quoted statutory phrases.
        phrase = " ".join(query.strip("‘’“”\"' ").split())
        return len(text) >= 4 and bool(phrase) and phrase in self.phrase_index

    def _contract_scores(self, query):
        original = self.bigrams.score(query)
        extra = scope_queries(query)
        if not original or not extra:
            return original
        # Equal reciprocal-rank votes for the original and each distinct aspect.
        # Use a fixed window independent of k so pagination preserves order.
        combined = defaultdict(float)
        for scores in (original, *(self.bigrams.score(q) for q in extra)):
            ranked = sorted(scores, key=lambda i: (-scores[i], self.articles[i].key))
            for pos, i in enumerate(ranked[:20], 1):
                combined[i] += 1 / pos
        return combined

    def retrieve(self, query, mode="bigram", k=5, as_of=None):
        kb.need(isinstance(query, str) and 0 < len(query.strip()) <= 512 and len(query) <= 512, "INVALID_QUERY")
        kb.need(mode in MODES and isinstance(k, int) and 1 <= k <= 20, "INVALID_SEARCH_OPTIONS")
        if as_of is not None and as_of != self.as_of:
            return {"status": "NEEDS_REVIEW", "reason": "UNVERIFIED_AS_OF", "snapshot_sha256": self.snapshot,
                    "as_of_kst": self.as_of, "candidates": []}
        if not self._has_context(query):
            overlap = any(term in self.bigrams.postings for term in tokens(query, "bigram"))
            reason = "INSUFFICIENT_LEGAL_CONTEXT" if overlap else "NO_LEXICAL_MATCH"
            return {"status": "NEEDS_REVIEW", "reason": reason,
                    "snapshot_sha256": self.snapshot, "as_of_kst": self.as_of, "mode": mode,
                    "candidates": []}
        if mode == "word":
            scores = self.words.score(query)
        elif mode == "bigram":
            scores = self.bigrams.score(query)
        elif mode == "contract":
            scores = self._contract_scores(query)
        else:
            # Reciprocal rank fusion; lexical only, not embeddings or semantic RAG.
            scores = defaultdict(float)
            for index in (self.words, self.bigrams):
                rank = sorted(index.score(query).items(), key=lambda p: (-p[1], self.articles[p[0]].key))
                for pos, (i, _) in enumerate(rank, 1):
                    scores[i] += 1 / (60 + pos)
        ranked = sorted(scores.items(), key=lambda p: (-p[1], self.articles[p[0]].key))[:k]
        return {"status": "CANDIDATES_REQUIRE_REVIEW" if ranked else "NEEDS_REVIEW",
                "reason": "APPLICABILITY_UNVERIFIED" if ranked else "NO_LEXICAL_MATCH",
                "snapshot_sha256": self.snapshot, "as_of_kst": self.as_of, "mode": mode,
                "candidates": [self.articles[i].evidence(score) for i, score in ranked]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="command", required=True)
    q = s.add_parser("sql"); q.add_argument("--snapshot", required=True)
    r = s.add_parser("search"); r.add_argument("--db-hex", type=Path, required=True)
    r.add_argument("--stage", type=Path, required=True); r.add_argument("--plan", type=Path, default=kb.HERE / "source_plan.json")
    r.add_argument("--query", required=True); r.add_argument("--mode", choices=MODES, default="bigram")
    r.add_argument("--as-of"); r.add_argument("--top", type=int, default=5)
    a = p.parse_args()
    try:
        if a.command == "sql":
            print(snapshot_query(a.snapshot)); return 0
        snap, date, articles, _ = load_snapshot(a.db_hex, a.stage, a.plan)
        print(json.dumps(LegalSearch(snap, date, articles).retrieve(a.query, a.mode, a.top, a.as_of), ensure_ascii=False))
        return 0
    except kb.Blocked as e:
        print(f"STOPPED: {e}"); return 1
    except Exception as e:
        print(f"STOPPED: {type(e).__name__}"); return 1


if __name__ == "__main__":
    raise SystemExit(main())
