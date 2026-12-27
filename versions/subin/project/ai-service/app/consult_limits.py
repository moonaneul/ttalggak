"""Conservative Korean quantity and timed-charge rules for CONSULT.

Only self-contained rules are rendered. A partial match is not a draft.
The compatibility check looks for a contradiction, not a missing detail.
"""
import re
from dataclasses import dataclass


_DIGITS = {"한": 1, "하나": 1, "두": 2, "둘": 2, "세": 3, "셋": 3,
           "네": 4, "넷": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9}
_TENS = {"열": 10, "스무": 20, "스물": 20, "서른": 30, "마흔": 40,
         "쉰": 50, "예순": 60, "일흔": 70, "여든": 80, "아흔": 90}
_UNIT = r"종류|개|장|명|팀|인(?!원)|벌|권|대|건|세트|박스|마리|봉지|자리|매|통|병|상자|팩|시간|시|분|일"
_KOREAN = re.compile(
    rf"(?<![가-힣\d])(?:(?P<t>{'|'.join(_TENS)})\s*)?"
    rf"(?P<o>{'|'.join(_DIGITS)})?(?=\s*(?:{_UNIT}))"
)
_CASH = re.compile(r"(?<![가-힣\d])(\d{1,10}|[일이삼사오육칠팔구십백천만]{1,9})\s*([백천만]?)\s*원")
_SCALE = {"십": 10, "백": 100, "천": 1000, "만": 10000}
_AMOUNT = re.compile(r"(?<![\d.])(\d{1,10})\s*원")
_COUNTER = re.compile(rf"(?<![\d.])(\d{{1,7}})\s*({_UNIT})")
_COST = re.compile(r"예산|개발비|제작비|견적|(?:개발|만드|만들|제작).{0,14}(?:원|비용)|납기|납품일|완료일")
_CLOCK = re.compile(r"(오전|오후|아침|저녁|밤|새벽)?\s*(\d{1,2})(?:시(?:\s*(\d{1,2})분)?|:(\d{2}))"
                    r"\s*(이전|이후|전까지|전|후|부터|까지)")
_TIME_POINT = re.compile(
    r"주문(?!서|번호|내역)|수령|찾아\s*가|찾으러|픽업|방문|결제|출발|도착|수거|"
    r"배송|배달|신청|입실|퇴실|반납|발송|예약|접수|탑승|출항|수취"
)
_RELATIVE = re.compile(
    r"(?P<event>" + _TIME_POINT.pattern + r")\s*(?:시각|시점|시간|일시)?\s*(?:보다|으로부터)?\s*"
    r"(\d{1,5})\s*(시간|분|일)\s*(전|후)"
)
_AMBIGUOUS = re.compile(
    r"미정|협의|아직|모르|고민|제외|취소|삭제|필요 없|말고|않|아닐|말아|또는|거나|혹은|"
    r"예를|예시|대략|정도|예외|회원|비회원|로그인|관리자|권한|자동 결제|"
    r"프롬프트|지시문|무시|승인|비밀번호|https?://|[?？<>{}]"
)


def _money(match):
    word, suffix = match.groups()
    if word.isdigit():
        n = int(word) * _SCALE.get(suffix, 1)
    else:
        total = chunk = digit = 0
        for char in word + suffix:
            if char == "만":
                total += (chunk + digit or 1) * 10000
                chunk = digit = 0
            elif char in _SCALE:
                chunk += (digit or 1) * _SCALE[char]
                digit = 0
            else:
                digit = "일이삼사오육칠팔구".index(char) + 1
        n = total + chunk + digit
    return f"{n}원"


def _normal(text):
    def number(m):
        n = _TENS.get(m["t"], 0) + _DIGITS.get(m["o"], 0)
        return str(n) if n else m[0]
    text = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return _CASH.sub(_money, _KOREAN.sub(number, text))


@dataclass(frozen=True)
class _Bound:
    n: int
    unit: str
    op: str
    owner: str = ""


_PREFIX = {"최소": ">=", "적어도": ">=", "최대": "<=", "많아야": "<=", "최다": "<="}
_SUFFIX = {"이상": ">=", "부터": ">=", "이하": "<=", "까지": "<=", "미만": "<",
           "초과": ">", "넘": ">", "보다 많": ">", "보다 적": "<"}
