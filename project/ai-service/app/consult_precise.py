"""Build a second candidate from explicit Korean operands and model agreement.

These helpers never approve an item. The caller applies the normal source,
state, surface and relationship checks to every reconstructed candidate.
"""
import re
from app.consult_brief import object_form
from app.consult_intent import grams
from app.consult_limits import _normal
from app.consult_operands import subject


_PRICE = re.compile(
    r"(?P<base>[\w ]{2,40}?)\s+(?P<unit>\w{1,10})[을를]\s*세(?:서|어|고)\s*"
    r"(?P<total>[\w ]{1,20}?)[을를]\s*(?:내요|계산해요|구해요|산정해요)[., ]+"
    r"(?P=unit)당\s*(?P<rate>[1-9][\d,]*\s*(?:백|천|만|십만|백만)?\s*원)(?:인데|이고|입니다)[., ]*"
    r"(?P<exempt>[\w ]{1,20}?\s+(?:한|두|세|네|다섯|[1-9]\d*)\s*(?P=unit))[은는을를]\s*"
    r"(?:계산|정산|합계)에서\s*(?:빼야죠|빼\s*주세요|제외합니다|제외해\s*주세요)[.! ]*")
_CAP = re.compile(
    r"(?P<item>[\w ]{1,20}?)[을를]\s*동시에\s*(?P<verb>갖고\s*있을|가지고\s*있을|보유할|보관할|"
    r"사용할|이용할|빌릴)\s*수\s*있는\s*(?:건|것은)\s*"
    r"(?P<scope>한\s*(?:사람|명)\s*(?:앞에|당)|1인당)\s*"
    r"(?P<quantity>(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|[1-9]\d*)\s*\w{1,4}?)(?:예요|이에요|입니다)[. ]+"
    r"(?P<released>하나|둘|한\s*\w{1,4})[을를]?\s*(?P<event>\w{2,10})하면\s*"
    r"그만큼\s*다시\s*(?P<next>\w{1,12})\s*수\s*(?:있어야죠|있어야\s*해요|있어야\s*합니다)[.! ]*")
_GATE = re.compile(
    r"(?P<submit>(?P<actor>[\w ]{1,20}?)[이가]\s+(?P<subject>[\w ]{1,24}?)\s*"
    r"(?:올려도|등록해도|입력해도|게시해도|제출해도))\s*(?:바로|즉시)\s*(?P<where>[\w ]{1,18}?에)\s*"
    r"(?:뜨|보이|나오|표시되)면\s*안\s*(?:돼요|됩니다)[. ]+"
    r"(?:제가|내가)\s*(?:직접\s*)?(?P<visit>가서\s*보고\s*|방문해서\s*)?"
    r"(?P<button>[\w ]{1,14}?)[을를]\s*눌러야\s*(?:뜨|보이|나오|표시되)는\s*"
    r"(?:거죠|거예요|겁니다)[.! ]*")
_GRACE = re.compile(
    r"(?P<event>[\w ]{1,28}?)(?:이|가)? 끝나고 (?P<time>[1-9]\d{0,3}\s*(?:분|시간|일))까지는 "
    r"(?P<fee>[\w ]{1,16}?(?:요금|비|료))[을를]? 안 (?:받아요|받습니다)[. ]+"
    r"(?P=time)[을를] 넘긴 (?P<who>[\w ]{1,16}?에만) (?P<name>[\w ]{1,16}?(?:요금|비|료))[이가] "
    r"(?:붙는다고|부과된다고|발생한다고) 표시해\s*주세요[.! ]*")
_UNRESOLVED = re.compile(r"아니면|말고|아니라|대신|협의|보류|미정|모르겠|정정|나중에|경우에만|그런데")


def _event(source, body):
    """Rebuild both halves from the source. Never reuse the model's actor assignment."""
    m = _GATE.fullmatch(source)
    if not m or not all(word in body for word in (m['actor'], m['where'], m['button'])):
        return
    if not (grams(m['subject']) & grams(body) and re.search(r"표시|보이|나타", body)
            and re.search(r"않|막|전까지|후에만|눌러야", body)):
        return
    action = "직접 방문해 " if m['visit'] else "직접 "
    return (f"{m['submit']} {m['where']} 바로 표시하지 않습니다. "
            f"의뢰인이 {action}{object_form(m['button'])} 누른 후에만 {m['where']} 표시합니다.")


def _unit_price(source, body):
    m = _PRICE.fullmatch(source)
    if not m or not all(token in body for token in (m['unit'], m['total'], m['exempt'].split()[0])):
        return
    if not (re.search(r"계산|산정|합산",body) and re.search(r"제외|빼고|뺍",body)):
        return
    # Only insert a missing rate or restore its original spelling. A second
    # conflicting price must not be smoothed over as a formatting discrepancy.
    prices = set(re.findall(r"\d+원", _normal(body)))
    if prices and prices != set(re.findall(r"\d+원", _normal(m['rate']))):
        return
    return (f"{m['base']} {m['unit']} 수를 셀 때 {object_form(m['exempt'])} 제외합니다. "
            f"나머지 {m['unit']} 수에 {m['unit']}당 {object_form(m['rate'])} 곱해 {object_form(m['total'])} 계산합니다.")


