"""Convert fully stated input, action, qualifier and result into one grounded card.

These are surface forms, not default business rules. All variable fields come
from the same request. Partial matches and independent clauses must fall through
to the ordinary intake, including its exclusion and conflict checks.
"""
import re

from app.consult_brief import object_form
from app.consult_composition import suffix
from app.consult_operands import UNSAFE


_COUNTER = r"(?:[1-9][0-9]{0,4}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)"
_CAP = r"(?:까지만|까지|만|이하)"
_WANT = r"(?:싶어요|싶습니다|싶네요)"
_ASK = r"(?:주세요|줘요|주면 좋겠어요|주셨으면 좋겠어요|주시면 좋겠습니다)"
_SEE = rf"(?:보여 ?{_ASK}|표시해 ?{_ASK}|보여 주고 {_WANT}|(?:보였으면|나왔으면|보이면) (?:해요|좋겠어요|합니다))"
_PICK = rf"(?:(?:고르|선택하)(?:게|도록) 해 ?{_ASK}|(?:고를|선택할) 수 (?:있게 해 ?{_ASK}|있어야 (?:해요|합니다)))"
_SUBJECT = r"(?:(?P<who>[가-힣]{2,12}[이가]|제가|내가) )?"
_LIMITED = re.compile(
    r"제외|정정|아니|말고|빼 ?주|빼고|없|않|금지|무관|제한하지|필요 없|선택적|비밀번호|예산|견적|납품일|"
    r"또는|거나|혹은|대신|다만|예외|이상|미만|초과|(?:^| )(?:못|안|단|딱|대략|약|오직|사실|아니요) |"
    r"(?<!까)지만 |[^\s가-힣a-zA-Z0-9.]")
_UNDECIDED = re.compile(r"미정|보류|고민|정하지|못 정|나중에|아직|무엇|어떨|모르겠")
_NON_NOUN = re.compile(r"(?:이거|저거|그거|우리|일단|그것|그리고|누구|어떤|제가|여기에|거기에|따로|함께|먼저|그럼|아직|혹시|너무|그냥)(?: |$)|"
                       r"(?:에서|이고|이면|하면|까지|만|부터|에게|한테|거나|는데|하려고|한 뒤|할 때|해야|싶어)(?: |$)")


def _actor(who):
    return "사용자가" if not who or who in ("제가", "내가") else who


def _noun(value):
    return bool(re.fullmatch(r"[\w]{1,15}(?: [\w]{1,15}){0,3}", value)
                and not _NON_NOUN.search(value))


def _choice(text):
    # A per-person bound applies to the choice, never to the entire catalogue.
    m = re.fullmatch(
        rf"(?P<actor>[가-힣]{{1,12}}?)(?P<scope> (?:한|1) ?(?:명|사람)(?:이|당)|마다|별로|당|[이가]) "
        rf"(?P<choice>[\w ]{{1,26}}?)[을를] (?P<cap>(?:최대 )?{_COUNTER} ?[가-힣]{{1,5}}?{_CAP}) {_PICK}", text)
    if m and _noun(m["choice"]) and _noun(m["actor"]) and not re.search(r"누구|누가|전체|그룹별|모든", m["actor"]):
        who = m["actor"]
        if who in ("제", "내"):
            who = "사용자"
        bound = m["scope"] not in ("이", "가")
        actor = who + "마다" if bound else suffix(who, "이가")
        return (f"{who}{'별' if bound else ''} {m['choice']} 선택 한도",
                f"{actor} {object_form(m['choice'])} {m['cap']} 선택할 수 있습니다.", "")
    m = re.fullmatch(
        rf"(?P<one>한 |1 )?([가-힣]{{1,12}}?)(에|마다|당|별로) (?:최대 )?({_COUNTER} ?명)(?:까지만|까지|이하) "
        rf"(신청|접수|예약|참가|참여|등록)할 수 (?:있도록 해 ?{_ASK}|있게 해 ?{_ASK}|있어야 (?:해요|합니다))", text)
    if m and (m["one"] or m[3] != "에") and _noun(m[2]):
        return (f"{m[2]}별 {m[5]} 인원 제한",
                f"{m[2]}마다 최대 {m[4]}까지 {m[5]}할 수 있습니다.", "")
    return None


