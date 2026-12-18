"""Resolve who performs each action in a complete request.

Only accept linked clauses whose actors, conditions and restrictions are
accounted for. A restriction on the reader is distinct from a restriction on
what a reader may do. A negative filter is distinct from excluding a feature.
"""
import re

from app.consult_brief import object_form
from app.consult_intent import DANGER, TOPIC
from app.consult_scope_list import UNSAFE, subject


_NOUN = r"[가-힣]{1,12}(?: [가-힣]{1,12}){0,2}"
_ROLE = r"[가-힣]{1,10}"
_AUTHOR = rf"(?:제가|내가|저는|나는|{_ROLE}[이가은는])"
_WANT = r"(?:싶어요|싶습니다|싶네요)"
_REQUIRED = r"(?:해요|합니다|돼요|됩니다)"
_REQUEST = r"(?:해 ?주세요|해 주시면 좋겠어요)"
_REJECT = re.compile(
    r"제외|취소|정정|빼고|빼 ?주|말고|아니라|아닌|금지|필요 ?없|보류|무관|불가|불필요|비밀번호|납기"
    r"|(?:^| )(?:단|다만|만약|대신|예외|일부|먼저|아마|가령|최대|최소|오직|딱|안|못|아니|그냥) "
    r"|[^\s가-힣0-9.,‘’“”'\"]")
_NOT_NOUN = re.compile(
    r"아직|미정|고민|모르|미확정|필수|선택적|제한|빼|않|없|(?:^| )(?:그|저|내|제|이|직접|그런|어떤|제가|내가)(?: |$)"
    r"|(?:만|거나|하고|도록|하려고|해야|할지|까지|대신|만은|에게|부터|에서|외에|외에는|이면|라면|하면|지만)(?: |$)"
    r"|(?:[가-힣]{2,}[와과]|이랑|및|또는|그리고) "
    r"|(?:^| )(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열) ?(?:번|편|개|장|건|명|곳)(?:씩|만)?(?: |$)")


def _plain(*names):
    return all(name and not _NOT_NOUN.search(name) for name in names)


def _author(phrase):
    """Accept subject-first or object-first word order, preserving provenance."""
    pair = (re.fullmatch(rf"(?P<item>.+)[을를] (?P<actor>{_AUTHOR})", phrase)
            or re.fullmatch(rf"(?P<actor>{_AUTHOR}) (?P<item>.+)[을를]", phrase))
    if not pair:
        return None
    item = re.fullmatch(
        rf"(?:(?:(?P<source>{_ROLE})[이가] )?(?P<created>(?:직접 )?[가-힣]{{0,9}}"
        rf"(?:주신|준|찍은|만든|그린|쓴|한|낸|올린|남긴|작성한)) )?(?P<name>{_NOUN})", pair["item"])
    if not item or not _plain(item["name"]) or (item["source"] and not _plain(item["source"])):
        return None
    if item["created"] and _NOT_NOUN.search(item["created"].removeprefix("직접 ")):
        return None
    if pair["actor"] in {"제가", "내가", "저는", "나는"}:
        actor = "제작자" if item["created"] and not item["source"] else "의뢰인"
    else:
        actor = pair["actor"][:-1]
        if not _plain(actor):
            return None
    return actor, pair["item"], item["name"]


def _publish(text):
    m = re.fullmatch(
        r"(?P<phrase>[가-힣 ]{3,72}?) (?:(?P<count>(?:한|두|세|네|다섯|[1-9]\d{0,2}) ?"
        r"(?:편|개|장|건|부|곡|권|줄)씩) )?"
        rf"(?:(?P<verb>올리|게시하|등록하)(?:고 {_WANT}\. |고,? |면,? |고요\. )"
        rf"|(?P<can>올릴|게시할|등록할) 수 (?:있어야 {_REQUIRED}|있으면 좋겠어요)\. "
        r"|(?P<state>등록합니다|올립니다|게시합니다)\. )"
        r"(?P<access>[가-힣 ]{5,80})", text)
    if not m or not (post := _author(m["phrase"])):
        return None
    actor, item, name = post
    access = re.fullmatch(
        rf"(?P<reader>{_ROLE}?)(?P<who>만[이은]?|[은는이가]) "
        rf"(?:(?:해당 |등록된 |게시된 )?(?P<target>{_NOUN})[을를] )?"
        r"(?:(?P<read>읽을|볼|조회할|열람할|확인할) 수 "
        rf"(?:있(?:었)?으면 (?:좋겠어요|좋겠습니다|해요|합니다)|있어야 {_REQUIRED}|있게 {_REQUEST}|있습니다)"
        rf"|(?P<only>보기|읽기|조회|열람|확인)만 (?:하면 {_REQUIRED}|할 수 있으면 좋겠어요|가능합니다|가능해야 {_REQUIRED}))",
        m["access"])
    if not access or not _plain(access["reader"]):
        return None
    target = access["target"]
    if target and not (target == name or name.endswith(" " + target)):
        return None
    reader = access["reader"]
    exclusive = access["who"].startswith("만")
    if reader == actor or (exclusive and access["only"]):
        return None
    verb = m["verb"] or m["can"] or m["state"]
    # An upload followed by a review does not imply public publication.
    action = "게시" if verb.startswith("게시") or (verb.startswith("올") and exclusive) else "등록"
    number = m["count"] + " " if m["count"] else ""
    first = f"{subject(actor)} {object_form(item)} {number}{action}"
    if access["only"]:
        title = f"{name} {action} 및 열람 권한 제한"
        second = f"{reader}에게는 {action}된 {name}의 열람 권한만 부여합니다."
    elif exclusive:
        title = f"{name} {action} 및 열람 대상 제한"
        second = f"{reader}만 {action}된 {object_form(name)} {access['read']} 수 있습니다."
    else:
        return (f"{name} {action} 및 열람", f"{first}하면 {subject(reader)} "
                f"해당 {object_form(name.split()[-1])} {access['read']} 수 있습니다.", "")
    return title, first + "할 수 있습니다. " + second, ""