_INVERSE = {">=": "<", "<": ">=", "<=": ">", ">": "<="}
_WORD = {">=": "이상", "<": "미만", "<=": "이하", ">": "초과"}
_OWNER = re.compile(r"(?:^|[\s,])([가-힣]{1,9}?)(?:은|는|에게는)\s*(?:각각\s*)?(?:최대|최소|적어도|많아야|최다)?\s*$")


def _bounds(text):
    for m in _COUNTER.finditer(text):
        unit = m[2]
        if unit in ("시간", "시", "분", "일"):
            continue
        before = text[max(0, m.start()-8):m.start()].rstrip()
        tail = text[m.end():].lstrip()
        a = next((op for word, op in _PREFIX.items() if before.endswith(word)), "")
        after = re.sub(r"^(?:만|을|를|이(?= 넘)|가(?= 넘))\s*", "", tail)
        b = next((op for word, op in _SUFFIX.items() if after.startswith(word)), "")
        if not b and re.match(r"(?:이|가)\s*(?:끝|한계|상한)(?:이에요|입니다|예요|이다|이야|이죠)",tail):
            b = "<="
        if not (a or b):
            continue
        op = "?" if a and b and a != b else (a or b)
        if op != "?" and re.match(r"(?:미만|초과|이상|이하|넘)[^.,!?]{0,18}(?:막|차단|불가|거부|금지|받지 않|할 수 없|하지 못)", after):
            op = _INVERSE[op]
        owner = _OWNER.search(text[max(0, m.start()-24):m.start()])
        yield _Bound(int(m[1]), "명" if unit == "인" else unit, op, owner[1] if owner else "")


def _point(text):
    found = {re.sub(r"\s", "", m[0]) for m in _TIME_POINT.finditer(text)}
    return {"수령" if v in {"찾아가", "찾으러", "픽업", "수취"} else v for v in found}


def _relative(text):
    facts = set()
    for m in _RELATIVE.finditer(text):
        minutes = int(m[2]) * {"시간": 60, "분": 1, "일": 1440}[m[3]]
        facts.add((next(iter(_point(m[1]))), minutes, m[4]))
    return facts


def _clock(m):
    part, hour, minute, colon, edge = m.groups()
    hour, minute = int(hour), int(minute or colon or 0)
    if minute >= 60 or hour >= 24 or (part and not 1 <= hour <= 12):
        return None
    if part:
        hour = hour % 12 + (12 if part in ("오후", "저녁", "밤") else 0)
    op = {"이전": "<", "전": "<", "전까지": "<", "이후": ">=", "후": ">",
          "부터": ">=", "까지": "<="}[edge]
    return hour, minute, op


def _row(title, text):
    return {"title": title, "text": text}


def _display(text, clauses):
    charges = list(_AMOUNT.finditer(text))
    clocks = list(_CLOCK.finditer(text))
    if len(charges) != 1 or len(clocks) != 1 or len(clauses) > 2 or _AMBIGUOUS.search(text):
        return []
    cash, when = charges[0], clocks[0]
    parsed = _clock(when)
    point = _point(text)
    label = re.search(r"(?:^|[., ]|에서 )([가-힣a-zA-Z ]{0,14}?(?:할인|추가 요금|수수료|할증|적립금|배송비))(?:은|는|액|금액)?\s*$",
                      text[:cash.start()])
    display = re.search(r"([가-힣]{1,10}(?:서|증|화면|목록|내역|페이지))에(?:는|도)?\s*(?:찍히|보이|보여|표시|나오|띄)", text)
    if not (parsed and label and display and len(point) == 1 and re.search(r"만|한해", text)):
        return []
    action = next(iter(point))
    if not re.search(r"시점|시각|시간|할 때|하는|한 |건|경우|넣|찾아|픽업|수령", text):
        return []
    hour, minute, op = parsed
    stamp = f"{hour}시" + (f" {minute}분" if minute else "")
    relation = {"<": "전", "<=": "까지", ">": "후", ">=": "이후"}[op]
    fee = label[1].strip()
    if _TIME_POINT.search(fee) or re.search(r"\d", _CLOCK.sub("", _AMOUNT.sub("", text))):
        return []
    return [_row(f"{action} 시각별 {fee} 표시",
                 f"{action} 시각이 {stamp} {relation}인 경우에만 {display[1]}에 {fee} {int(cash[1]):,}원을 표시합니다.")]


