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
# A quoted UI string can be arbitrary. A generated scope label embedded in
# our own prose is a heading and must still make sense when read by itself.
_SCOPE_QUOTE = re.compile(
    r"""[‘“「『"']([^’”」』"'\n]{1,160})[’”」』"']\s*(?:항목|기능)(?:의 포함 여부|은 |는 |을 |를 )""")
_DANGLING_SCOPE = re.compile(
    r"(?:할지|될지|말지|하는지|될지는|할지는|할지도|말지는|말지도)$|"
    r"(?:[가-힣]는\s+(?:건|걸|게|것[은을이]|거[는를])(?: 이번에)?|"
    r"[가-힣](?:려면|했는데|였는데|었는데|았는데|았던|었던|였던|했던|고 나서))$")

_TERMINAL = re.compile(r"(?:니다|이다|있다|없다|않다|같다|어렵다|하다|크다|작다)$")
_BARE = re.compile(r"(?:(?:할|될|볼)\s*수\s*)?(?:합니다|됩니다|있습니다|없습니다|있다|없다|합니다만|해야\s*합니다|입니다)")
_PERSONAL = re.compile(r"(?:^|\s|,)(?:나도|저는|제가|저희가|그니까|있잖아|글쎄|이번에\s*의뢰할)(?:\s|,)")
_PAIRS = {"(": ")", "[": "]", "‘": "’", "“": "”", "「": "」", "『": "』", '"': '"', "'": "'"}
_CLOSERS = frozenset(_PAIRS.values())

# Match whole references rather than substrings. "그림 공유" and "그날 예약 내역"
# name an object. "그런 기능" and "그걸 보여 주는 기능" do not.
_REFERENCE = re.compile(
    r"(?:(?:이|그|저)(?:거|것|건|걸|쪽|곳|런|렇게|런식으로|같은)|"
    r"(?:이|그|저|해당|위|앞)(?:부분|기능|항목|대상|내용|방식|작업|요청|건|사항)|"
    r"(?:아까|방금|앞서|앞에서|위에서|이전에|지난번에|전에)?(?:말한|얘기한|말씀드린|설명한|언급한))"
    r"(?:부분|기능|항목|대상|내용|방식|작업|요청|사항|것|거|걸|건)?"
    r"(?:만|도|은|는|까지|을|를|로|으로|이|가)?"
    r"(?:처리|발송|전송|표시|추가|제외|포함|등록|삭제|저장|선택|여부|보내는|보여주는|하는|넣는)?"
    r"(?:기능|항목|조건|여부)?")
_MODIFIER = re.compile(
    r"(?:있|없|받|보내|오|가|주|올리|고르|나오|쓰|보|읽|듣|찾|내리|남기|보이|담|원하|되|하)는$|"
    r"(?:가능|필요|원|완료|선택|작성|요청|지정|등록|변경|저장|입력|신청|발급|수정|취소|확인|출력|"
    r"이용|예약|추천|사용|표시|조회|제외|제출|추가|설정|정렬|포함|전송|삭제|접수|공개|처리|제공)(?:한|할|된|될)$|"
    r"(?:^|\s)(?:어떤|무슨|어느|해당|고른|남긴|마친|올린|받은|보낸|정한|적은|보낼|받을|가져올|보여\s*줄|"
    r"맞는|가장|같은|따른|원할|위한|작성할|같이|함께|이후에|사용자가|담당자가|고객이|회원이)$|"
    r"(?:할|볼|될|줄|낼|을)\s*수$|(?:하기|받기|보기)\s*위해$")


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


def usable_title(title: str) -> bool:
    """For generated labels only. A complete noun phrase needs no final verb."""
    if not isinstance(title, str) or not 1 <= len(title) <= 160:
        return False
    title = normalize("NFKC", title).strip()
    if "\n" in title or "\r" in title or _UNSAFE.search(title):
        return False
    label = _outside_literals(title)
    if not label or not _compact(title) or _REFERENCE.fullmatch(_compact(title)):
        return False
    if _DANGLING_SCOPE.search(label):
        return False
    if _LEADING.search(label) or _TITLE_END.search(label) or _BROKEN.search(label) or _MODIFIER.search(label):
        return False
    if label.endswith(("을", "를")) and not label.endswith(("마을", "가을", "노을")):
        return False
    return not (_REQUEST.search(label) or re.search(r"\.{2,}|[?!]", label))


def readable_question(text: str) -> bool:
    """Reject a fragment or an unbound option wrapped in a fluent yes/no prompt."""
    if not isinstance(text, str) or not text.strip() or _UNSAFE.search(text):
        return False
    question = normalize("NFKC", text).strip()
    if any(not usable_title(name) for name in _SCOPE_QUOTE.findall(question)):
        return False
    stem = _outside_literals(question).rstrip("?.").strip()
    if (not stem or "\n" in question or "\r" in question or re.search(r"!|\.\.\.", stem)
            or any(not re.search(r"(?:나요|까요|가요|세요|죠|지요|어요|아요|해요|예요|니까|주십시오|부탁드립니다|바랍니다)$",
                                part.strip()) for part in stem.split("?"))):
        return False
    option = re.fullmatch(
        r"(?:(?:이번 )?(?:작업|범위|의뢰)에(?:서)?\s*)?(.+?)"
        r"(?:을|를|은|는|도)?\s*(?:이번 (?:작업|범위)에(?:서)?\s*)?(?:(?:포함|제외|추가|처리|구현)할|넣을|뺄)까요[?]?",
        question)
    if not option:
        return True
    quoted = re.fullmatch(r"[‘“'\x22](.+?)[’”'\x22](?:\s*(?:기능|항목))?", option[1].strip())
    return usable_title(quoted[1] if quoted else option[1].strip())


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
    if not usable_title(title) or _UNSAFE.search(text):
        return False
    if any(not usable_title(name) for name in _SCOPE_QUOTE.findall(text)):
        return False
    label, body = (_outside_literals(s) for s in (title, text))
    if not label or not body or not _compact(title) or _compact(title) == _compact(text):
        return False
    if _REQUEST.search(body) or re.search(r"\.{2,}|[?!]", body):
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
