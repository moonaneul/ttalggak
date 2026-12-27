"""Partition a draft into independent decisions and unclassified source spans.

Leave prices in calculations, masking in views, and conditional prohibitions in
the original span. Never make inferences from a bare yes, no, or correction.
"""
import re

from app.consult_operands import UNSAFE


_SENTENCE = re.compile(r"(?<=[.!?。！？])\s+|[\n\r;；]+")
_JOIN = re.compile(r"[,，](?!\d)\s*|(?<=고요)\s+|(?<=구요)\s+|(?<=세요)\s+|"
                   r"(?<=습니다)\s+|(?<=합니다)\s+|(?<=빼고)\s+|(?<=제외하고)\s+|"
                   r"(?<=보류하고)\s+|(?<=미정이고)\s+|(?<=필요하고)\s+|(?<=원하고)\s+|(?<=싶고)\s+")
_LEAD = re.compile(r"^(?:그리고 |또한 |참고로 |추가로 )")
_REVISE = re.compile(r"정정|취소할게|바로잡|아니[라요]|말고|번복|착오|다시 보니|잘못 말|"
                     r"(?:그건|그거|그걸) (?:취소|빼|수정|바꿔|다시|하려|하겠|넣을|필요)")
_BREAK = re.compile(r"(?:면|다면|지만|는데|거나|경우|때|단|외에는|말고|대신|따라|후에|아니면|"
                    r"예를 들어|아닐 때|이전|이후|아닐 경우|에만)$")
_COMPLETE = re.compile(r"(?:요|죠|습니다|합니다|됩니다|해 줘|해줘|필요해|할게|필요하고|원하고|싶고|"
                       r"하기로 했다|원해|부탁해|필수|미정|보류|제외|빼고|제외하고|보류하고|미정이고)$")
_CONNECTORS = {"빼고": "빼 주세요", "제외하고": "제외해 주세요",
               "보류하고": "보류할게요", "미정이고": "미정입니다"}
_CONTINUED = re.compile(r"^(?:싶|보니|나니|나서|있|없|말|난 |살펴)")


def _classify(part, decide, *, connected=False):
    candidate = _LEAD.sub("", part)
    if connected:
        for ending, complete in _CONNECTORS.items():
            if candidate.endswith(ending):
                candidate = candidate.removesuffix(ending) + complete
                break
    return decide(candidate)


def _partition(sentence, decide):
    """Split a coordination only when every boundary separates complete clauses."""
    parts = [p.strip() for p in _JOIN.split(sentence)]
    if 1 < len(parts) <= 5 and all(parts) and all(
            _COMPLETE.search(p) and not _BREAK.search(p) for p in parts[:-1]):
        rows, rest = [], []
        for n, part in enumerate(parts):
            if n and _CONTINUED.match(part):
                return [sentence], []
            row = _classify(part, decide, connected=n < len(parts)-1)
            if row:
                rows.append(row)
            elif any(part.endswith(k) for k in _CONNECTORS):
                return [sentence], []
            else:
                rest.append(part)
        if rows and not any(re.search(r"(?:[은는을를] |에서 )(?:빼|제외|삭제)", p) for p in rest):
            return rest, rows
    if row := _classify(sentence, decide):
        return [], [row]
    return [sentence], []


def split(brief, decide):
    """Keep the original word order and leave ambiguous drafts intact."""
    if (not isinstance(brief, str) or not 2 <= len(brief) <= 700 or UNSAFE.search(brief)
            or _REVISE.search(brief)):
        return None
    rest, rows = [], []
    for sentence in _SENTENCE.split(brief.strip()):
        if not sentence:
            continue
        pending, decided = _partition(sentence.strip(), decide)
        if decided and rest and _BREAK.search(rest[-1].strip().rstrip(",，")):
            return None
        rest.extend(pending)
        rows.extend(decided)
    # A duplicate decision could be a correction or a conflict. It must be
    # reconciled from the full source, not by discarding one version here.
    if not 1 <= len(rows) <= 5 or len({r["title"] for r in rows}) != len(rows):
        return None
    return " ".join(rest), rows
