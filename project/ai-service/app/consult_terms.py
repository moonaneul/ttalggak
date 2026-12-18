"""Korean decisions in an unconfirmed brief. Only display text is rewritten."""
import re

from contracts.v3.adapters.models import Item
from app.consult_answers import pending_name
from app.consult_predicate import MANDATORY, POLICY, WAIVED_PREREQUISITE, particle


_AMOUNT = r"\d[\d,]*(?:\.\d+)?\s*(?:억|만|천)?\s*원"
_DATE = r"\d{4}(?:년\s*\d{1,2}월\s*\d{1,2}일|[-./]\d{1,2}[-./]\d{1,2})"
_BUDGET = r"(?:(?:희망|예상|개발|총)\s*)?(?:예산|개발비|개발\s*비용)"
_DUE = r"(?:(?:희망\s*)?(?:완료일|납품일)|완료\s*희망일)"
_LINK = r"(?:이고|이며|인데|이지만|이구요|이고요|에다가)?(?:[,，;]\s*|\s+)"
_TERMS = re.compile(
    rf"(?P<first>{_BUDGET}[^\n]{{0,24}}?{_AMOUNT}){_LINK}"
    rf"(?P<second>(?:{_DUE}|{_DATE}\s*까지\s*(?:부탁|완료|납품)).*)"
)
_REVERSE_TERMS = re.compile(
    rf"(?P<first>{_DUE}[^\n]{{0,10}}?{_DATE}(?:까지)?){_LINK}"
    rf"(?P<second>{_BUDGET}.*)"
)
_PENDING = r"(?:미정|(?:고민|검토|협의)\s*중)"
_POSITIVE = r"(?:필수|필요|확정|포함)"
_NEGATIVE = r"(?:제외|불필요|미포함|필요\s*없|안\s*넣)"
_BOUNDARY = re.compile(
    rf"(?:{_PENDING}|{_POSITIVE}|{_NEGATIVE})(?:이고|인데|이지만|이며|하고|하지만|한데|하되|고|지만|는데|되)(?:요)?"
    r"|빼(?:고|되|지만)|넣지\s*않(?:고|되|지만)"
)
_NEW_SUBJECT = re.compile(
    r"^(?:(?:그리고|대신|다만)\s+)?[^,.!?]{1,58}?(?:은|는|이|가|만|을|를|건|게)\s+"
    rf".*?(?:{_PENDING}|{_POSITIVE}|{_NEGATIVE}|빼|주세요|부탁|싶|해요|합니다|넣|가능|있어야)"
)
_VAGUE = re.compile(
    r"(?:(?:아직|그냥|저도|저는|일단|우선|잘|솔직히)\s*)*"
    r"(?:(?:뭐가|무엇이|어떤\s*(?:기능|것|거|작업)이?)\s*(?:더\s*)?필요한지(?:도|는)?\s*"
    r"(?:(?:(?:아직|잘|전혀)\s*)*(?:모르겠|몰라)(?:어요|네요|습니다|는데요|요)?)?|"
    r"(?:[\w ]{1,24}[이가은는]\s*)?(?:덜\s*(?:헤맸|헷갈렸|불편했)|편해졌|쉬워졌)으면\s*좋겠(?:어요|는데요|습니다))"
)
_PREVIOUS = re.compile(r"(?:처음에?는|애초에?는|원래는)\s+.{1,95}?(?:려|려고)\s*했(?:는데요?|었는데요?)")
_DEFER = re.compile(
    rf"(.{{1,65}}?)(?:은|는|이|가|도|\s+)\s*(?:아직\s*)?{_PENDING}"
    r"(?:이고|인데|이며|이지만|지만|이에요|입니다|이요|예요)?"
)
_OMIT = re.compile(
    r"(.{1,65}?)(?:은|는|을|를|도|이|가|건|\s+건|\s+)\s*(?:(?:이번엔|이번에는|이번에|이번\s*범위에서|일단)\s*)?"
    r"(?:안\s*넣(?:을게요|겠습니다|어요|고|지만)|빼(?:고|주세요|요)|"
    r"제외(?:하고|하되|하지만|입니다|할게요|합니다)?|필요\s*없(?:어요|습니다|고|지만)|"
    r"넣지\s*않(?:고|지만|겠습니다|을게요)|불필요(?:하고|합니다))"
)
_MUST = r"(?:(?:꼭|반드시|무조건)\s*)?(?:필수(?:예요|이에요|입니다|이고|인데|이지만|지만)?|필요(?:해요|합니다|하고|하지만))"
_REQUIRED = re.compile(
    r"(.{1,92}?)\s*(?:게|건|것[이은]|기능[이가은도]?)\s*" + _MUST
)
_NAMED = re.compile(
    r"([\w ·/]{1,40}?(?:\s*기능)?)(?:은|는|이|가)\s*"
    r"(필수(?:이고|인데|이지만|지만)|필요(?:하고|하지만)|(?:확정|포함)(?:입니다|이에요|이고|하고|합니다))"
)
_SHORT = re.compile(
    r"(?:([\w ·/]{1,35}?)\s+)?(신청|제출|검색|예약|접수|등록|조회|발급|출력|수정|취소|결제|다운로드)"
    r"(?:\s*기능)?(?:이요|을요|를요|[을를]\s*원(?:해요|합니다)|[이가]\s*필요(?:해요|합니다))"
)
_INTAKE = re.compile(
    r"([\w ·/]{0,64}?)(신청|예약|주문|문의|접수|신고|응모|등록)[을를]\s*"
    r"(?:(?:온라인|웹|인터넷|앱)(?:으로|로|에서)\s*)?"
    r"받(?:으려(?:고)?\s*(?:해요|합니다|하는데요)|고\s*싶(?:어요|습니다))"
)
_REQUEST = re.compile(r"(.{1,92}?)\s*기능(?:이요|이예요|이에요|입니다|을\s*원해요|을\s*부탁해요)")
_EXPORT = re.compile(
    r"([\w ,·]{1,64}?)(만|을|를)\s*(엑셀|CSV|XLSX|PDF)(?:\s*파일)?로\s*"
    r"(?:뽑|내보내|저장하)(?:게\s*해\s*(?:주세요|줘요?)|고\s*싶(?:어요|습니다))", re.I
)
# Predicate in the brief -> capability and short action name.
_VERBS = {
    "찾는": ("검색할", "검색"), "남기는": ("남길", "남기기"), "받는": ("받을", "받기"),
    "올리는": ("올릴", "올리기"), "보는": ("볼", "보기"), "보내는": ("보낼", "보내기"),
    "고르는": ("선택할", "선택"), "쓰는": ("쓸", "쓰기"), "내리는": ("내릴", "내리기"),
}
_ACTION = re.compile(r"(.*?)(\w{2,15}하는|" + "|".join(_VERBS) + r")")
_SELECTION = re.compile(r"(.+?)[을를]\s*(?:골라|선택해|선택해서)$")


