"""Keep model-sized slices out of user-facing requirement cards."""
from hashlib import sha256
import re


SENTENCES = re.compile(r"(?<=[.!?。])\s+|[\r\n]+")
ACTION = re.compile(
    r"예약|취소|조회|신청|접수|등록|검색|결제|알림|발송|다운로드|업로드|수정|변경|승인|관리|문의|"
    r"회원가입|로그인|필터|공유|게시|메뉴|장바구니|리뷰|댓글|지도|사진|내역|표시|확인|입력|저장|선택|주문|재고|통계"
)


def scope_key(text):
    return "scope_" + sha256(text.encode()).hexdigest()[:14]


def card_title(text):
    """Use a whole clause or an exact feature name; never a fixed-width prefix."""
    if len(text) <= 80:
        return text
    # Prefer a complete object and action when they are adjacent in the source.
    for noun in re.finditer(r"(?<!\S)([가-힣A-Za-z0-9]{2,16})[을를]\s+(?:직접\s+)?", text):
        if ACTION.match(text, noun.end()):
            return noun[1]
    if action := ACTION.search(text):
        return action[0]
    # Non-verbal constraints may have no operation at all.
    for part in re.split(r"[,;:，]\s*", text):
        if 2 <= len(part.strip()) <= 80:
            return part.strip()
    return next((word for word in text.split() if 2 <= len(word) <= 80), "요청 내용")


def continued_sentences(units, quotes):
    """Group consecutive model slots by the sentence they came from."""
    slots = {key: index for index, key in enumerate(units)}
    for ref, (value, _) in quotes.items():
        for sentence in SENTENCES.split(value):
            if len(sentence) <= 320:
                continue
            parts = [(ref, sentence[pos:pos + 320].strip()) for pos in range(0, len(sentence), 320)]
            relevant = [key for key in parts if len(key[1]) >= 2]
            yield sentence, relevant, [slots.get(key) for key in relevant]


def model_sentences(units, quotes):
    """Give the model a whole sentence; keep the 320-character spans as evidence only.

    Missing or nonconsecutive source spans cannot be combined. They stay separate
    and restore_sentences will ask for clarification instead of publishing a slice.
    """
    joined = {}
    for sentence, relevant, slots in continued_sentences(units, quotes):
        if len(slots) < 2 or None in slots or slots != list(range(slots[0], slots[0] + len(slots))):
            continue
        if len(sentence.encode("utf-16-le")) // 2 <= 2000:
            joined[slots[0]] = ((relevant[0][0], sentence.strip()), len(slots))
    lines, widths = [], []
    index = 0
    while index < len(units):
        line, width = joined.get(index, (units[index], 1))
        lines.append(line)
        widths.append(width)
        index += width
    return lines, widths


def span_tags(labels, widths):
    """Map one tag per sentence to the evidence slots; accept old per-span labels intact."""
    if len(labels) == sum(widths):
        return labels
    if len(labels) != len(widths):
        raise ValueError("Invalid clause sequence")
    return "".join(label * width for label, width in zip(labels, widths, strict=True))


def long_classifications(units, tags, quotes):
    """Use the full sentence for explicit affirmative requests split mid-list.

    The model often sees a fragment with nothing but list entries as context.
    Never infer inclusion from missing spans, a negative label, or a clause
    containing exclusions or an unresolved choice.
    """
    long_parts = {}
    for sentence, relevant, slots in continued_sentences(units, quotes):
        votes = {tags[i] if i is not None else None for i in slots}
        positive = (votes <= {"F", "U", "N", "C"} and ACTION.search(sentence)
                    and len(re.findall(r"[,，]", sentence)) > 1
                    and re.search(r"(?:할|볼|받을)\s*수\s*있어야\s*(?:합니다|해요)[.!。]?$", sentence)
                    and not re.search(r"미정|모르|제외|빼|금지|않|없|아직|보류|협의|검토|불가|불필요", sentence))
        for key, index in zip(relevant, slots, strict=True):
            if index is not None:
                long_parts[key] = "F" if positive else tags[index]
    return long_parts


def restore_sentences(selected, quotes, saved):
    """Join only equally classified spans from one source. Never infer missing text."""
    clarify = False
    for text, source in quotes.values():
        for sentence in SENTENCES.split(text):
            if len(sentence) <= 320:
                continue
            pieces = [sentence[i:i + 320].strip() for i in range(0, len(sentence), 320)]
            keys = [scope_key(piece) for piece in pieces if len(piece) >= 2]
            found = {key: selected[key] for key in keys if key in selected
                     and selected[key].source_ids == [source]}
            if not found:
                if not any(key in saved for key in keys):
                    clarify = True
                continue
            full = sentence.strip()
            if any(key in saved for key in found):
                # Re-running an applied draft must never replace a full line
                # with its first inference fragment.
                for key in found:
                    selected.pop(key)
                if not any(key in saved and saved[key].text == full for key in keys):
                    clarify = True
                continue
            if (len(full.encode("utf-16-le")) // 2 <= 2000 and set(found) == set(keys)
                    and all(len(part) != 1 or part in ".!?。" for part in pieces)
                    and len({(item.kind, item.state) for item in found.values()}) == 1
                    and all(item.text in pieces for item in found.values())):
                first = found.pop(keys[0])
                selected[keys[0]] = first.model_copy(update={"title": card_title(full), "text": full})
            else:
                clarify = True
            for key in found:
                selected.pop(key, None)
    return clarify
