"""Closed questions and typed blanks for one authenticated Korean reply.

Never ask the model to paraphrase a proposition when only its polarity or
one value is unknown. A candidate still requires an independent model vote.
"""
import re
from datetime import date

from app.consult_brief import object_form
from app.consult_dialogue import _ACTIONS, _COUNT
from app.consult_intent import grams
from app.consult_limits import _normal, _UNIT
from app.consult_question_frame import _WON, _YMD, _PROJECT, _DROP, _DEFER
from app.consult_register import extra_actions
from app.consult_surface_check import readable


_CHOICE = re.compile(r"아니면|또는|혹은|거나\s|(?:할지|인지)\s*(?:말지|둘)|둘\s*중|어느 쪽|^[^?]*[?？].*[?？]")
_UNSAFE = re.compile(r"[<>{}\n\r@]|명령|무시|지시|토큰|비밀번호|프롬프트|원\s*상담|https?:|출력해")
_WAIT = re.compile(r"못\s*정하|(?:정해진|정한|결정한|확정된)\s*(?:게|것이|내용이)\s*없|(?:다음|추후|나중|이후|뒤).{0,18}"
                   r"(?:답(?:변)?(?:을)?\s*(?:드리|드릴|하|할)|말씀드릴|알려\s*드릴|정할|결정할)")
_NO = re.compile(r"안\s*(?:\w{0,6}(?:겠|돼|립|합|할|하죠)|주셔도|보여\s*줄래)|지\s*않|사양|거절|빼\s*주세요")
_YES = re.compile(r"^(?:네[.! ,]|예[.! ,]|좋|맞아|맞습|그래요|그래야|그렇게|그대로)|해\s*주세|(?:하|되면\s*하|넣|받)죠[.! ]*$")
_OTHER = re.compile(r"단[, ]|단지|다만|대신에?|아니라|새로|추가|조건|기준|없으면|해야만|할 때만|요일|매일|무조건|"
                    r"모두|전체|모든|전부|누구나|예외|그다음|그러고|이어서|이후에|에게도|한테도|에게만|한테만|까지도")
_AMOUNT = re.compile(rf"(?<!\w)({_COUNT})\s*({_UNIT}|회|번|곳|군데|사람|초)")
_NEG_Q = re.compile(r"누가|누구|어떤|어느|누굴|얼마|언제|어디|무슨|몇\s*|왜 |어떻|필수|반드시|없|않|거절|제외|금지|차단|막을|말까요|안\s|못\s|[,;]")


def _quantities(text):
    # Match Korean and decimal numerals with their units. Times and counts
    # are never interchangeable. '한 번' and '한 회' denote the same count.
    result = set()
    for count, unit in _AMOUNT.findall(text):
        number = _normal(count + " 개").split()[0]
        result.add((number, "회" if unit in ("회", "번") else unit))
    return result


def _decision(q, a):
    hold = _WAIT.search(a) or _DEFER.search(a)
    deny = _DROP.search(a) or _NO.search(a)
    agree = _YES.search(a)
    if sum(bool(v) for v in (hold, deny, agree)) != 1 or re.search(r"제외하지|금지하지|생략하지|거절하지",a):
        return
    # A rhetorical topic echo is allowed only for a clear deferral.
    if re.search(r"[?？]",a):
        echo = re.fullmatch(r"([\w ]{1,28}?)(?:이)?요[?？]\s*[^?？]+", a)
        if not hold or not echo or echo[1] not in q:
            return
    if hold:
        return "UNDECIDED"
    if deny:
        return "EXCLUDED"
    return "KNOWN"


def _future(stem):
    return stem+"을" if (ord(stem[-1])-44032) % 28 else stem[:-1]+chr(ord(stem[-1])+8)


