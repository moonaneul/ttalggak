"""Korean decisions in an unconfirmed brief. Only display text is rewritten."""
import re

from contracts.v3.adapters.models import Item
from app.consult_answers import pending_name
from app.consult_language import ACTION, scope_label, scoped_clauses
from app.consult_predicate import MANDATORY, POLICY, WAIVED_PREREQUISITE, particle


_AMOUNT = r"\d[\d,]*(?:\.\d+)?\s*(?:억|만|천)?\s*원"
_DATE = r"\d{4}(?:년\s*\d{1,2}월\s*\d{1,2}일|[-./]\d{1,2}[-./]\d{1,2})"
_BUDGET = r"(?:(?:희망|예상|개발|총)\s*)?(?:예산|개발비|개발\s*비용)"
_DUE = r"(?:(?:희망\s*)?(?:완료일|납품일)|완료\s*희망일)"
_LINK = r"(?:이고|이며|인데|이지만|이구요|이고요|에다가)?(?:[,，;]\s*|\s+)"
_TERMS = re.compile(rf"(?P<first>{_BUDGET}[^\n]{{0,24}}?{_AMOUNT}){_LINK}"
                    rf"(?P<second>(?:{_DUE}|{_DATE}\s*까지\s*(?:부탁|완료|납품)).*)")
_REVERSE_TERMS = re.compile(rf"(?P<first>{_DUE}[^\n]{{0,10}}?{_DATE}(?:까지)?){_LINK}(?P<second>{_BUDGET}.*)")
_PENDING = r"(?:미정|보류|(?:고민|검토|협의)\s*중)"
_POSITIVE = r"(?:필수|필요|확정|포함)"
_NEGATIVE = r"(?:제외|불필요|미포함|필요\s*없|안\s*넣)"
_BOUNDARY = re.compile(
    rf"(?:{_PENDING}|{_POSITIVE}|{_NEGATIVE})(?:이고|인데|이지만|이며|하고|하지만|한데|하되|고|지만|는데|되)(?:요)?"
    r"|빼(?:고|되|지만)|넣지\s*않(?:고|되|지만)|(?:모르겠|좋겠)(?:고|는데)요?|싶(?:고|은데)요?")
_NEW_SUBJECT = re.compile(
    r"^(?:(?:그리고|대신|다만)\s+)?[^,.!?]{1,58}?(?:은|는|이|가|만|을|를|건|게)\s+"
    rf".*?(?:{_PENDING}|{_POSITIVE}|{_NEGATIVE}|빼|주세요|부탁|싶|해요|합니다|넣|가능|있어야)")
_VAGUE = re.compile(
    r"(?:(?:아직|그냥|저도|저는|일단|우선|잘|솔직히)\s*)*"
    r"(?:(?:뭐가|무엇이|어떤\s*(?:기능|것|거|작업)이?)\s*(?:더\s*)?필요한지(?:도|는)?\s*"
    r"(?:(?:(?:아직|잘|전혀)\s*)*(?:모르겠|몰라)(?:어요|네요|습니다|는데요|요)?)?|"
    r"(?:[\w ]{1,24}[이가은는]\s*)?(?:덜\s*(?:헤맸|헷갈렸|불편했)|편해졌|쉬워졌)으면\s*좋겠(?:어요|는데요|습니다))")
_PREVIOUS = re.compile(r"(?:처음에?는|애초에?는|원래는)\s+.{1,95}?(?:려|려고)\s*했(?:는데요?|었는데요?)")
_DEFER = re.compile(
    rf"(.{{1,65}}?)(?:은|는|이|가|도|\s+)\s*(?:아직\s*)?(?:{_PENDING}"
    r"(?:이고|인데|이며|이지만|지만|이에요|입니다|이요|예요)?|(?:좀\s*)?(?:더|나중에)\s*(?:생각|고민)해\s*볼게요)")
_REFUSAL = r"(?:안\s*받|받지\s*않)(?:습니다|아요|겠습니다|을게요)$"
_NO_INTAKE = re.compile(
    r"(?:.{1,40}?(?:거라|이라서|때문에|이므로|해서|,)\s+)?"
    r"([\w ]{0,40}?(?:신청|주문|예약|접수|응모|문의|신고))(?:은|는|을|를|도)\s*"
    + _REFUSAL)