def _elapsed(text):
    # Keep each event (including a compound event) rather than inferring a
    # different start or endpoint, a clock time, or automatic tracking.
    m = re.fullmatch(
        rf"(?P<start>[가-힣 ]{{2,32}}? 때)(?:랑|하고|와| 및) (?P<end>[가-힣 ]{{2,38}}? 때) "
        rf"(?:각각 |따로 )?(?:시각|시간)을 (?:찍|기록하|남기|입력하)고 {_WANT}\. "
        rf"(?:(?:그럼|그러면|그렇게 하면) )?몇 (초|분|시간) (?:걸렸는지|걸리는지|지났는지) "
        rf"(바로 |즉시 )?(?:알 수 있잖아요|보고 {_WANT}|확인하고 {_WANT}|{_SEE})", text)
    if m and m["start"] != m["end"]:
        return ("시각 기록 및 경과 시간 계산",
                f"{m['start']}와 {m['end']}의 시각을 각각 기록합니다. "
                f"두 시각 사이에 걸린 시간을 {m[3]} 단위로 {m[4] or ''}표시합니다.", "")
    return None


def _total(text):
    # Separate the measure the customer can change from the event which
    # determines when the total becomes visible. Neither implies a payment API.
    m = re.fullmatch(
        _SUBJECT + r"(?P<when>[가-힣]{1,12}할 때 )?(?P<object>[\w ]{1,24}?)[을를] "
        r"몇 (?P<unit>[가-힣]{1,6}) (?:살지|신청할지|주문할지|구매할지|빌릴지|고를지) "
        r"(?P<input>고르면|선택하면|입력하면|정하면) (?P<event>[가-힣]{1,12}) (?P<edge>전|후)에 "
        rf"(?:총 얼마인지|총액을|합계 금액을|총금액을|총 금액을) (?P<speed>먼저 |바로 )?{_SEE}", text)
    if m and _noun(m["object"]):
        verb = "선택하면" if m["input"] == "고르면" else m["input"]
        return (f"{m['object']} 수량별 합계 금액 표시",
                f"{_actor(m['who'])} {m['when'] or ''}{m['object']} 수량을 {m['unit']} 단위로 {verb} "
                f"{m['event']} {m['edge']}에 합계 금액을 {m['speed'] or ''}표시합니다.", "")
    return None


def _rate(text):
    # A *repeated* fee name and unit are required to bind the rate to the
    # calculation. A project budget alone must never serve as a unit charge.
    m = re.fullmatch(
        r"(?P<fee>[가-힣]{1,10}(?:비|료|요금))[은는] (?:한 |1 )?(?P<unit>시간|분|일|개월|개|장)(?:에|당) "
        r"(?P<cost>[1-9][\d]{0,8} ?(?:만|천|백)? ?원)(?:입니다|이에요|예요)\. "
        + _SUBJECT + r"(?P<measure>[\w ]{0,16}?(?P=unit))[을를] (고르면|선택하면|입력하면) "
        rf"(?:그 (?P=unit)만큼 |그만큼 )?(?P=fee)[을를] 계산해 ?{_ASK}", text)
    if m and _noun(m["measure"]):
        verb = "입력" if m[6] == "입력하면" else "선택"
        return (f"{m['measure']}에 따른 {m['fee']} 계산",
                f"{_actor(m['who'])} {object_form(m['measure'])} {verb}하면 "
                f"{m['unit']}당 {object_form(m['cost'])} 적용해 {object_form(m['fee'])} 계산합니다.", "")
    return None


def _relation(text):
    m = re.fullmatch(
        rf"(?:우리 |저희 )?([\w ]{{1,24}}?)[을를] (?:소개|안내)하는 (페이지|홈페이지|화면|사이트|웹사이트)[을를이가] "
        rf"(?:부탁드리려고요|필요해요|원해요|만들고 {_WANT})\. "
        rf"([\w]{{1,12}}?)(?:마다|별로) ([\w ]{{1,26}}?)[을를] {_SEE}", text)
    if m and m[1].split()[-1] == m[3] and _noun(m[1]) and _noun(m[4]):
        return (f"{m[1]}별 {m[4]} 안내",
                f"{m[1]} 소개 {m[2]}에서 {m[3]}마다 {object_form(m[4])} 표시합니다.", "")
    return None


