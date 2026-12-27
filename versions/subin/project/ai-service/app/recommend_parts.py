"""Analysis spans within a posting item. No synthetic item IDs enter the v3 contract."""
from dataclasses import dataclass
import re

from contracts.v3.adapters.models import Item, Match


@dataclass(frozen=True)
class Part:
    item: Item
    start: int
    end: int

    @property
    def key(self):
        return self.item.item_id, self.start, self.end

    @property
    def text(self):
        return self.item.text[self.start:self.end]

    @property
    def split(self):
        return self.start != 0 or self.end != len(self.item.text)

    @property
    def heading(self):
        # A shared title may mention only the first of two independent operations.
        if self.split:
            return condition_label(self, True)[:120]
        return self.item.title


# Split independent feature clauses only. Do not detach deadlines, alternatives,
# exceptions, shared objects ("이름과 주소를 검색") or conditions from their action.
_SEPARATOR = re.compile(r"(?:과|와|하고)(?:,)?\s+|\s+(?:및|그리고|또한)\s+|[,\n;]\s*|(?<=받고)\s+|(?<=보고)\s+")
_ACTION = re.compile(
    r"신청|예약|알림|통지|검색|찾[아기]|확인|조회|등록|승인|배정|지정|취소|결제|환불|저장|"
    r"내려받|다운로드|발송|전송|출력|차단|변경|갱신|수정|삭제|집계|계산|검증|납부|주문|반납|냈는지"
)
_BOUND = re.compile(r"제외|하지\s*않|할\s*때|(?:^|\s)(?:또는|혹은|다만|만약|이후|이전|단,)|(?:하면|되면|인\s*경우)\b")
_ENDING = re.compile(r"(?:을|를)?\s*(?:제공합니|지원합니|하고\s*싶|할\s*수|하고$|해\s*주|합니|해요)")


def _independent(text):
    action = _ACTION.search(text)
    if not action:
        return False
    # An action followed only by a generic ending lacks its own object.
    return bool(text[:action.start()].strip() or _ACTION.search(text[action.end():]))


def item_parts(item):
    original = Part(item, 0, len(item.text))
    if item.kind != "FEATURE" or item.state != "KNOWN" or _BOUND.search(item.text):
        return [original]
    parts, start = [], 0
    for sep in _SEPARATOR.finditer(item.text):
        left = item.text[start:sep.start()].rstrip()
        right = item.text[sep.end():]
        # A connective verb is often part of a single task. Only a second
        # additive object or explicit parallel clause marks a new request.
        if sep.group().isspace() and not re.search(
                r"^(?:또|별도로|따로)|[가-힣]도\s", right):
            continue
        if not (_independent(left) and _independent(right)):
            continue
        # Never turn "예약하고 싶어요" into a feature and a request ending.
        if re.match(r"싶|있|나서|계신|있는", right):
            continue
        parts.append(Part(item, start, start + len(left)))
        start = sep.end()
    if not parts:
        return [original]
    return [*parts, Part(item, start, len(item.text))]


def condition_label(part, multiple):
    if not multiple:
        return part.item.title
    text = part.text.strip().rstrip(".,")
    end = _ENDING.search(text)
    if end and _independent(text[:end.start()]):
        text = text[:end.start()].rstrip()
    return text or part.item.title


def unmet_conditions(part, excerpt):
    """Keep a time limit and the follow-up action attached to the main obligation."""
    result = []
    for limit in re.finditer(r"(?<![\d.])\d{1,4}\s*(?:분|시간|일)\s*전까지", part.text):
        if re.sub(r"\s+", "", limit[0]) not in re.sub(r"\s+", "", excerpt):
            result.append(limit[0])
    follow_up = re.search(r"이후(?:에는|에|는)?\s*([^,.!?。]{0,25}?(전화|문자|이메일|푸시)[^,.!?。]{0,15}?(?:안내|알림|발송))", part.text)
    if follow_up and not re.search(r"이후[^,.!?。]{0,35}" + follow_up[2] + r"[^,.!?。]{0,18}(?:안내|알림|발송)", excerpt):
        result.append(f"이후 {follow_up[1]}")
    return result


def format_matches(member, matched, parts, alternative):
    """One original item can have several separately cited or missing actions."""
    matched_ids, unverified, reasons, citations, used, pending = [], [], [], [], [], []
    multiple = len(parts) > 1 or any(len(group) > 1 for group in parts)
    for group in parts:
        complete = True
        for part in group:
            pair, direct = matched.get(part.key, (None, False))
            name = condition_label(part, multiple)
            if not direct:
                complete = False
                conditions = unmet_conditions(part, pair.excerpt) if pair else []
                pending.append((name, tuple(conditions)))
            if pair is None:
                continue
            label = ("관련 구현 기록" if direct else
                     "검색된 구현 기록 (확인 필요)" if pair is alternative else "유사 구현 기록")
            # The ranking window is bounded. Display the exact containing source
            # sentence when it is unambiguous, without changing the score or ID.
            clauses = [line.strip() for line in re.split(r"(?<=[.!?])\s+|\n+", pair.evidence.text)
                       if pair.excerpt in line]
            quote = clauses[0] if len(clauses) == 1 else pair.excerpt
            reasons.append(f"{name} · {label} · «{quote}»")
            citations.append(pair.evidence.source_id)
            used.extend(part.item.source_ids)
        (matched_ids if complete else unverified).append(group[0].item.item_id)
    for name, gaps in list(dict.fromkeys(pending))[:5]:
        if gaps:
            detail = "’, ‘".join(gaps)
            reasons.append(f"확인 필요 · ‘{name}’ 관련 경험에서 ‘{detail}’ 조건도 구현했는지 확인해 주세요.")
        else:
            reasons.append(f"확인 필요 · ‘{name}’ 관련 작업에서 개발자가 맡은 역할과 구현 범위를 확인해 주세요.")
    citations = list(dict.fromkeys(citations))
    candidate = Match(member_id=member, matched_item_ids=matched_ids, unverified_item_ids=unverified,
                      reasons=reasons, source_ids=citations)
    return candidate, used + citations