_OMIT = re.compile(
    r"(.{1,65}?)(?:은|는|을|를|도|이|가|건|\s+건|\s+)\s*(?:(?:이번엔|이번에는|이번에|이번\s*범위에서|일단)\s*)?"
    r"(?:안\s*넣(?:을게요|겠습니다|어요|고|지만)|빼(?:고|주세요|요)|"
    r"제외(?:하고|하되|하지만|입니다|할게요|합니다)?|필요\s*없(?:어요|습니다|고|지만)|"
    r"넣지\s*않(?:고|지만|겠습니다|을게요)|불필요(?:하고|합니다))")
_MUST = r"(?:(?:꼭|반드시|무조건)\s*)?(?:필수(?:예요|이에요|입니다|이고|인데|이지만|지만)?|필요(?:해요|합니다|하고|하지만))"
_REQUIRED = re.compile(r"(.{1,92}?)\s*(?:게|건|것[이은]|기능[이가은도]?)\s*" + _MUST)
_NAMED = re.compile(
    r"([\w ·/]{1,40}?(?:\s*기능)?)(?:은|는|이|가)\s*"
    r"(필수(?:이고|인데|이지만|지만)|필요(?:하고|하지만)|(?:확정|포함)(?:입니다|이에요|이고|하고|합니다))")
_SHORT = re.compile(
    r"(?:([\w ·/]{1,35}?)\s+)?(신청|제출|검색|예약|접수|등록|조회|발급|출력|수정|취소|결제|다운로드)"
    r"(?:\s*기능)?(?:이요|을요|를요|[을를]\s*원(?:해요|합니다)|[이가]\s*필요(?:해요|합니다))")
_INTAKE = re.compile(
    r"([\w ·/]{0,64}?)(신청|예약|주문|문의|접수|신고|응모|등록)[을를]\s*"
    r"(?:(?:온라인|웹|인터넷|앱)(?:으로|로|에서)\s*)?"
    r"받(?:으려(?:고)?\s*(?:해요|합니다|하는데요)|고\s*싶(?:어요|습니다))")
_REQUEST = re.compile(r"(.{1,92}?)\s*기능(?:이요|이예요|이에요|입니다|을\s*원해요|을\s*부탁해요)")
_EXPORT = re.compile(
    r"([\w ,·]{1,64}?)(만|을|를)\s*(엑셀|CSV|XLSX|PDF)(?:\s*파일)?로\s*"
    r"(?:뽑|내보내|저장하)(?:게\s*해\s*(?:주세요|줘요?)|고\s*싶(?:어요|습니다))", re.I)
# Predicate in the brief -> capability and short action name.
_VERBS = {
    "찾는": ("검색할", "검색"), "남기는": ("남길", "남기기"), "받는": ("받을", "받기"),
    "올리는": ("올릴", "올리기"), "보는": ("볼", "보기"), "보내는": ("보낼", "보내기"),
    "고르는": ("선택할", "선택"), "쓰는": ("쓸", "쓰기"), "내리는": ("내릴", "내리기"),
}
_ACTION = re.compile(r"(.*?)(\w{2,15}하는|" + "|".join(_VERBS) + r")")
_SELECTION = re.compile(r"(.+?)[을를]\s*(?:골라|선택해|선택해서)$")
_RETRACTED = re.compile(r"(?:할까|려고|려|을까)\s*했(?:었)?는데요?[,，]?\s*(?:아니요?|취소할게요|그만둘게요)$")
_ASIDE = re.compile(
    r"[을를]\s*아는\s*(?:분|사람)들?이\s*(?:좀\s*)?있(?:거든요|어요|습니다)$|"
    r"(?:때가\s*많|자주\s*\w+|쓰)거든요$|(?:도|가|이)\s*꽤\s*있어요$|"
    r"(?:못\s*찾겠|잘\s*모르겠더라|헷갈리더라|불편하더라)(?:어요|습니다|고요)$|"
    r"(?:뭘|무엇을|어디까지|얼마나|어떻게).{0,42}?(?:지|지는|지도)\s*(?:저도\s*)?(?:잘\s*)?모르겠(?:네요|어요|습니다)$|"
    r"^(?:왜[,，]?\s*)?(?:그거|그걸|그걸로|그런\s*거)(?:요|\s*있잖아요|\s*해\s*주세요)$|"
    r"^(?:일일이\s*안\s*하고\s*)?(?:한꺼번에|한번에)\s*(?:쫙\s*)?되는\s*거(?:요|예요)$")
