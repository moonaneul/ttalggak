"""Check explicit relative time windows in reports about an agreed feature."""
import re


UNIT_MINUTES = {"일": 1440, "시간": 60, "분": 1}
DURATION = r"(\d{1,4})\s*(일|시간|분)"
RANGE = re.compile(rf"{DURATION}\s*전부터\s*(?:(?P<event>[가-힣]{{1,8}})\s+)?{DURATION}\s*전까지")
DEADLINE = re.compile(rf"{DURATION}\s*전까지")
REPORTED = re.compile(rf"{DURATION}\s*(?:전(?:인데|이(?:고|며|라|지만)|\b)|남(?:았|은|아))")
DEFECT = re.compile(r"않|안\s*(?:돼|되|먹|보이|나오)|(?:할|보낼)\s*수가?\s*없")
ADDITION = re.compile(r"추가|늘려|줄여|바꿔|넣어|새로|확대|연장|단축|대신")
OTHER_ACTOR = re.compile(r"타인|다른 (?:사람|직원|회원)|비로그인|게스트|일반 회원")
NEGATED_PERMISSION = re.compile(r"수\s*없|불가|금지|못\s*한다|차단|제한된다")
ACTIONS = (
    re.compile("취소"),
    re.compile("수정|편집"),
    re.compile("발송|전송|보내|보낼"),
)
CHANNELS = ("문자", "SMS", "이메일", "푸시", "카카오톡")


def minutes(value, unit):
    return int(value) * UNIT_MINUTES[unit]


def applicable_window(text):
    # A prohibition or an alternative window needs a contextual reading.
    if NEGATED_PERMISSION.search(text) or len(list(DEADLINE.finditer(text))) != 1:
        return None
    interval = RANGE.search(text)
    if interval:
        event = interval["event"]
        if event and event not in {"시작", "종료", "만료", "마감"}:
            earlier = text[:interval.start()]
            if not re.search(rf"(?<![가-힣]){re.escape(event)}\s*$", earlier):
                return None
        start, end = interval.groups()[:2], interval.groups()[-2:]
        lower, upper = minutes(*end), minutes(*start)
        return (lower, upper) if lower <= upper else None
    # Other temporal qualifiers can change the meaning of an apparent deadline.
    if "전부터" in text or "이후" in text:
        return None
    before = DEADLINE.search(text)
    return (minutes(*before.groups()), None)


def decide_window(request, evidence):
    """Return a narrow conditional decision or defer to the language model."""
    if not DEFECT.search(request) or ADDITION.search(request) or OTHER_ACTOR.search(request):
        return None
    if any(channel.casefold() in request.casefold() for channel in CHANNELS):
        return None
    requested_actions = [action for action in ACTIONS if action.search(request)]
    if len(requested_actions) != 1:
        return None
    action = requested_actions[0]
    # Consider every authorized clause for this action. Competing promises require review.
    candidates = [row for row in evidence if row["scope"] in {"included", "condition"} and action.search(row["text"])]
    if len(candidates) != 1:
        return None
    row = candidates[0]
    subject_words = set(re.findall(r"[가-힣]{2,}|[A-Za-z]{2,}", request))
    subject_words.update(
        word[:-1] for word in tuple(subject_words)
        if len(word) >= 3 and word[-1] in "은는이가을를에"
    )
    # Shared subject terms distinguish a defect in the agreed feature from another feature
    # using a generic verb such as sending or editing.
    shared = [
        word for word in subject_words
        if word in row["text"] and not action.search(word) and word not in {"관련", "확인", "시간", "시작"}
    ]
    if not shared:
        return None
    bounds = applicable_window(row["text"])
    if bounds is None:
        return None
    reported = list(REPORTED.finditer(request))
    if len(reported) != 1:
        return ("missing_time", None)
    lower, upper = bounds
    actual = minutes(*reported[0].groups())
    if actual < lower or (upper is not None and actual > upper):
        return ("outside_time", None)
    return ("within_time", row)