def split_decisions(text: str) -> list[str]:
    """Cut only at a change of decision or term, never at a workflow or a list."""
    if len(text) > 320 or POLICY.search(text):
        return [text]
    if pair := _TERMS.fullmatch(text.strip()) or _REVERSE_TERMS.fullmatch(text.strip()):
        return [pair["first"], pair["second"]]
    for boundary in _BOUNDARY.finditer(text):
        rest = text[boundary.end():]
        if not rest.startswith((" ", ",", "，", ";", "\t")):
            continue
        right = rest.lstrip(" ,，;\t").rstrip()
        if re.match(r"아직|더\s|다시\s|나중에", right):
            continue
        plain = _plain(right)
        if _NEW_SUBJECT.match(right) or _OMIT.fullmatch(plain) or _DEFER.fullmatch(plain):
            return [text[:boundary.end()].strip(), *split_decisions(right)]
    return [text]


def _plain(text):
    return re.sub(r"^(?:아니(?:요)?|그리고|대신|다만)[,，]?\s+", "", text.strip()).rstrip(".!~。 ")


def _capability(text):
    if intake := _INTAKE.fullmatch(text):
        context, op = intake.groups()
        if re.search(r"않|안\s|못\s|없이|금지|제외|할지|취소할", context):
            return None
        noun = re.split(r"(?:에서|으로|에게|한테|만|은|는|가|이)\s+", context)[-1]
        title = (noun + op).strip()
        if op != "접수":
            title += " 접수"
        return title, text[:text.rindex("받")] + "받을 수 있어야 합니다."
    if short := _SHORT.fullmatch(text):
        obj, op = short.groups()
        if obj and not re.search(r"(?:아직|어떤|아니|미정|제외|(?:^|\s)안$|그냥|불가|금지|없는|않는|없어도|없이|않아도)", obj):
            suffix = "" if obj.endswith(("을", "를", "만")) else particle(obj, "을를")
            return f"{obj} {op}", f"{obj}{suffix} {op}할 수 있어야 합니다."
        if not obj:
            return op, f"{op}할 수 있어야 합니다."
        return None
    form = _REQUIRED.fullmatch(text) or _REQUEST.fullmatch(text)
    if not form:
        return None
    phrase = re.sub(r"(\w{2,15})할\s*수\s*있는$", r"\1하는", form[1].strip())
    phrase = re.sub(r"(\w{2,15})[을를]\s+하는$", r"\1하는", phrase)
    if not (action := _ACTION.fullmatch(phrase)):
        return None
    before, verb = action.groups()
    if re.search(r"않|안\s|못\s|없이|없어도|금지|제외|해야|할지", before):
        return None
    if verb.endswith("하는"):
        name = verb.removesuffix("하는")
        capability = name + "할"
    else:
        capability, name = _VERBS[verb]
    # Keep the subject and all input modifiers in the body. Remove the actor
    # from the compact title only when an explicit object follows.
    obj = re.sub(r"^.*[이가은는]\s+(?=.+[을를])", "", before.strip())
    if choice := _SELECTION.fullmatch(obj):
        obj = choice[1] + " 선택 후"
        before = re.sub(r"골라\s*$", "선택해 ", before)
    else:
        obj = re.sub(r"[을를]$", "", obj)
    return (obj + " " + name).strip(), before + capability + " 수 있어야 합니다."