_ILLUSTRATION = re.compile(
    r"(?:예를\s*들(?:어|면)|가령|예컨대|만약|(?:\d+|한|두|세|네|몇)\s*(?:명|개|시|건|번|장)).{1,112}"
    r"(?:잖아요|는\s*식(?:이요|이에요|입니다)|는\s*예(?:시)?입니다)$")
_NEGATIVE_MODAL = re.compile(r"않|(?:^|\s)(?:안|못)\s|없|지\s*말|제외|미정|보류|고민|할지|모르겠|필요\s*없")
_FORBIDDEN = re.compile(r"(.{2,88}?면)\s*곤란(?:해요|합니다)")
_WAIVER = re.compile(
    r"(.{1,64}?(?:안\s*(?:\w{1,12}어도|써도|해도)|\w{1,12}지\s*않아도|없이도?)\s*[\w ]{1,30}?\s*)"
    r"(?:돼야|가능해야)\s*(?:하고요|합니다|해요)")
_LIST = re.compile(
    r"(?P<a>[\w·]{1,18}?)(?P<link>하고|이랑|랑)\s+"
    r"(?=(?P<b>[\w·]{1,18}?(?:\s+[\w·]{1,14}?){0,3}?)(?:만|[을를]|하고|이랑|랑)(?:\s|$))")
_ABILITY = re.compile(
    r"(.{1,104}?)\s+(만들|남길|붙일|되돌릴|쓸|받을|\w{2,12}할)\s*수\s*"
    r"있(?:게\s*해\s*주세요|어야\s*(?:해요|합니다)|으면\s*(?:합니다|좋겠(?:어요|습니다)))")
_OP_NAMES = {"만들": "작성", "남길": "기록", "쓸": "작성", "받을": "받기", "붙일": "추가", "되돌릴": "되돌리기"}
_MEDIUM = r"((?:웹)?사이트|홈페이지|게시판|(?:웹)?페이지|앱)"
_OPTION = re.compile(
    r"([\w ]{1,36}?)(?:까지|도|은|는|이|가)\s*(?:있어야\s*할지|필요할지|있을지)(?:는|도)?\s*"
    r"(?:아직\s*)?(?:잘\s*)?모르겠(?:고요?|는데요?|어요|습니다|네요)")
_REFER = re.compile(
    r"(?:그런|이런|그러한)\s*(\w{1,14})([을를])\s+(.{1,46}?)\s*(볼|조회할|확인할)\s*수\s*"
    r"있(?:으면\s*좋겠(?:어요|습니다|고요?|는데요?)|어야\s*해요)")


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
        if _NEW_SUBJECT.match(right) or _OMIT.fullmatch(plain) or _DEFER.fullmatch(plain) or _OPTION.fullmatch(plain):
            return [text[:boundary.end()].strip(), *split_decisions(right)]
    return [text]


def _plain(text):
    return re.sub(r"^(?:아니(?:요)?|그리고|대신|다만)[,，]?\s+", "", text.strip()).rstrip(".!~。 ")


def is_context(text: str) -> bool:
    """Use motives and examples as context, not as standalone scope or limits."""
    plain = _plain(text)
    if _VAGUE.fullmatch(plain) or _PREVIOUS.fullmatch(plain) or _RETRACTED.search(plain):
        return True
    if re.fullmatch(r"(?:그건|그거는|그것은|그\s*부분은)\s*(?:좀\s*)?더\s*(?:고민|생각)해\s*볼게요", plain):
        return True
    if re.search(r"반드시|필수|제외|미정|고민\s*중|금지|최대|최소", plain):
        return False
    return bool(_ASIDE.search(plain) or _ILLUSTRATION.search(plain))