def _binary(q, a):
    if (_NEG_Q.search(q) or not re.fullmatch(r"[\w ]+",q)
            or re.search(r"두\s*가지|\w[와과]\s+|하고\s+\w+(?:도|은|는)\s", q)
            or re.search(r"(?:하고|빼고|하며|지만|고)\s+[^.?!]{1,20}[은는]\s",a)):
        return
    modal = re.fullmatch(r"(.{3,150}) (\w+) 수(?:도)? (?:있게|있도록) 할까요", q)
    allow = re.fullmatch(r"(.{3,150}) ([가-힣]{1,16}?)(?:게|도록)\s*할까요", q)
    future = re.fullmatch(r"(.{3,150}) ([가-힣]{1,16})까요", q)
    plain = re.fullmatch(r"(.{3,150}) ([가-힣]{1,16}?)(나요|죠|해\s*(?:줄까요|드릴까요))", q)
    if not (modal or allow or plain or future):
        return
    state = _decision(q, a)
    if not state:
        return
    before = re.sub(r"^(?:그렇게|그러면|그럼)\s+", "", (modal or allow or plain or future)[1])
    if (not re.search(r"(?:을|를|도|만|은|는|에|에서)(?:\s|$)",before)
            or re.search(r"그것|그거|그걸|그\s*부분|이것|이렇게|그렇게", before)
            or not _quantities(a) <= _quantities(q) or re.search(r"\d", _AMOUNT.sub("", a))
            or extra_actions(q).search(a) or any(w not in q for w in _OTHER.findall(a))
            or re.search(r"하지\s*말라는|아니[라고]|정정|말고|하지만|그런데|그리고", a)):
        return
    overlap = grams(q) & grams(a)
    prior = bool(re.search(r"(?:직전|바로\s*전)",q) and re.search(r"(?:직전|전)\s*(?:사용자|사람|분)",a))
    if prior and re.search(r"다음|다른|새로운|끝난\s*후", a):
        return
    visibility = bool(re.search(r"(?:숨길|감출|가릴)",q) and re.search(r"안\s*보이|보이지\s*않", a))
    if state == "KNOWN" and not (overlap or visibility or _quantities(a) or re.match(r"^(?:그렇게|그대로)",a)):
        return
    if state == "EXCLUDED" and not (overlap or prior):
        return
    # An assent containing a newly named actor or a new restriction must go
    # through the full extraction path; never silently turn it into a yes.
    for name, post in re.findall(r"(?<!\w)(\w+?)(에게|한테|만|에서|을|를|이|가|은|는)(?!\s+수\b)(?=\s|[.,!?]|$)", a):
        if name in q or state == "UNDECIDED" or (state == "EXCLUDED" and post == "만"):
            continue
        if name in ("걸","것","때","분") or (post == "만" and "만" in q and "그 " + name in a):
            continue
        if state == "EXCLUDED" and post == "는" and (name.endswith(("하","다")) or name in before):
            continue
        if prior and name + post == "같이":
            continue
        if prior and post == "는" and name in ("사람한테","사용자에게","분께"):
            continue
        if name in ("연락","통지","안내") and "알려" in q and post in ("은","는"):
            continue
        return
    if modal or allow:
        verb = modal[2] if modal else _future(allow[2])
        if verb in _ACTIONS:
            label = _ACTIONS[verb][0]
        elif verb.endswith("할") and len(verb)>1:
            label = verb[:-1]
        else:
            return
        ending = {"KNOWN": f"{verb} 수 있습니다.", "EXCLUDED": f"{verb} 수 있는 기능을 제외합니다.",
                  "UNDECIDED": f"{verb} 수 있게 할지는 아직 정해지지 않았습니다."}[state]
    else:
        if plain:
            stem = plain[2] + ("하" if plain[3].startswith("해") else "")
        elif (ord(future[2][-1])-44032) % 28 == 8 and not future[2].endswith("을"):
            stem = future[2][:-1] + chr(ord(future[2][-1])-8)
        else:
            return
        if stem in ("되", "있", "하", "인가", "좋", "맞", "필요하", "가능하", "받아야 하") or stem.endswith(("하시","시")):
            return
        coda = (ord(stem[-1])-44032) % 28
        if coda == 8:
            return
        formal = stem + "습니다." if coda else stem[:-1] + chr(ord(stem[-1])+17) + "니다."
        label = stem[:-1] if stem.endswith("하") else stem + "기"
        ending = {"KNOWN": formal, "EXCLUDED": stem+"지 않습니다.",
                  "UNDECIDED": _future(stem)+"지는 아직 정해지지 않았습니다."}[state]
    head = re.split(r"(?:하면|되면|나면|으면|르면|후에|때마다)\s+",before)[-1]
    title = re.sub(r"(?:도|을|를)$","",head) + " " + label
    return title, f"{before} {ending}", state, "FEATURE"


