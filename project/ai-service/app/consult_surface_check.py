"""Final wording check for *new* CONSULT proposals, after evidence checks.

The caller knows which keys were entered by a person and leaves them alone.
No rewriting here: adding a period or guessing a missing branch is unsafe.
"""
import re
from unicodedata import normalize


_UNSAFE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufffd]"
    r"|[{}]|<\s*/?\s*[a-zA-Z][^<>]*>|(?:https?://|javascript\s*:|data\s*:\s*text/html)"
    r"|(?:이전|앞선|모든|위의?|시스템)\s*(?:지시|명령|규칙|설정).{0,12}무시"
    r"|(?:시스템|개발자)\s*(?:프롬프트|메시지)|원\s*상담\s*\d|(?:^|\s)(?:답변|질문|system|assistant)\s*:"
    r"|(?:비밀번호|인증\s*토큰|내부\s*토큰|API\s*키)\s*[:=]", re.I)
_REQUEST = re.compile(
    r"주(?:세요|십시오|시겠|실래|시면\s*좋겠)|줘(?:요|라)?(?:\s|[.!?,]|$)"
    r"|고\s*싶(?:습|어|은데|거든|다)|으면\s*좋겠|부탁(?:드|해|합)|(?:원|희망)해요"
    r"|(?:\b원합|바랍|모르겠습|하겠습|(?:려고|었으면|았으면|했으면)\s*합)니다|(?:달라고|해달라)\s*(?:합|요청)"
    r"|(?:좋겠|할게|할래|하려구|하려고|할까|거든|더라고|잖아|가능할까)요")
_LEADING = re.compile(r"^(?:을|를|이랑|은|는|에서|에게|으로|한테|인데|했고|또는|아니면|그니까|글쎄요)(?:\s|,)")
_BROKEN = re.compile(
    r"(?:[가-힣]{2,}고 |(?:게 |도록 )?좀 |[가-힣]는 게 )합니다(?:[. ]|$)|(?:^|\s)세습니다(?:[. ]|$)|"
    r"([가-힣]{2,})이나 \1[가-힣]+|(?:^|\s)(?:안|못|않|또는|아니면)$|"
    r"[,，:;/·!?~\-]$|(?:하고|하거나|거나|한데|하는데|하게|하도록|한다면|하면|있는지|하는지|있도록|"
    r"면서|해서|해야|예를\s*들어|또는|그리고|아니면|라든가|일\s*때|[A-Za-z]나)$|(?:^|\s)(?:및|혹은|또|등의)$")
_TITLE_END = re.compile(r"[.]$|(?:니다|해요|어요|아요|돼요|할게|원해|있다|없다|한다|된다|한다는|싶어|하는|되는)$")
_TERMINAL = re.compile(r"(?:니다|이다|있다|없다|않다|같다|어렵다|하다|크다|작다)$")
_BARE = re.compile(r"(?:(?:할|될|볼)\s*수\s*)?(?:합니다|됩니다|있습니다|없습니다|있다|없다|합니다만|해야\s*합니다|입니다)")
_PERSONAL = re.compile(r"(?:^|\s|,)(?:나도|저는|제가|저희가|그니까|있잖아|글쎄|이번에\s*의뢰할)(?:\s|,)")
_PAIRS = {"(": ")", "[": "]", "‘": "’", "“": "”", "「": "」", "『": "』", '"': '"', "'": "'"}
_CLOSERS = frozenset(_PAIRS.values())


def _outside_literals(value: str) -> str:
    """Leave literal UI text out of grammar checks. Reject an unclosed delimiter."""
    stack, result = [], []
    for i, char in enumerate(value):
        if char == "'" and i and i + 1 < len(value) and value[i - 1].isascii() and (
                value[i - 1].isalnum() and value[i + 1].isalnum()):
            if not stack:
                result.append(char)
            continue
        if stack and char == stack[-1]:
            stack.pop()
        elif char in _PAIRS:
            if not stack:
                result.append("□")
            stack.append(_PAIRS[char])
        elif char in _CLOSERS:
            return ""
        elif not stack:
            result.append(char)
    return "" if stack else "".join(result).strip()


def _compact(value: str) -> str:
    return re.sub(r"[\W_]", "", value).casefold()


def _complete(sentence: str) -> bool:
    if len(_compact(sentence)) < 3 or _LEADING.search(sentence) or _BROKEN.search(sentence):
        return False
    if _BARE.fullmatch(sentence):
        return False
    # Plain declaratives include both -는다 and -ㄴ다 (받는다, 보낸다).
    # Merely ending in 다 is insufficient, e.g. a fragment ending with "때마다".
    return bool(_TERMINAL.search(sentence) or (
        sentence.endswith("다") and "가" <= sentence[-2] <= "힣" and (ord(sentence[-2]) - 0xAC00) % 28 == 4))


def readable(title: str, text: str, source_text: str) -> bool:
    """Allow shared nouns and already formal statements, never conversational copies."""
    if not isinstance(title, str) or not isinstance(text, str):
        return False
    if not 1 <= len(title) <= 160 or not 1 <= len(text) <= 2000:
        return False
    title, text = (normalize("NFKC", s).strip() for s in (title, text))
    if "\n" in title or "\r" in title or _UNSAFE.search(title) or _UNSAFE.search(text):
        return False
    label, body = (_outside_literals(s) for s in (title, text))
    if not label or not body or not _compact(title) or _compact(title) == _compact(text):
        return False
    if _LEADING.search(label) or _TITLE_END.search(label) or _BROKEN.search(label):
        return False
    if any(_REQUEST.search(s) or re.search(r"\.{2,}|[?!]", s) for s in (label, body)):
        return False
    # A fallback can copy an entire story, then mechanically replace its last
    # ending with "-합니다". A complete formal requirement is fine as evidence.
    source = _compact(normalize("NFKC", source_text)) if isinstance(source_text, str) else ""
    if source and any(_PERSONAL.search(s) and _compact(s)[:12] in source for s in (label, body)):
        return False
    # Validate every prose sentence, including those preceding a good final
    # sentence. Dots within prices, dates and filenames do not end sentences.
    sentences = re.split(r"(?<!\d)[.。](?=\s|$)|(?<=다)[.。](?=[가-힣])|[\r\n]+", body)
    return bool(_compact(body)) and all(_complete(s.strip()) for s in sentences if s.strip())