def _noun_pair(match):
    if match["link"] != "하고":
        return len(match["a"]) > 1 or match["link"] == "이랑"
    word = match["a"]
    return not (ACTION.fullmatch(word) or re.search(r"[을를]\s+$", match.string[:match.start()])
                or word in {"지원", "제공", "제외", "포함", "허용", "필요", "추가", "가능"})


def decision_clauses(text: str) -> list[str]:
    """Keep coordinated objects together while retaining exact source substrings."""
    result = []
    for phrase in split_decisions(text):
        if len(phrase) > 320:
            result.append(phrase)
            continue
        joins = {m.start("b") for m in _LIST.finditer(phrase) if _noun_pair(m)}
        start = pos = 0
        for part in scoped_clauses(phrase):
            i = phrase.find(part, pos)
            if i < 0:
                return [text]
            pos = i + len(part)
            if i in joins and i > 0 and result and result[-1].endswith("하고"):
                result[-1] = phrase[start:pos]
            else:
                start = i
                result.append(part)
    return result


def _natural_list(text):
    def join(m):
        return m["a"] + particle(m["a"], "과와") + " " if _noun_pair(m) else m[0]
    return _LIST.sub(join, text)


def _condition(text):
    """Retain a prohibition or prerequisite without excluding the associated action."""
    if re.search(_REFUSAL, text):
        # Refusing a fee or limiting acceptance by time/role is not a global exclusion.
        if re.search(r"(?:비|료|요금|금액|대금)[은는을를]\s*(?:안\s*받|받지\s*않)", text):
            title = "비용 부과 조건"
        elif re.search(r"때는|경우|요일|주말|평일|시부터|시까지|[0-9]시|오전|오후|이후|이전|회원|에게|한테|마감|기간", text):
            title = "접수 제한 조건"
        else:
            return None
        return title, re.sub(_REFUSAL, "받지 않습니다.", text)
    if m := _FORBIDDEN.fullmatch(text):
        subject = re.search(r"(\w{2,18})[이가]\s+\w+면$", m[1])
        return (subject[1] if subject else "동작") + " 제한 조건", m[1] + " 안 됩니다."
    if m := _WAIVER.fullmatch(text):
        op = re.search(r"(\w{2,18}?)[은는이가]\s*(?:꼭|반드시)?\s*$", m[1])
        title = "입력 생략 시 " + op[1] if op else "입력 생략 조건"
        return title, m[1].rstrip() + " 가능해야 합니다."
    if _NEGATIVE_MODAL.search(text):
        return None
    if m := re.fullmatch(r"(.{1,42}?)[은는]\s+(.{1,44}?만)\s*(미리\s*)?(볼|열람할|조회할)\s*수\s*있고요", text):
        return m[1] + " 조회 권한", _natural_list(text.removesuffix("고요")) + "습니다."
    if m := re.fullmatch(r"(.{1,38}?)\s+(\w{2,16})하고\s*나서야\s*(.{1,46})\s*보여야\s*(?:해요|합니다)", text):
        target = m[3].strip().replace("한테", "에게")
        return m[2] + " 후 표시 조건", f"{m[1]} {m[2]}한 후에만 {target} 보여야 합니다."
    if m := re.fullmatch(r"(.{1,38}?)\s+(\w{2,16})\s+눌러야\s*(\w{2,15})되게요", text):
        actor = "본인이" if m[1] == "제가" else m[1]
        post = "" if m[2].endswith(("을", "를")) else particle(m[2], "을를")
        return m[3] + " 전 " + m[2].rstrip("을를"), f"{actor} {m[2]}{post} 눌러야 {m[3]}됩니다."
    return None