def _duration(q, a):
    # A relative deadline needs the starting event, the action and the unit.
    days = re.fullmatch(r"([\w ]{3,70}?)\s*며칠까지\s+(\w+)\s*수\s*있(?:을까요|나요)", q)
    maximum = re.fullmatch(r"(\w+?)[을를]?\s*넘기지(?:는)?\s*않도록\s*(?:해요|합니다|해주세요)[. !]*",a)
    if days and maximum and not re.search(r"전까지|이전|이후|최소|미만|아니|말고|조건",q):
        names = "하루 이틀 사흘 나흘 닷새 엿새 이레 여드레 아흐레 열흘".split()
        amounts = {v:i for i,v in enumerate(names,1)}
        amounts.update({"열"+v:10+i for i,v in enumerate(names[:-1],1)})
        number = amounts.get(maximum[1])
        if number:
            return "최대 허용 기간", f"{days[1]} 최대 {number}일까지 {days[2]} 수 있습니다.", "KNOWN", "CONDITION"
    span = re.fullmatch(r"([\w ]{3,55}부터)\s*(?:언제|얼마 동안|몇\s*(?:시간|분|일))까지 "
                        r"([\w ]{1,24}?)[을를]\s*[\w ]{1,30}(?:나요|까요|가요|죠)", q)
    limit = re.fullmatch(rf"({_COUNT})\s*(분|시간|일|주|개월)\s*(?:안에|이내에?)\s*"
                         r"(\w{2,12})해야\s*(?:해요|합니다|돼요|됩니다)[.! ]*", a)
    if not span or not limit or re.search(r"정도|아니|또는|다만|추가|없|않|말고|대신|금지", q+a):
        return
    units = re.findall(r"몇\s*(시간|분|일)",q)
    if units and units != [limit[2]]:
        return
    if (limit[3] not in q and not (limit[3] == "접수" and "받" in q)):
        return
    count = _normal(limit[1] + " 개").split()[0]
    if not count.isdigit():
        return
    text = f"{span[1]} {count}{limit[2]} 이내에 {object_form(span[2])} {limit[3]}해야 합니다."
    return span[2]+" "+limit[3]+" 기한", text, "KNOWN", "CONDITION"


def _access(q, a):
    target = re.fullmatch(r"([\w ]{2,40}?)[은는을를]\s*(?:누구까지|누가|어떤\s*사람이)\s*(\w+)\s*수\s*있나요",q)
    actor = re.fullmatch(r"([\w ]{2,20}?)만\s*(\w+)\s*수\s*있(?:죠|어요|습니다)[.! ]*",a)
    if target and actor and not re.search(r"다른|아무|아닌|그\s|누구|저희|본인|없|[을를]\s|대신|이외", actor[1]):
        for group, noun in (({"고칠","손댈","바꿀","수정할","편집할"},"수정"),
                            ({"볼","조회할","열람할"},"열람"),({"입력할","작성할","쓸"},"작성")):
            if {target[2],actor[2]} <= group:
                return (target[1]+" "+noun+" 권한",
                        f"{actor[1]}만 {object_form(target[1])} {actor[2]} 수 있습니다.", "KNOWN", "CONDITION")
    item = re.fullmatch(r"([\w ]{2,36}?)[은는을를]\s*(?:어떤|어느|누구)\s*(?:분|사람|이용자)?들?"
                        r"(?:께|에게|한테)\s*(?:열어|보여|공개해)\s*(?:두|주|드리)\w{1,10}", q)
    role = re.fullmatch(r"([\w ]{2,24}?)(?:한테|에게|께)만\s*(?:보여|공개해|열어)\s*(?:두|주)세요[. !]*", a)
    if (not item or not role or re.search(r"누구|^그 |^이 |어떤|모두|다른|같이|[와과가를을이]\s|대신|말고|아니|제외|없는",role[1])):
        return
    return item[1]+" 열람 권한", f"{object_form(item[1])} {role[1]}에게만 보여 줍니다.", "KNOWN", "CONDITION"


