"""Cross-check explicit relationships in free model prose, not just known words."""
import re

from app.consult_limits import _bounds, _normal, compatible


# Keep the event, not simply the presence of "before" and "after" somewhere.
_EDGE = re.compile(
    r"(?<!\w)([가-힣]{2,12}?)(?:하기|되기|한|된|하기로)?\s+"
    r"(이전|이후|전|후|뒤)(?:에|만|까지|부터|에는|에만|인|의)?(?!\w)")
_TRANSFER = re.compile(
    r"(?<!\w)([가-힣]{2,12}?)(?:이|가|은|는|만)\s+"
    r"(?:[가-힣]{1,12}[을를]\s+)?([가-힣]{2,12}?)(?:에게|한테)(?:만|도)?(?!서)")
_OPERAND = re.compile(
    r"(?<!\w)([\w]{1,18}?)[을를]\s*(?:직접\s*|먼저\s*|바로\s*)?"
    r"(입력|적으면|적고|넣으면|쓰면|기입|선택|고르|고르면|골라|추천|제안|표시|보여|안내|출력)")
_ONLY_COUNT = re.compile(r"(?<!\d)(\d+)\s*(명|인|팀|건|개|매|장|대|권|종류|마리|자리|팩|세트)만(?!큼)")
_ILLUSTRATIVE = re.compile(r"예를 들|예시|같은 식|예컨대|가령")


def _edges(text):
    # In "열면 전에 적던 ..." the conditional verb is not an event noun.
    return {(event, "전" if edge.endswith("전") else "후") for event, edge in _EDGE.findall(text)
            if not event.endswith(("면", "다가", "하고", "되고", "던", "처럼", "부터", "에서"))}


def _operands(text):
    inputs, outputs = set(), set()
    for noun, verb in _OPERAND.findall(text):
        group = outputs if verb in {"추천", "제안", "표시", "보여", "안내", "출력"} else inputs
        group.add(noun)
    return inputs, outputs


def _counts(text):
    text = _normal(text)
    found = {(b.n, b.unit, b.op, b.owner) for b in _bounds(text) if b.op != "?"}
    for number, unit in _ONLY_COUNT.findall(text):
        found.add((int(number), "명" if unit == "인" else unit, "only", ""))
    return found


def _limits_match(source, rendered):
    # The existing comparison handles negated limits and clock normalization.
    # Check missing units and owner swaps separately, including Korean numbers.
    if not compatible(source, rendered):
        return False
    if _ILLUSTRATIVE.search(source):
        return True
    before, after = _counts(source), _counts(rendered)
    if {(n, unit) for n, unit, *_ in before} != {(n, unit) for n, unit, *_ in after}:
        return False
    for n, unit, op, owner in before:
        matched = [(cmp, role) for val, u, cmp, role in after if val == n and u == unit]
        if op == "only" and not any(cmp in {"only", "<="} for cmp, _ in matched):
            return False
        if owner and any(role == owner and (val, u) != (n, unit)
                         for val, u, _, role in after) and not any(role == owner for _, role in matched):
            return False
    return True


def preserves_relationships(source, rendered):
    """Validate all generated rows together so split actions can retain a shared condition."""
    source = re.split(r"(?:아니요|아니에요|정정할게요)[,. ]+", source)[-1]
    if not _limits_match(source, rendered):
        return False
    before, after = _edges(source), _edges(rendered)
    if not before.issubset(after) or any(
            event == other and edge != changed and (other, changed) not in before
            for event, edge in before for other, changed in after):
        return False
    transfers = set(_TRANSFER.findall(source))
    for sender, recipient in transfers:
        if sender == recipient:
            continue
        if sender not in rendered or recipient not in rendered:
            return False
        if (recipient, sender) not in transfers and re.search(
                re.escape(sender) + r"(?:에게|한테)(?!서)", rendered):
            return False
    inputs, outputs = _operands(source)
    if inputs and outputs:
        new_inputs, new_outputs = _operands(rendered)
        if (inputs - outputs) & new_outputs or (outputs - inputs) & new_inputs:
            return False
    return True
