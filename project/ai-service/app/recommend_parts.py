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
        if (re.match(r"겹치|겹친|일치|같은|다른|동일|비교|중복|맞지|연동할", right)
                or re.search(r"(?:승인|요청|신청|접수) 시 [^,]+$", left)
                or re.search(r"필수\s*기술", left)):
            continue
        # Keep fields belonging to a single view together, even when
        # a preceding attributive verb contains an action word.
        if (sep.group().strip() in {"과", "와", "및"}
                and re.search(r"(?:한|된)\s*[가-힣]+의\s*[^,;.\n]{1,24}$", left)
                and not _ACTION.search(left.rsplit("의", 1)[-1])):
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
    # An item enumerating required fields cannot be fully verified by a subset.
    fields = re.search(
        r"(?:항목|필드|입력값|입력란)(?:은|는|:|：)\s*"
        r"([가-힣A-Za-z0-9 ]{1,25}(?:[,·][가-힣A-Za-z0-9 ]{1,25}?){1,10}?)"
        r"(?:입니다|이다|을 입력|를 입력)?[.]?$", part.text.strip())
    if fields and not re.search(r"예시|선택|또는|제외|중 하나", part.text):
        normalized = re.sub(r"\s+", "", excerpt).casefold()
        for field in re.split(r"[,·]", fields[1]):
            if field.strip() and re.sub(r"\s+", "", field).casefold() not in normalized:
                result.append(field.strip())
    # A date or a shared domain keyword does not establish the requested operation.
    for feature, proof, label in (
        (r"남은\s*(?:좌석|자리|수량|인원)|잔여|빈자리|가용\s*수량", r"잔여|남은|가용|빈자리|재고|정원|잔량", "남은 수량 확인"),
        (r"요일별\s*(?:정원|한도|수량)", r"요일별|평일|주말", "요일별 한도 설정"),
        (r"중복.{0,6}(?:방지|차단|제한)", r"중복|동시성|멱등|충돌|잠금", "중복 방지"),
        (r"승인.{0,10}확정", r"승인|결재", "승인 후 확정"),
    ):
        if re.search(feature, part.text) and not re.search(proof, excerpt):
            result.append(label)
    return result


def format_matches(member, matched, parts, alternative, prerequisites=()):
    """One original item can have several separately cited or missing actions."""
    matched_ids, unverified, reasons, citations, used, pending = [], [], [], [], [], []
    multiple = len(parts) > 1 or any(len(group) > 1 for group in parts)
    for group in parts:
        complete = True
        for part in group:
            pair, direct = matched.get(part.key, (None, False))
            name = condition_label(part, multiple)
            if pair and direct and unmet_conditions(part, pair.excerpt):
                direct = False
            if pair is None and part.key in prerequisites:
                # Skills were checked on the profile, not on a particular work sample.
                complete = False
                continue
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
            if pair is not alternative and not direct:
                # Do not promote a similarity signal to an exact match.
                if re.search(r"공동|함께|협업",quote):
                    label += " (공동 수행)"
                elif re.search(r"보조|지원만|참여만",quote):
                    label += " (보조 역할)"
                elif re.search(r"직접.{0,15}(?:개발|구현|제작)",quote):
                    label += " (본인 수행)"
            from app.experience_role import role_note
            if direct and role_note(quote):
                label += f" ({role_note(quote)})"
            elif direct and re.search(r"직접|제가 |본인이 ",quote):
                label += " (본인 수행 진술)"
            elif not direct and re.search(r"설계|개발|구현|구축|제작",quote) and not re.search(r"참여|보조|공동|타사|다른|하지 않",quote):
                label += " (구현 범위 확인 필요)"
            reasons.append(f"{name} · {label} · «{quote}»")
            citations.append(pair.evidence.source_id)
            used.extend(part.item.source_ids)
        (matched_ids if complete else unverified).append(group[0].item.item_id)
    for name, gaps in list(dict.fromkeys(pending))[:5]:
        if gaps:
            detail = "’, ‘".join(gaps)
            reasons.append(f"확인 필요 · ‘{name}’ 관련 경험에서 ‘{detail}’ 조건도 구현했는지 확인해 주세요.")
        else:
            reasons.append(f"확인 필요 · ‘{name}’ 작업을 어디까지 구현했는지는 경력만으로 알 수 없어요.")
    citations = list(dict.fromkeys(citations))
    candidate = Match(member_id=member, matched_item_ids=matched_ids, unverified_item_ids=unverified,
                      reasons=reasons, source_ids=citations)
    return candidate, used + citations