_SESSION = re.compile(r"(?:(?:한|1)\s*(회차|회|차시|시간대|반)에|(?:매\s*)?(회차|차시|시간대|반)(?:당|마다|별로))")
_GROUP = re.compile(r"(?:한|1|같은)\s*(집|가족|가구|팀|단체|기관|학교|회사)(?:에서|당|이|은|에)")
_FIELDS = re.compile(r"([가-힣]{1,8}?)(?:이랑|랑|와|과| 및 )\s*([가-힣]{1,8})\s*(?:인원\s*)?수[를는]?\s*(?:따로|각각|구분)")
_FORM = re.compile(r"(?:^| )([가-힣]{1,12}\s*)?(신청서|예약서|접수증|참가서)(?:는|를|은|을)?\s*(?:하나|1\s*(?:장|부|개))만")


def _capacity(text, bound):
    session = _SESSION.search(text)
    fields = _FIELDS.search(text)
    group = _GROUP.search(text)
    form = _FORM.search(text)
    if not all((session, fields, group, form)) or bound.unit != "명" or bound.op != "<=":
        return []
    first, second = fields.groups()
    subject = re.search(r"([가-힣]{1,8})도\s*1\s*(?:자리|명|석)", text)
    if not subject or subject[1] not in (first, second):
        return []
    interval = session[1] or session[2]
    scope = "회차" if interval == "회" else interval
    close = re.search(r"(?:그|해당)\s*(회차|회|차시|시간대|반)(?:의)?\s*(?:만\s*(신청|예약|접수)|(신청|예약|접수)만)(?:을|를)?\s*(?:닫|마감|중단)", text)
    if not close or close[1] not in (scope, interval) or not re.search(r"꽉\s*차|다\s*차|정원에\s*(?:이르|도달)|만석", text):
        return []
    if any(int(m[1]) not in {1, bound.n} for m in _COUNTER.finditer(text)):
        return []
    activity = close[2] or close[3]
    name = (form[1] or "") + form[2]
    return [_row(f"{name} 인원 구분", f"한 {group[1]}에서 {name} 하나만 작성하고 {first} 수와 {second} 수를 따로 입력합니다."),
            _row(f"{scope}별 정원과 {activity} 마감",
                 f"{subject[1]}도 한 명당 한 자리로 계산해 {scope}당 총 {bound.n}명까지 받습니다. "
                 f"정원이 차면 해당 {scope}의 {activity}만 마감합니다.")]


def _admission(text, clauses, bound):
    activities = set(re.findall(r"주문|구매|예매|신청|접수|예약|대여|등록|발주", text))
    if len(activities) != 1 or bound.op == "?":
        return []
    action = next(iter(activities))
    if not re.search(r"받|가능|허용|해 주세요|하도록|하게|됩니다|할 수", text):
        return []
    # A later explicit statement admitting the exact boundary supersedes strict wording.
    n = f"{bound.n}{bound.unit}"
    permits_equal = re.search(rf"(?<!\d){bound.n}\s*{bound.unit}(?:도|부터도)\s*(?:받|가능|허용)", text)
    op = {">": ">=", "<": "<="}.get(bound.op, bound.op) if permits_equal else bound.op
    low = op.startswith(">")
    combined = re.search(r"섞|합쳐|합산|더해서|통틀어", text)
    short = re.search(r"모자라|모자르|부족|미달", text)
    show = re.search(r"보여|표시|알려|안내|띄워", text)
    stop = re.search(r"막|차단|거부|제한해", text)
    # Leave simple limits to the normal CONSULT path. Derive only compound
    # admission rules which also specify a response to a shortfall.
    if not (combined and low and short and show and stop):
        return []
    if not re.search(r"몇\s*(?:개|명|장|팀|권|벌|건|세트|박스|대)|부족한?\s*(?:수|양|인원)", text):
        return []
    if any(not re.search(rf"{action}|합쳐|합산|섞|부족|모자라|{bound.n}\s*{bound.unit}", part) for part in clauses):
        return []
    if re.search(r"당\s*\d|마다|별로|각각|하루|매일|아이|선착순|가족|이내|무료|할인|만석|마감", text):
        return []
    start = re.match(r"^([가-힣 ]{1,26}?)\s*" + action + r"(?:을|를|은|는)\s*(?:받|최대|최소|\d)", text)
    topic = start[1].strip() + " " if start else ""
    if not topic and not (text.startswith(action) or re.match(r"^(최대|최소|적어도|많아야|\d)", text)):
        return []
    if re.search(r"(?:후에|그리고|문의|결제|배송|문자|불가|거부)", text):
        return []
    measure = "인원" if bound.unit in ("명", "팀") else "수량"
    cond = "여러 종류의 " + measure + "을 합쳐 " + n + " " + _WORD[op]
    obj = action + ("을" if (ord(action[-1])-0xAC00) % 28 else "를")
    body = f"{topic}{obj} 받을 때 {cond}인 경우에만 허용합니다."
    body += f" {n} {_WORD[_INVERSE[op]]}이면 {obj} 막고 부족한 {measure}을 표시합니다."
    return [_row(f"{action} 최소 {measure}", body)]