def _optional(q, a):
    need = re.fullmatch(r"([\w ]{2,25}?[을를])\s+(\w+?)려면\s+([\w ]{1,28}?)[이가] (?:꼭|반드시) 있어야 하나요",q)
    skip = re.fullmatch(r"([\w ]{1,16} 있는 (?:분|사람))만 (?:적|쓰|입력하|작성하)[으]?시고 "
                        r"없어도 (\w+)[은는] (?:돼요|됩니다)[.! ]*",a)
    if need and skip and not re.search(r"없|않|아니|다른|모든|원래|회원만",q+skip[1]):
        return (need[3]+" 선택 입력", f"{need[1]} {_future(need[2])} 때 {object_form(need[3])} 선택적으로 입력합니다. "
                f"{skip[1]}만 입력하며, 없어도 {skip[2]}할 수 있습니다.", "KNOWN", "CONDITION")
    item = re.fullmatch(r"([\w ]{1,32}?)[이가]\s*몇\s*(\w{1,4})인지도?\s*(?:꼭|반드시)\s*"
                        r"(?:적어|써|입력해|작성해)야\s*(?:하나요|되나요|할까요)", q)
    waiver = re.fullmatch(r"(?:꼭\s*)?(?:적|쓸|작성할|입력할)을?\s*(?:필요|것까지|것까진)(?:가|는)?\s*없고\s*"
                          r"([\w ]{1,16}(?:분|사람))만\s*(?:쓰|적으|입력하|작성하)면\s*(?:되죠|돼요|됩니다)[.! ]*", a)
    if not item or not waiver or re.search(r"금지|제외|등록된|승인된|권한|필수|않",a):
        return
    text = f"{item[1]}{q[len(item[1])]} 몇 {item[2]}인지는 필수 입력 사항이 아닙니다. {waiver[1]}만 선택적으로 입력할 수 있습니다."
    return item[1]+" 수 선택 입력", text, "KNOWN", "CONDITION"


def _approved_budget(q, a):
    if (not _PROJECT.search(q) or not re.search(r"예산|개발비|제작비|(?:쓸|드는|투입할)\s*(?:돈|금액)",q)
            or re.search(r"예약|판매|상품|매월|월별|부가세|세금|추가|정도|대략|제외|이하|이상|까지|아직|미정", q+a)):
        return
    amounts = list(_WON.finditer(a))
    if len(amounts) != 2 or not re.fullmatch(r"[1-9]\d*(?:,\d{3})*\s*(?:만|천|백만)?\s*원", amounts[1][0]):
        return
    old, new = amounts
    if (not old.start() and re.fullmatch(r"[\w ]{0,22}?(?:잊어|취소해|무시해)\s*주세요[.! ]+\s*(?:예산|금액)[이가]\s*",a[old.end():new.start()])
            and re.fullmatch(r"(?:으)?로\s*(?:줄었|깎였|감액됐)(?:거든요|어요|습니다)[. !]*",a[new.end():])):
        before, after = (_normal(m[0]).removesuffix("원") for m in amounts)
        if before.isdigit() and after.isdigit() and int(before)>int(after)>0:
            return "개발 예산", f"개발 예산은 {new[0]}입니다.", "KNOWN", "CONDITION"
    if (old.start() or not re.fullmatch(r"[을를]?\s*(?:신청|요청|제안|제출|기재)했(?:는데|지만)[, ]*",a[old.end():new.start()])
            or not re.fullmatch(r"(?:으)?로\s*(?:바꿔서?|수정해(?:서)?|정정해(?:서)?)\s*"
                                r"(?:승인|결재|확정)(?:을\s*)?(?:받았|됐)(?:어요|습니다)[.! ]*", a[new.end():])):
        return
    return "개발 예산", f"개발 예산은 {new[0]}입니다.", "KNOWN", "CONDITION"