def _capacity(source, body):
    m = _CAP.fullmatch(source)
    if not m or not all(word in body for word in (m['item'], m['event'], "다시")):
        return
    value = _normal(m['quantity']).replace(" ", "")
    if not re.fullmatch(r"[1-9]\d*[가-힣]{1,4}", value) or not re.search(
            r"(?<!\d)" + value, _normal(body).replace(" ", "")):
        return
    if re.search(r"최소|이상|초과|거절|금지|제외|무제한|없습|않습", body):
        return
    scope = re.sub(r"\s*앞에$", "당", m["scope"])
    return (f"동시에 {m['verb']} 수 있는 {m['item']} 수량은 {scope} {m['quantity']}입니다. "
            f"{object_form(m['released'])} {m['event']}하면 그만큼 다시 {m['next']} 수 있습니다.")


def _wording(source, body):
    """Restore equivalent spelling before checking numeric and temporal equivalence."""
    grace = _GRACE.fullmatch(source)
    if (grace and grace['name'] in body and grams(grace['event']) & grams(body)
            and set(re.findall(r"\d+\s*(?:분|시간|일)", body)) == {grace['time']}
            and re.search(r"않|무료|없",body) and re.search(r"넘긴|초과",body)):
        return (f"{grace['event']} 종료 후 {grace['time']}까지는 {object_form(grace['fee'])} 받지 않습니다. "
                f"{object_form(grace['time'])} 넘긴 {grace['who']} {subject(grace['name'])} 부과된다고 표시합니다.")
    mutual = re.fullmatch(r"([\w ]{2,40}면서 서로 [\w ]{2,38}?[을를]) (만들|꾸밀|작성할|정리할|구성할)래요[.! ]*",source)
    if mutual and re.search(r"작성|생성|구성|기록|정리|만들",body) and len(grams(mutual[1]) & grams(body)) >= 5:
        predicate = {"꾸밀":"작성합니다.", "작성할":"작성합니다.", "정리할":"정리합니다.",
                     "만들":"만듭니다.", "구성할":"구성합니다."}
        return mutual[1].replace("하면서 서로", "하는 동안 서로") + " " + predicate[mutual[2]]
    if re.search(r"일주일\s*전까지\s*한\s*번만", source):
        body = re.sub(r"(?:1\s*주일|한 주|일주일)\s*전까지\s*1\s*(?:회|번)만", "일주일 전까지 한 번만", body)
    if re.search(r"(?:띄워|표시해|보여)\s*주",source):
        body = re.sub(r"표시해\s*주기를\s*원합니다\.$", "표시합니다.", body)
        body = re.sub(r"^의뢰인은 ([^.]{3,48}?) 확인하고자 하며,\s*", r"\1 확인할 수 있도록 ", body)
    if re.search(r"확정하는\s*(?:기능|걸|것)",source) and not _UNRESOLVED.search(source):
        body = re.sub(r"확정합니다\.$", "확정하는 기능을 제공합니다.", body)
    # A corrected exclusion from a calculation does not remove the calculation.
    correction = re.fullmatch(r"([\w ]{2,32}? 수)(?:를)?\s*셀 때 [\w ]{1,25}?도 세라 [\w ]+[?!. ]+"
                              r"반대로 [\w ]+[. ]+([\w ]{1,18}?)[은는을를] 빼고 세어\s*주세요[.! ]*", source)
    if (correction and grams(correction[1]) & grams(body) and "제외" in body
            and re.search(r"세어|셀 때|세는|셉니다",body)):
        return f"{object_form(correction[1])} 셀 때 {object_form(correction[2])} 제외합니다."
    return body


def _focus(source, rows):
    """A story can mention multiple problems while asking for one visible count."""
    parts = re.split(r"(?<=[.!?])\s+", source)
    if len(parts) < 3:
        return
    for index, part in enumerate(parts):
        rest = " ".join(parts[:index] + parts[index+1:])
        if re.search(r"\d|계약|기능|원해|필요|제외|덧붙|주세요|싶어|바랍|해야|정해|예산|알려|(?<!쪽)부터|까지|"
                     r"할\s*수|하지\s*말|안\s*(?:돼|되)|만\s*(?:보|표시)|공개|권한|등록|자동|표시해", rest):
            continue
        count = re.fullmatch(r"([\w ]{1,24}?)(\w+)마다 ([\w ]{1,28}?) (\w+)[이가] 몇 (\w{1,4})인지 "
                             r"([\w ]{1,18}에) (?:나와|떠|표시되어) 있으면 됩니다[.! ]*", part)
        if count and any(r["state"] == "KNOWN" and count[4] in r["text"] and count[6] in r["text"] for r in rows):
            qualifier = re.sub(r"^지금\s+", "", count[3]).replace("비어 있는", "빈")
            label = f"{count[2]}별 {qualifier} {count[4]} 수 표시"
            return dict(title=label,text=part[:count.end(6)]+" 표시합니다.",state="KNOWN")
        show = re.fullmatch(r"([\w ]{2,50}?)\s+각자한테 자기 ([\w ]{1,22})만 보이게 하고 싶어요[.! ]*", part)
        if show and "별로" in show[1]:
            match = next((r for r in rows if r["state"]=="KNOWN" and show[2] in r["text"] and "별" in r["text"]), None)
            if match:
                return dict(title=match["title"],text=f"{show[1]} 각자에게 자기 {show[2]}만 보여 줍니다.",state="KNOWN")


def reconstruct(source, rows):
    if not rows or _UNRESOLVED.search(source):
        return
    if focus := _focus(source, rows):
        return [focus]
    if len(rows) != 1 or rows[0]["state"] != "KNOWN":
        return
    row = rows[0]
    body = row["text"]
    text = (_event(source, body) or _unit_price(source, body) or _capacity(source, body)
            or _wording(source, body))
    if text and text != body and grams(row["title"]) & grams(text):
        return [dict(row, text=text)]
