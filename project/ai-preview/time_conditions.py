"""Check explicit relative time windows in reports about an agreed feature."""
import re


UNIT_MINUTES = {"일": 1440, "시간": 60, "분": 1}
DURATION = r"(?<![\d.])(\d{1,4})\s*(일|시간|분)"
DURATION_MATCH = re.compile(DURATION)
RANGE = re.compile(rf"{DURATION}\s*전부터\s*(?:(?P<event>[가-힣]{{1,8}})\s+)?{DURATION}\s*전까지")
DEADLINE = re.compile(rf"{DURATION}\s*전까지")
REPORTED = re.compile(rf"{DURATION}\s*(?:전(?:인데|이(?:고|며|라|지만)|에(?:도|는)?\b|\b)|남(?:았|은|아))")
DEFECT = re.compile(r"않|안\s*(?:돼|되|됩|먹|보이|나오)|(?:할|보낼)\s*수가?\s*없|실패|불가")
ADDITION = re.compile(r"추가|늘려|줄여|바꿔|넣어|새로|확대|연장|단축|대신")
OTHER_ACTOR = re.compile(r"타인|다른 (?:사람|직원|회원)|비로그인|게스트|일반 회원")
NEGATED_PERMISSION = re.compile(r"수\s*없|불가|금지|못\s*한다|차단|제한된다")
ACTIONS = (
    re.compile("취소"),
    re.compile("수정|편집"),
    re.compile("발송|전송|보내|보낼"),
)
CHANNELS = ("문자", "SMS", "이메일", "푸시", "카카오톡")
CONTACT_AFTER = re.compile(
    r"[,，.。]\s*(?:그\s*)?이후(?:에|에는|는)?\s*(?=[^,.\n]{0,45}(?:전화|문의|연락))"
    r"(?:[가-힣]{1,10}\s+){0,4}(?:안내|연락|문의)(?:한다|합니다|하세요)?[.。]?$"
)
OTHER_RULE = re.compile(r"승인|인증|로그인|결제\s*(?:완료|후)|에\s*한해|경우|[가-힣]만\s|또는|제외|전용")
OTHER_REQUEST = re.compile(r"""환불|알림|수수료|전화|문의|연락|결제|다운로드|자동|문구|다른\s|타인|로그인|제외|변경하지|바꾸지|[“‘"']|계약서|지시""")


def event_name(text):
    match = re.search(rf"([가-힣]{{2,12}}?)(?:까지)?\s*{DURATION}\s*(?:전|남)", text)
    return match[1].removesuffix("되기") if match else None


def event_mismatch(request, text):
    # A shared cutoff and verb cannot justify a different named object.
    for target in re.finditer(r"(?<!\w)([가-힣]{2,16}?)(?:을|를)\s*(?:직접\s*)?(?:취소|수정|편집)", request):
        if target[1] not in text and target[1] not in {"기한", "시간", "기간", "기능", "내용"}:
            return True
    expected, reported = event_name(text), event_name(request)
    if not expected or not reported:
        return False
    if reported == expected:
        return False
    return reported not in text or reported in {"시작", "종료", "마감", "방문", "출고"}


def minutes(value, unit):
    return int(value) * UNIT_MINUTES[unit]


def applicable_window(text):
    # A prohibition or an alternative window needs a contextual reading.
    contact = CONTACT_AFTER.search(text)
    if contact and not any(action.search(contact[0]) for action in ACTIONS):
        text = text[:contact.start()]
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


def condition_request(request):
    """A standalone polite repair closing does not add a second business request."""
    return re.sub(
        r"(?<=[.!?。])\s*(?:(?:이|해당)\s*)?(?:(?:오류|문제)(?:를|을)\s*)?"
        r"(?:고쳐|수정해|보완해|복구해)\s*주세요[.!。]?\s*$", "", request).strip()


def decide_window(request, evidence):
    """Return a narrow conditional decision or defer to the language model."""
    request = condition_request(request)
    if not DEFECT.search(request) or ADDITION.search(request) or OTHER_ACTOR.search(request):
        return None
    if (MULTI_CLAUSE.search(request) or OTHER_REQUEST.search(request)
            or any(channel.casefold() in request.casefold() for channel in CHANNELS)):
        return None
    requested_actions = [action for action in ACTIONS if action.search(request)]
    if len(requested_actions) != 1:
        return None
    action = requested_actions[0]
    # Consider every authorized clause for this action. Competing promises require review.
    candidates = [row for row in evidence if action.search(row["text"])
                  and not (row["scope"] == "excluded" and re.search(
                      rf"(?:{action.pattern})\s*(?:시|후|한\s*경우)\s+", row["text"]))]
    if len(candidates) != 1 or candidates[0]["scope"] not in {"included", "condition"}:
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
    if (not shared or event_mismatch(request, row["text"]) or OTHER_RULE.search(row["text"])
            or len(DURATION_MATCH.findall(request)) > 1):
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
        return ("outside_time", row)
    return ("within_time", row)