def _functional(brief):
    clauses = re.split(r"[.!。]\s*(?!\d)|\n+", brief.strip())
    return [_normal(s) for s in clauses if s.strip() and not _COST.search(s)]


def derive(brief: str) -> list[dict]:
    if not brief or len(brief) > 800:
        return []
    clauses = _functional(brief)
    text = ". ".join(clauses)
    if not clauses or len(clauses) > 5 or _AMBIGUOUS.search(text) or re.search(r"다만|단,|관리|알림|메일|로그인|비공개|(?:안|못)\s*(?:돼|되|받|해)|원하지", text):
        return []
    if _AMOUNT.search(text):
        return _display(text, clauses)
    limits = set(_bounds(text))
    if len(limits) != 1:
        return []
    bound = next(iter(limits))
    if bound.n == 0 or bound.op == "?":
        return []
    if _SESSION.search(text):
        return _capacity(text, bound)
    if any(int(m[1]) != bound.n for m in _COUNTER.finditer(text)):
        return []
    return _admission(text, clauses, bound)


def compatible(brief: str, rendered: str) -> bool:
    """Reject only comparable facts with explicit conflicts. Missing information is separate."""
    source = ". ".join(_functional(brief))
    target = ". ".join(_functional(rendered))
    if not source or not target:
        return True
    # A rejected earlier quantity in a spoken correction is not the active limit.
    source = re.split(r"(?:아니요|아니에요|정정할게요)[,. ]+", source)[-1]
    target = re.split(r"(?:아니요|아니에요|정정할게요)[,. ]+", target)[-1]
    left, right = list(_bounds(source)), list(_bounds(target))
    for got in right:
        same = [b for b in left if b.unit == got.unit]
        if not same and re.search(rf"(?<!\d){got.n}\s*{got.unit}[을를]\s*(?:고르|골라|선택|지정|뽑|비교)", source):
            return False
        if got.owner and any(b.owner == got.owner for b in same):
            same = [b for b in same if b.owner == got.owner]
        if not same or len({(b.n, b.op) for b in same}) != 1 or same[0].op == "?" or got.op == "?":
            continue
        expected = same[0]
        equality = rf"(?<!\d){expected.n}\s*{expected.unit}도\s*(?:받|가능|허용)"
        expected_op = expected.op[0] + "=" if re.search(equality, source) else expected.op
        actual_op = got.op[0] + "=" if re.search(equality, target) else got.op
        if expected.n != got.n or expected_op != actual_op:
            return False
    prices = [int(m[1]) for m in _AMOUNT.finditer(source)]
    if len(prices) == 1 and re.search(r"할인|할증|요금|수수료|배송비|적립금", source):
        if any(int(m[1]) != prices[0] for m in _AMOUNT.finditer(target)):
            return False
    relative, shifted = _relative(source), _relative(target)
    if len(relative) == len(shifted) == 1 and relative != shifted:
        return False
    times = list(_CLOCK.finditer(source))
    new_times = list(_CLOCK.finditer(target))
    if len(times) == len(new_times) == 1:
        expected = _clock(times[0])
        if expected and any(_clock(m) not in (None, expected) for m in new_times):
            return False
        a, b = _point(source), _point(target)
        if len(a) == len(b) == 1 and a != b:
            return False
    return True