def classify(text: str, tag: str) -> str:
    """Override a sentence tag only with evidence in this exact clause."""
    plain = _plain(text)
    if _VAGUE.fullmatch(plain) or _PREVIOUS.fullmatch(plain):
        return "N"
    if POLICY.search(plain) or WAIVED_PREREQUISITE.search(plain):
        return tag
    if _DEFER.fullmatch(plain):
        return "U"
    if _OMIT.fullmatch(plain):
        return "X"
    if _EXPORT.fullmatch(plain) or _capability(plain) or _NAMED.fullmatch(plain):
        return "F"
    if MANDATORY.fullmatch(plain) and not re.search(r"않|제외|금지|안\s|없이|없어도|미정|불필요", plain):
        return "F"
    if _commercial("budget", plain):
        return "C"
    if (re.match(_DUE, plain) or "부탁" in plain) and _commercial("delivery_date", plain):
        return "C"
    return tag


def _commercial(key, text):
    if key == "budget":
        match = re.fullmatch(rf"{_BUDGET}(?:은|이|:)?\s*({_AMOUNT})(?:이에요|입니다|이요)?", text)
        if match:
            return "개발 예산", f"개발 예산은 {match[1]}입니다."
    if key == "delivery_date":
        match = re.fullmatch(
            rf"(?:{_DUE}(?:은|이|:)?\s*)?({_DATE})(?:까지)?(?:\s*부탁(?:해요|합니다)|입니다|이에요)?", text)
        if match:
            return "희망 완료일", f"희망 완료일은 {match[1]}입니다."
    return None


def _wording(item, text):
    if item.item_key in {"budget", "delivery_date"}:
        return _commercial(item.item_key, text) if item.state == "KNOWN" else None
    if item.kind != "FEATURE" or not item.item_key.startswith("scope_"):
        return None
    if item.state == "UNDECIDED" and (decision := _DEFER.fullmatch(text)):
        topic = decision[1].strip()
        if topic.endswith(" 여부"):
            return topic.removesuffix(" 여부"), f"{topic}는 아직 정해지지 않았습니다."
        topic = pending_name(text) or pending_name(topic + "는 미정입니다") or topic
        return topic, f"‘{topic}’ 항목의 포함 여부는 아직 정해지지 않았습니다."
    if item.state == "EXCLUDED" and (denial := _OMIT.fullmatch(text)):
        noun = denial[1].strip().removesuffix(" 기능")
        if action := _ACTION.fullmatch(noun):
            prefix, verb = action.groups()
            label = _VERBS[verb][1] if verb in _VERBS else verb.removesuffix("하는")
            noun = (re.sub(r"[을를]$", "", prefix.strip()) + " " + label).strip()
        if noun:
            return noun, f"이번 작업 범위에서 ‘{noun}’ 항목을 제외합니다."
    if item.state != "KNOWN":
        return None
    if capability := _capability(text):
        return capability
    if named := _NAMED.fullmatch(text):
        noun = named[1].removesuffix(" 기능")
        if named[2].startswith(("필수", "필요")):
            return noun, f"‘{noun}’ 기능을 필수로 제공합니다."
        return noun, f"이번 작업 범위에 ‘{noun}’ 항목을 포함합니다."
    if export := _EXPORT.fullmatch(text):
        fields, limit, fmt = export.groups()
        fields = re.sub(r"(\w+?)(?:이랑|랑)\s+", lambda m: m[1] + particle(m[1], "과와") + " ", fields)
        return fields + " " + fmt + " 내보내기", f"{fields}{limit} {fmt}로 내보낼 수 있어야 합니다."
    return None


def polish(item: Item) -> Item:
    """Return the original instance on unsupported input so other renderers can try."""
    if len(item.text) <= 320 and (words := _wording(item, _plain(item.text))):
        title, body = words
        if 1 <= len(title) <= 80 and len(body) <= 800:
            return item.model_copy(update={"title": title, "text": body})
    return item