# Only compare an explicit request against an applicable current clause.
WINDOW_REQUEST = re.compile(r"바꿔|변경해|늘려|줄여|확대|연장|단축|(?:있|되)도록|있게\s*해|하고\s*싶|하게\s*해")
REQUESTED_TIME = re.compile(rf"{DURATION}\s*전(?:에도|에까지|까지(?:만)?|에)")
EDITOR = re.compile(r"수정|편집|변경|바꾸|바꿀|바꿔")
ROLE_NAMES = r"관리자|운영자|담당자|직원|고객|회원|책임자|사서|점주"
ROLE_ONLY = re.compile(r"(" + ROLE_NAMES + r")만")
ADDED_ROLE = re.compile(r"(관리자|운영자|담당자|직원|고객|회원)(?:도|까지)")
APPROVAL_REQUIRED = re.compile(r"승인\s*(?:이\s*완료된|을\s*받은|후|이후|을\s*받아야)")
BYPASS_APPROVAL = re.compile(r"승인\s*(?:을\s*받지\s*않고|을?\s*생략|없이)")
APPROVAL_REPORTED = re.compile(r"승인(?:을|이)?\s*(?:받았|완료됐|완료되었|되었|됐|한\s*뒤|하고)")
MULTI_CLAUSE = re.compile(r"그리고|또한|[.;!?]\s*\S")
CONDITION_GOALS = (
    re.compile(r"취소"), EDITOR, re.compile(r"등록|접수"), re.compile(r"조회|열람"),
)


def shared_target(request, text, action):
    prefix = text.partition(": ")[0] if ": " in text else ""
    ignored = {"방문", "시작", "접속", "시간", "조건", "예약자", "담당자", "승인", "현재",
               "계약", "규칙", "고객", "관리자", "사용자", "기존"}
    terms = set(re.findall(r"[가-힣]{2,}", request)) - ignored
    terms.update(word[:-1] for word in tuple(terms) if len(word) > 2 and word[-1] in "은는이가을를에도")
    return any(term in text and not action.search(term) and term not in ignored for term in terms) or (
        bool(prefix) and any(word in request for word in prefix.split() if len(word) > 1 and word not in ignored
                             and not action.search(word))
    )


def explicit_scope_condition(request, evidence):
    """Return the selected evidence and a narrowly supported business interpretation."""
    request = condition_request(request)
    if MULTI_CLAUSE.search(request):
        return None
    operation_text = re.sub(r"(?:바꿔|변경해)\s*주세요[.!]?\s*$", "", request)
    matched = [action for action in CONDITION_GOALS if action.search(operation_text)]
    if not matched and EDITOR.search(request):
        matched = [EDITOR]
    if len(matched) != 1:
        return None
    action = matched[0]
    event = event_name(request)
    clauses = [row for row in evidence if (row["scope"] in {"included", "condition"}
               and action.search(row["text"]) and (shared_target(request, row["text"], action)
                   or (event and re.search(rf"{event}\s*{DURATION}", row["text"]))))]
    if len(clauses) != 1:
        return None
    row = clauses[0]
    text = row["text"]
    if APPROVAL_REQUIRED.search(text):
        if BYPASS_APPROVAL.search(request) and not DEFECT.search(BYPASS_APPROVAL.sub("", request)) and WINDOW_REQUEST.search(request):
            return row, "approval_change"
        if DEFECT.search(request) and not APPROVAL_REPORTED.search(request):
            return row, "approval_unknown"

    original_role, requested_role = ROLE_ONLY.search(text), ADDED_ROLE.search(request)
    if original_role and requested_role and original_role[1] != requested_role[1] and WINDOW_REQUEST.search(request):
        return row, "role_change"
    if original_role and DEFECT.search(request) and not re.search(ROLE_NAMES, request):
        return row, "role_unknown"

    targets = REQUESTED_TIME.findall(request)
    bounds = applicable_window(text)
    if (len(targets) == 1 and len(DURATION_MATCH.findall(request)) == 1 and bounds and event and event == event_name(text)
            and not event_mismatch(request, text) and not OTHER_REQUEST.search(request) and not OTHER_RULE.search(text)
            and not any(other is not row and action.search(other["text"]) for other in evidence)
            and WINDOW_REQUEST.search(request) and not DEFECT.search(request) and not OTHER_ACTOR.search(request)):
        requested = minutes(*targets[0])
        minimum, maximum = bounds
        if requested < minimum or (maximum is not None and requested > maximum):
            return row, "window_extension"
        if maximum is None and requested > minimum and DEADLINE.search(request) and re.search(
                r"바꿔|변경해|단축|줄여", request):
            return row, "window_restriction"
    return None


def window_message(request, row, rule):
    if row is None:
        return "문제가 발생했을 때 기준 시각까지 얼마나 남았는지 확인해 주세요."
    limit = DEADLINE.search(row["text"])
    proposed = REQUESTED_TIME.search(request) if rule.startswith("window_") else REPORTED.search(request)
    event = event_name(row["text"]) or "기준 시각"
    when = f"{event} {limit[1]}{limit[2]} 전까지"
    if interval := RANGE.search(row["text"]):
        when = f"{event} {interval[1]}{interval[2]} 전부터 {limit[1]}{limit[2]} 전까지"
    action = "직접 취소할" if re.search("직접[^,]{0,12}취소", row["text"]) else "해당 작업을 할"
    agreed = f"현재 계약에서는 {when} {action} 수 있습니다."
    if rule == "missing_time" or not proposed:
        return f"{agreed} 문제가 발생한 시각을 확인해 주세요."
    value = f"{proposed[1]}{proposed[2]} 전"
    if rule.startswith("window_"):
        return f"{agreed} 요청한 {value}까지로 기한을 바꾸려면 양쪽의 합의가 필요합니다."
    if rule == "outside_time":
        return f"{agreed} 신고한 {value}은 허용 시간 밖입니다."
    return (f"{agreed} 신고한 {value}은 허용 시간 안이므로 "
            "기존 기능이 동작하지 않은 원인을 확인해 주세요.")