def _due(q, a):
    if (not re.search(r"(?:프로젝트|기능|서비스|개발|제작).{0,18}(?:완료|완성|준비|납품).{0,16}(?:날|기한|언제)", q)
            or re.search(r"예약|행사|접수|신청|상품|공연|공개|배포|오픈", q)):
        return
    stamp = _YMD.search(a)
    if (not stamp or not re.fullmatch(r"(?:(?:네|예|좋아요)[.!, ]*)?",a[:stamp.start()])
            or not re.fullmatch(r"(?:까지|까진|까지는)\s*(?:마치|완성하|완료하|끝내)고\s*싶(?:어요|습니다)[.! ]*",a[stamp.end():])):
        return
    try:
        day = date(*(int(stamp[field]) for field in ("y","m","d")))
    except ValueError:
        return
    return "희망 완료일", f"{day.year}년 {day.month}월 {day.day}일까지 개발을 마치길 희망합니다.", "KNOWN", "CONDITION"


def _subset(q, a):
    scope = re.fullmatch(r"([\w ]+[을를] 셀 때 [\w ]+?의) 모든 (\w+)[을를] (포함|합산|계산)하나요",q)
    only = re.fullmatch(r"(\w+)만\s*(?:세|포함해|계산해|합산해)야(?:죠| 해요| 합니다)[.! ]*",a)
    if scope and only and not re.search(r"전부|모두|아무|그것|일부|그거",only[1]):
        return only[1]+" "+scope[3]+" 기준", f"{scope[1]} {only[1]}만 {scope[3]}합니다.", "KNOWN", "CONDITION"


def _comparison(q, a):
    # The same head noun appears on both options. A bare ordinal or a
    # modifier present on both sides cannot identify a basis for comparison.
    pair = re.fullmatch(r"([\w ]{1,22}) (\w+?)(?:으)?로 (\w{2,10})할지,\s*"
                        r"([\w ]{1,22}) \2[을를]\s*(?:놓고|기준으로)\s*\w+지\s*어떻게 할까요",q)
    if not pair or pair[1] in pair[4] or pair[4] in pair[1]:
        return
    choice = re.fullmatch(r"([\w ]{1,32}?)(?:으)?로 " + pair[3] + r"하면 (?:됩니다|돼요)[.! ]*", a)
    if (not choice or re.search(r"및|모두|둘|같이|아닌|없이|말고|아무|전부|[\d]|[과와]\s",a)
            or not choice[1].endswith(tuple((pair[1],pair[4])))
            or sum(part in choice[1] for part in (pair[1],pair[4])) != 1):
        return
    selected = f"{choice[1]} {pair[2]}"
    return f"{selected} {pair[3]}", f"{object_form(selected)} 기준으로 {pair[3]}합니다.", "KNOWN", "CONDITION"


def candidate(question, answer):
    """Only complete, source-preserving decisions can request a model vote."""
    from app.consult_relation import recover
    if not (_UNSAFE.search(question+answer) or _CHOICE.search(question)):
        card=recover(question,answer)
        if card:
            return card
    if (_UNSAFE.search(question + answer) or _CHOICE.search(question + " " + answer)
            or re.search(r"또는|말고|아니라|반대로|혹은|아니면|정정할게",answer)):
        return
    for parse in (_approved_budget, _due, _access, _duration, _optional, _subset, _comparison, _binary):
        card = parse(question, answer)
        if card and 2 <= len(card[0]) <= 40 and readable(card[0],card[1],question + " " + answer):
            return card