def _spoken(text):
    """Render only a matched predicate. Preserve the complete input and restrictions."""
    if _NEGATIVE_MODAL.search(text):
        return None
    if m := re.fullmatch(r"([\w ]{1,52})([을를])\s+([\w ]{0,36}?)(보관하|모으|간직하|담)고\s*싶(?:어요|습니다|은데요?|고요?)", text):
        obj, post, how, verb = m.groups()
        obj = re.sub(r"들\s+(기록|내역)$", r" \1", obj.removeprefix("제가 "))
        action, stem = {"모으": ("모으기", "모을"), "담": ("담기", "담을")}.get(verb, (verb[:-1], verb[:-1] + "할"))
        if verb == "담" and (container := re.search(r"(\w+에)\s*$", how)):
            action = container[1] + " 담기"
        if re.search(r"써서|작성해", how):
            action = "작성 및 " + action
        how = re.sub(r"(?<!\S)제\s+", "본인의 ", how.replace("써서", "작성해"))
        return obj + " " + action, f"{obj}{post} {how}{stem} 수 있어야 합니다."
    if m := re.fullmatch(r"([\w ]{1,46}?)([을를])\s+([\w ]{0,24}?)(올릴|게시할|등록할|보는|볼)\s*" + _MEDIUM +
                         r"(?:[이가]\s*필요(?:해요|합니다|하고요?)|[을를]\s*만들려(?:고)?\s*(?:해요|합니다))", text):
        noun, post, unit, op, place = m.groups()
        op = "볼" if op == "보는" else op
        title = noun.removeprefix("제 ") + " " + unit + {"올릴": "올리기", "볼": "보기"}.get(op, op.removesuffix("할"))
        noun = re.sub(r"^제\s+", "의뢰인의 " if op == "볼" else "본인의 ", noun)
        return title, f"{place}에서 {noun}{post} {unit}{op} 수 있어야 합니다."
    if m := re.fullmatch(r"([\w ]{1,46}?[을를])\s*(올려|게시[해하]|등록[해하])(?:\s*두)?고\s+"
                         r"([\w ]{1,60}?)\s+(\w{2,14})하는\s*" + _MEDIUM + r"(?:예요|이에요|입니다)", text):
        obj, first, process, op, place = m.groups()
        if ACTION.fullmatch(op) and not re.search(r"기존|않|적이\s*있|원래", text):
            process = re.sub(r"적어(?:서)?$", "입력해", process)
            prefix = "등록" if first.startswith("등록") else "게시"
            return obj[:-1] + " " + prefix + " 및 " + op, f"{place}에 {obj} {prefix}하고 {process} {op}할 수 있어야 합니다."
    if m := re.fullmatch(r"([\w ]{1,52})[을를]\s+(?:(\w+[이가은는])\s+)?(\w+)에\s*(?:넣고|추가하고)\s*(?:뺄|삭제할|제거할)\s*수\s*있(?:게\s*해\s*주세요|어야\s*해요)", text):
        obj, actor, container = m.groups()
        actor = "의뢰인이" if actor == "제가" else actor
        return obj + " 추가 및 삭제", f"{actor or ''} {container}에서 {obj}{particle(obj, '을를')} 추가하거나 삭제할 수 있어야 합니다.".strip()
    if m := re.fullmatch(r"([\w ]{1,46}[을를])\s*(?:치면|입력하면)\s+([\w ]{1,28}?)[이가]\s*(?:되는지|가능한지)(부터|만|를)?\s*알려\s*주(?:고요|세요)", text):
        return m[2] + " 가능 여부 확인", f"{m[1]} 입력하면 {m[2]} 가능 여부{m[3] or '를'} 안내합니다."
    if m := re.fullmatch(r"([\w ]{1,58}?[을를])\s+([\w ]{0,28}?)(\w{2,14})하려(?:고)?\s*(?:합니다|해요)", text):
        if ACTION.fullmatch(m[3]):
            obj = re.split(r"에서\s+(?:만든|작성한|등록한|받은)\s+", m[1][:-1])[-1]
            return obj + (" 파일 " if m[2].strip() == "파일로" else " ") + m[3], f"{m[1]} {m[2]}{m[3]}할 수 있어야 합니다."
    if pairs := [m for m in _LIST.finditer(text) if _noun_pair(m)]:
        end = re.search(r"(\w{2,12})해\s*주세요$", text)
        if end and ACTION.fullmatch(end[1]):
            title = "".join(p["a"] + particle(p["a"], "과와") + " " for p in pairs) + pairs[-1]["b"] + " " + end[1]
            return title, _natural_list(text[:end.start()]) + end[1] + "합니다."
    if m := re.fullmatch(r"(.{1,50}?)(?:에서|에서는)\s*(.{1,45}?)[이가]\s*보여야\s*(?:해요|합니다)", text):
        return m[1] + " 표시 항목", re.sub(r"(?:해요|합니다)$", "합니다.", text)
    if m := re.fullmatch(r"(.{1,45}?)[을를]\s*(.{1,28}?에)\s*띄울\s*건데\s*(.{1,55}?만)\s*보여\s*주세요", text):
        start = text[:text.index("띄울")]
        return m[1] + " 표시 항목", _natural_list(start + "표시할 때 " + m[3] + " 보여 줍니다.")
    if m := re.fullmatch(r"(.{1,70}?)(?:은|는|을|를)\s*(?:꼭|반드시)\s*남겨야\s*(?:해요|합니다)", text):
        return m[1] + " 기록", re.sub(r"(?:해요|합니다)$", "합니다.", text)
    if m := re.fullmatch(r"(.{1,70}?[을를])\s*받고\s*싶(?:어요|습니다)", text):
        noun = re.split(r"(?:대신|으로|에서|에게|한테)\s+", m[1][:-1])[-1]
        return noun + " 받기", m[1] + " 받을 수 있어야 합니다."
    if m := _ABILITY.fullmatch(text):
        phrase, verb = m.groups()
        photo = re.fullmatch(r"(.{1,22}?[이가은는])\s+(.{1,44}?[을를])\s*사진으로\s*(?:찍어|촬영해)(?:서)?\s*"
                             r"(.{1,24}?에)\s+(.{1,30}?)[을를]", phrase)
        if photo and verb == "남길":
            actor, obj, place, name = photo.groups()
            return name + " 등록 및 사진 첨부", f"{actor} {place} {name}{particle(name, '을를')} 남길 때 {obj} 촬영한 사진을 첨부할 수 있어야 합니다."
        op = _OP_NAMES.get(verb, verb.removesuffix("할"))
        if ACTION.fullmatch(op) and verb not in _OP_NAMES:
            return None  # Keep the existing renderer for standard catalog actions.
        noun = re.split(r"(?:마다|에서|[이가은는])\s+", phrase)[-1]
        noun = re.sub(r"[을를](?=\s|$)|에$", "", noun)
        if resume := re.fullmatch(r"(.{1,32}?)[을를]\s+.{1,54}?면\s+.*(이어서|계속)", phrase):
            noun = resume[1] + " " + resume[2]
            phrase = phrase.replace("아까 ", "이전에 ").replace(" 데부터 ", " 부분부터 ")
        elif both := re.search(r"(\w+)[을를만]\s+(?:\w+로\s+)?(\w+)하고\s+", phrase):
            noun = f"{both[1]} {both[2]} 및"
        return noun + " " + op, phrase + " " + verb + " 수 있어야 합니다."
    return None