def _suggest(text):
    m = re.fullmatch(
        _SUBJECT + r"([\w ]{1,26}?)[을를] (?:입력하면|적으면|쓰면|넣으면) "
        rf"(?:거기에|여기에|그에|이에|해당 조건에) (?:맞는|알맞은|어울리는) ([\w ]{{1,26}}?)[을를] 추천해 ?{_ASK}", text)
    if m and _noun(m[2]) and _noun(m[3]):
        return (f"{m[2]}에 맞는 {m[3]} 추천",
                f"{_actor(m['who'])} {object_form(m[2])} 입력하면 그에 맞는 {object_form(m[3])} 추천 결과로 표시합니다.", "")
    return None


def _note(text):
    # Historical difficulties can explain the intent. They are not required
    # data fields or a filter on the requested records.
    history, _, request = text.rpartition(". ")
    if _LIMITED.search(request) or (history and (
            not re.fullmatch(r"[가-힣 ]{1,95}?(?:생각이 안 나|기억이 안 나|잊어버|자꾸 까먹|헷갈려)[가-힣]{0,10}", history)
            or _LIMITED.search(history.replace("이 안 나", "이 나"))
            or re.search(r"필수|싶|해 ?주|필요|해야|좋겠|원해|정해|만 |저장|등록|기록|로그인|회원|공개|공유", history))):
        return None
    m = re.fullmatch(_SUBJECT + r"([\w ]{1,20}?)(?:이?랑|하고|와|과| 및) ([\w ]{1,22}?)[을를] "
                     rf"([가-힣]{{1,10}}?)(별로|마다) (?:함께 |같이 )?(?:남기|적|기록하|저장하)고 {_WANT}", request)
    if m and _noun(m[2]) and _noun(m[3]) and m[2] != m[3]:
        return (f"{m[4]}별 {m[2]} 및 {m[3]} 기록",
                f"{_actor(m['who'])} {m[4]}{m[5]} {suffix(m[2],'과와')} {object_form(m[3])} 함께 기록할 수 있습니다.", "")
    return None


def _notify(text):
    # A decision about an extra attachment is independent of the delivery
    # channel and the requested recipient. Neither may become optional.
    main, _, extra = text.partition(". ")
    if _UNDECIDED.search(main) or _LIMITED.search(main):
        return None
    m = re.fullmatch(
        rf"(?P<event>[\w ]{{1,26}}?[이가]) (?P<state>다 됐으|다 되|완료되|끝나|준비되|도착하|접수되|시작되)면 "
        rf"(?P<to>[\w ]{{1,16}}?)(?:에게|한테) (?P<way>문자|이메일|메일|알림|메시지|카톡)(?:으)?로 알려 ?{_ASK}", main)
    if not m or not _noun(m["event"][:-1]) or not _noun(m["to"]):
        return None
    pending = ""
    if extra:
        held = re.fullmatch(
            r"([\w ]{1,16}?)(?:도|을|를) (?:같이|함께) (?:보낼지|첨부할지|보내면 좋을지)(?:는|도)? "
            r"(?:(?:고민(?:은)? 되는데|생각 중인데) (?:그건 )?)?(?:아직 )?"
            r"(?:미정입니다|미정이에요|미정이예요|고민 중이에요|정하지 않았어요|보류입니다)", extra)
        if not held or not _noun(held[1]) or _LIMITED.search(held[1]):
            return None
        pending = f"{m['way']} 발송 시 {held[1]} 동봉"
    condition = "다 되" if m["state"] == "다 됐으" else m["state"]
    event = m["event"]
    if condition == "다 되" and re.match(r"맡긴 |의뢰한 ", event):
        condition = "완료되"
        event = event[:-1] + "에 대한 작업이"
    channel = m["way"]
    via = "으로" if channel.endswith(("톡", "림")) else "로"
    return (f"{m['event'][:-1]} 상태 {channel} 안내",
            f"{event} {condition}면 {m['to']}에게 {channel}{via} 알려 줍니다.", pending)


def grounded_action(text):
    if not text or len(text) > 240 or UNSAFE.search(text):
        return None
    parsers = (_notify,) if _UNDECIDED.search(text) else (_choice, _elapsed, _total, _rate, _relation, _suggest, _note, _notify)
    if _LIMITED.search(text):
        parsers = (_notify,) if _UNDECIDED.search(text) else (_note,)
    for parse in parsers:
        if card := parse(text):
            if len(card[0]) <= 46 and len(card[1]) <= 230 and len(card[2]) <= 46:
                return card
    return None