def _retained_label(text):
    """Retaining the row and displaying its state are both required."""
    m = re.fullmatch(
        rf"(?P<condition>{_ROLE}[이가] (?:없는|있는|부족한|소진된|남지 않은|끝난)) "
        rf"(?P<item>{_NOUN})[은는도] (?P<view>(?:{_ROLE} )?(?:목록|화면|리스트|게시판|페이지))에 "
        r"(?:그대로|계속) (?:두고|남겨 ?두고|유지하고),? "
        r"(?P<label>[가-힣]{1,10}?|‘[가-힣 ]{1,14}’|“[가-힣 ]{1,14}”|'[가-힣 ]{1,14}'|"
        r'"[가-힣 ]{1,14}")'
        r"(?:이?라고|으로|로) (?:표시해|보여|보이게 해) ?주세요", text)
    if not m:
        return None
    label = m["label"].strip("'\"‘’“” ")
    if not _plain(m["condition"].split()[0][:-1], m["item"], m["view"], label):
        return None
    return (f"{m['item']} 목록 유지 및 ‘{label}’ 표시",
            f"{m['condition']} {m['item']}도 {m['view']}에 그대로 남겨 두고, "
            f"해당 {m['item']}에 ‘{label}’ 표시를 붙입니다.", "")


def _check_and_notify(text):
    """Only the separate notification decision is open, not the status check."""
    actor = rf"(?P<actor>{_ROLE})[이가은는]"
    status = rf"(?P<event>{_NOUN})[이가] (?:끝났는지|완료됐는지|완료되었는지|끝난 건지)(?:를)?"
    first, sep, second = text.partition(". ")
    if not sep:
        return None
    required = (r"(?P<direct>직접 )?(?:확인|조회)(?:하는 (?:건|것은|기능은) "
                rf"(?:(?:꼭|반드시) 필요(?:해요|합니다)|필수(?:입니다|예요))|할 수 있어야 {_REQUIRED})")
    check = (re.fullmatch(f"{status} {actor} {required}", first)
             or re.fullmatch(f"{actor} {status} {required}", first))
    notice = re.fullmatch(
        rf"(?P<channel>{_ROLE}?)(?:으로|로) (?:따로 |별도로 )?"
        r"(?:알려 ?줄|알릴|통지할|알림을 보낼|안내할)지(?:는|도)? (?:아직 )?"
        r"(?:모르겠(?:네요|어요|습니다)|미정(?:입니다|이에요)|결정하지 않았어요|고민 중입니다)", second)
    if not check or not notice or not _plain(check["event"], check["actor"], notice["channel"]):
        return None
    event = check["event"] + " 완료 여부"
    return (event + " 확인", f"{subject(check['actor'])} {object_form(event)} "
            f"{check['direct'] or ''}확인할 수 있어야 합니다.", notice["channel"] + " 알림 발송 여부")


def _filtered_records(text):
    m = re.fullmatch(
        rf"(?P<group>{_ROLE})(?:별로|별|마다) (?P<field>{_NOUN})[을를] "
        r"(?:기록하고|입력하고|적고|등록하고),? (?P<yet>아직 )?"
        r"(?P<verb>돌려 ?주|반납하|제출하|응답하|납부하|수령하|서명하|참여하)지 않은 "
        rf"(?P=group)만 (?:따로 |별도로 )?(?:보고|조회하고|확인하고) {_WANT}", text)
    if not m or not _plain(m["group"], m["field"]):
        return None
    group, field = m["group"], m["field"]
    action = "반납" if m["verb"].startswith("돌려") else m["verb"][:-1]
    return (f"{group}별 {field} 기록 및 미{action}자 조회",
            f"담당자는 {group}별로 {object_form(field)} 기록하고, "
            f"{m['yet'] or ''}{m['verb']}지 않은 {group}만 따로 조회할 수 있습니다.", "")


def _possession(text):
    m = re.fullmatch(
        rf"(?P<process>{_ROLE} )?(?P<step>신청|등록|예약)할 때 "
        rf"(?P<need>필요한|지정된|필요로 하는) (?P<item>{_NOUN})[이가] "
        r"(?:있는지,? 없는지|있는지 여부를|있는지와 없는지를) "
        rf"(?:고르게|선택하게) (?:하고 {_WANT}|{_REQUEST})", text)
    if not m or not _plain((m["process"] or "신청").strip(), m["item"]):
        return None
    step = (m["process"] or "") + m["step"]
    return (f"{step} 시 {m['item']} 보유 여부 선택",
            f"{step} 시 {m['step']}자가 {m['need']} {m['item']}의 보유 여부를 선택할 수 있습니다.", "")


def role_action(text, *, filter_only=False):
    if not text or len(text) > 310 or any(block.search(text) for block in (UNSAFE, DANGER, TOPIC, _REJECT)):
        return None
    options = (_filtered_records,) if filter_only else (
        _publish, _retained_label, _check_and_notify, _filtered_records, _possession)
    for parse in options:
        if row := parse(text):
            title, body, pending = row
            if (len(title) > 46 or len(body) > 280 or len(pending) > 46
                    or re.findall(r"\d+", text) != re.findall(r"\d+", body)):
                return None
            return row
    return None