def _capability(text):
    if intake := _INTAKE.fullmatch(text):
        context, op = intake.groups()
        if re.search(r"않|안\s|못\s|없이|금지|제외|할지|취소할", context):
            return None
        noun = re.split(r"(?:에서|으로|에게|한테|만|은|는|가|이)\s+", context)[-1]
        title = (noun + op).strip() + ("" if op == "접수" else " 접수")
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
    stem = verb.removesuffix("하는")
    capability, name = _VERBS.get(verb, (stem + "할", stem))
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
    if is_context(plain):
        return "N"
    if _condition(plain):
        return "C"
    if POLICY.search(plain) or WAIVED_PREREQUISITE.search(plain):
        return tag
    if _DEFER.fullmatch(plain) or _OPTION.fullmatch(plain):
        return "U"
    if _OMIT.fullmatch(plain) or _NO_INTAKE.fullmatch(plain):
        return "X"
    if _EXPORT.fullmatch(plain) or _capability(plain) or _NAMED.fullmatch(plain) or _spoken(plain) or _REFER.fullmatch(plain):
        return "F"
    if MANDATORY.fullmatch(plain) and not re.search(r"않|제외|금지|안\s|없이|없어도|미정|불필요", plain):
        return "F"
    if _commercial("budget", plain) or ((re.match(_DUE, plain) or "부탁" in plain) and _commercial("delivery_date", plain)):
        return "C"
    return tag


def _commercial(key, text):
    if key == "budget" and (match := re.fullmatch(rf"{_BUDGET}(?:은|이|:)?\s*({_AMOUNT})(?:이에요|입니다|이요)?", text)):
        return "개발 예산", f"개발 예산은 {match[1]}입니다."
    if key == "delivery_date" and (match := re.fullmatch(
            rf"(?:{_DUE}(?:은|이|:)?\s*)?({_DATE})(?:까지)?(?:\s*부탁(?:해요|합니다)|입니다|이에요)?", text)):
        return "희망 완료일", f"희망 완료일은 {match[1]}입니다."
    return None


def _wording(item, text, source):
    if item.item_key in {"budget", "delivery_date"}:
        return _commercial(item.item_key, text) if item.state == "KNOWN" else None
    if not item.item_key.startswith("scope_"):
        return None
    if item.kind == "CONDITION":
        return _condition(text) if item.state == "KNOWN" else None
    if item.state == "UNDECIDED" and (decision := _DEFER.fullmatch(text) or _OPTION.fullmatch(text)):
        topic = decision[1].strip()
        if topic.endswith(" 여부"):
            return topic.removesuffix(" 여부"), f"{topic}는 아직 정해지지 않았습니다."
        topic = scope_label(pending_name(text) or pending_name(topic + "는 미정입니다") or topic)
        return topic, f"‘{topic}’ 항목의 포함 여부는 아직 정해지지 않았습니다."
    if item.state == "EXCLUDED" and (denial := _OMIT.fullmatch(text) or _NO_INTAKE.fullmatch(text)):
        noun = scope_label(denial[1].strip().removesuffix(" 기능"))
        if action := _ACTION.fullmatch(noun):
            prefix, verb = action.groups()
            label = _VERBS[verb][1] if verb in _VERBS else verb.removesuffix("하는")
            noun = (re.sub(r"[을를]$", "", prefix.strip()) + " " + label).strip()
        if noun:
            return noun, f"이번 작업 범위에서 ‘{noun}’ 항목을 제외합니다."
    if item.state != "KNOWN":
        return None
    # A demonstrative may refer only to a matching noun in the preceding source sentence.
    if (ref := _REFER.fullmatch(text)) and source.count(item.text) == 1:
        previous = re.split(r"(?<=[.!?。])\s+", source.partition(item.text)[0].strip())[-1]
        prior = re.fullmatch(r"(?:여기\s+)?([\w ]{1,54})[을를]\s*아는\s*(?:분|사람)들?이\s*(?:좀\s*)?있(?:거든요|어요|습니다)[.!。]?", previous)
        if prior and prior[1].split()[-1] == ref[1] and not _NEGATIVE_MODAL.search(previous):
            return prior[1] + " 조회", f"{ref[3]} {prior[1]}{ref[2]} {ref[4]} 수 있어야 합니다."
    if capability := _capability(text) or _spoken(text):
        return capability
    if named := _NAMED.fullmatch(text):
        noun = named[1].removesuffix(" 기능")
        if named[2].startswith(("필수", "필요")):
            return noun, f"‘{noun}’ 기능을 필수로 제공합니다."
        return noun, f"이번 작업 범위에 ‘{noun}’ 항목을 포함합니다."
    if export := _EXPORT.fullmatch(text):
        fields, limit, fmt = export.groups()
        fields = _natural_list(fields + limit).removesuffix(limit)
        return fields + " " + fmt + " 내보내기", f"{fields}{limit} {fmt}로 내보낼 수 있어야 합니다."
    return None


def polish(item: Item, source: str = "") -> Item:
    """Return the original instance on unsupported input so other renderers can try."""
    if len(item.text) <= 320 and (words := _wording(item, _plain(item.text), source)):
        title, body = words
        if 1 <= len(title) <= 80 and len(body) <= 800:
            return item.model_copy(update={"title": title, "text": body})
    return item
