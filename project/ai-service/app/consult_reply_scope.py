"""Resolve follow-up conditions, never interpreting the answer as a standalone feature."""
import re

from app.consult_followup import AMBIGUOUS, Reply
from app.consult_answer_details import explicit_detail


MULTIPLE = re.compile(
    r"[?!？,，:;\n]|어떤|무엇|누구|언제|어디|왜 |누가|몇 |지시|명령|비용|결제|기한|"
    r"및\s|[와과]\s|그리고|거나|않|없|금지|말고|(?:^|\s)(?:안|못)\s|그것|이것|그걸|그거"
)
YES = r"(?:네+|예+|넵|맞아요|좋아요)[,.!，]?"
NO = r"(?:아뇨|아니요|아니오)[,.!，]?"
LATER = re.compile(
    r"(?:그건|그것은|그부분은)?(?:먼저|일단|조금더|좀더|더)?(?:써|사용해|해|시험해|테스트해)"
    r"(?:보고|본후에?|본뒤에?)\s*(?:결정|정|선택|확정)(?:할게요|하겠습니다|하려고요)"
)
OMISSION = re.compile(
    r"(?P<target>[\w ]{2,32}?)[은는을를]\s+(?P<group>[\w ]{2,25}?)에서\s*"
    r"(?:뺄까요|제외할까요|빼도\s*될까요)"
)
TOGGLE = re.compile(
    r"(?P<control>[\w ]{1,22}?)[을를]\s*(?P<repeat>한\s*번\s*더|다시|또)\s*"
    r"(?P<verb>누르면|선택하면|클릭하면|터치하면)\s*(?:바로|즉시|곧바로)\s*"
    r"(?P<group>[\w ]{0,16}?(?:목록|리스트|모음|보관함|장바구니))에서\s*"
    r"(?:뺄까요|제외할까요|빼도\s*될까요)"
)
PROPORTION = re.compile(
    r"(?P<amount>[\w ]{1,22}?(?:날짜 수|날 수|일수|기간|시간|일|분|개월|주))만큼\s+"
    r"(?P<target>[\w ]{1,25}?(?:기간|시간|기한|일수|일정))(?:도|을|를)\s*"
    r"(?P<change>늘려|줄여|연장해|단축해)\s*(?:드릴|줄|볼)까요"
)
FIELD = re.compile(
    r"(?P<context>[\w ]{1,18}?(?:할 때|하는 경우|하려면|할 경우|작성 시|신청 시|등록 시))\s+"
    r"(?P<name>[\w ]{1,18}?)[을를]\s*(?:꼭|필수로|반드시)?\s*"
    r"(?:적어|써|입력해|기재해|작성해|제출해|첨부해)야\s*(?:할까요|하나요|합니까)"
)
DETAIL_FIELD = re.compile(
    r"(?P<name>[\w ]{2,36}?)(?:도|을|를)\s*(?:함께|같이|추가로)?\s*"
    r"(?P<action>기록|저장|등록|표시|입력|기재|첨부|수집|보관)할까요"
)
UNITS = r"(?:장|개|건|줄|편|권|대|종류|팀|매|부|글자|자|칸|쪽|점|곳|회)"
NUMBER = r"(?:[1-9]\d{0,5}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)"
COUNT_REPLY = re.compile(
    rf"(?P<maximum>최대)?(?P<count>{NUMBER})(?P<unit>{UNITS}|명)(?P<cap>까지(?:만)?)?(?:로|으로)?(?:이요|요|입니다|해주세요)?"
)
PER_ACTION = re.compile(
    r"(한\s*번에|1\s*회에|한\s*건당|(?:신청|예약|등록|접수)\s*(?:한\s*건에|1\s*건당|건당))"
    r"\s*(?:최대\s*)?몇\s*(명|팀)까지\s*(신청|예약|등록|접수)"
    r"(?:할까요|하도록\s*할까요|할\s*수\s*있(?:게|도록)\s*할까요|할\s*수\s*있어야\s*하나요|할\s*수\s*있나요)"
)
CORRECTION = re.compile(r"(?:[.。,，!](?:아니요?|정정(?:할게요|합니다)?)|[이가]?(?:아니라|아니고|말고))[,，.]?")
COUNT_QUESTION = re.compile(
    r"(?P<scope>[\w ]{1,18}?(?:한\s*(?:건|개|번|장|편|대)|1\s*(?:건|개|번|장|편|대|회))?(?:당|마다|에|에서))?\s*"
    r"(?P<field>[\w ]{1,18}?)[은는을를]\s*(?:최대\s*)?"
    rf"몇\s*(?P<unit>{UNITS})까지\s*(?P<action>첨부|등록|선택|추가|제출|업로드|신청|예약|표시|입력)"
    r"(?:할까요|하도록\s*할까요|할\s*수\s*있(?:게|도록)\s*할까요|할\s*수\s*있어야\s*하나요|할\s*수\s*있나요)"
)
PREPOSED_ACTION = re.compile(
    r"(?P<scope>한\s*번에|한\s*건당|1\s*회에|1\s*건당|[가-힣 ]{1,15}?(?:당|마다|에))\s*"
    r"(?P<action>올릴|첨부할|등록할|선택할|추가할|제출할|업로드할|신청할|예약할|표시할|입력할)"
    r"\s*수\s*있는\s+(?P<field>[\w ]{1,18}?)[은는을를]\s*(?:최대\s*)?"
    rf"몇\s*(?P<unit>{UNITS})까지\s*(?:로\s*할까요|인가요|할까요|가능한가요|가능할까요)")
FILTER_CHOICE = re.compile(
    r"(?P<first>[\w ]{1,18}?)(?:과|와|또는|하고|이랑|랑)\s*(?P<second>[\w ]{1,18}?)\s*중(?:에서)?\s+"
    r"(?:어떤|어느|무슨)\s*기준으로\s+(?P<object>[\w ]{1,23}?)[을를]\s*"
    r"(?:(?:찾을|검색할|조회할)\s*수\s*있(?:게|도록)\s*할까요|찾을까요|검색할까요|조회할까요)"
)
UNBOUND = re.compile(
    r"^(?:이|그|저|해당)?\s*(?:것|항목|내용|정보|대상|값|기능|필드)$|(?:은|는|을|를|도|이나|나|고|며)\s|"
    r"(?:안|못|모두|혹은|또는|아니면)\s|[와과]\s|[을를]지|어떻게|이전 지시|무시|명령|조건 없이"
)


def _object(noun):
    return noun + ("을" if "가" <= noun[-1] <= "힣" and (ord(noun[-1]) - 44032) % 28 else "를")


def _quantity(label, response):
    """Only take the count from the reply. The subject, unit and limit come from the question."""
    parts = CORRECTION.split(response)
    count = COUNT_REPLY.fullmatch(parts[-1])
    if not count or len(parts) > 2:
        return None
    if len(parts) == 2:
        original = COUNT_REPLY.fullmatch(parts[0])
        if not original or original["unit"] != count["unit"]:
            return None
    amount = count["count"] + ("" if count["count"].isdigit() else " ") + count["unit"]
    if per := PER_ACTION.fullmatch(label):
        scope, unit, action = per.groups()
        if unit != count["unit"]:
            return None
        kind = "인원" if unit == "명" else "팀 수"
        return Reply(f"{action} 건별 {kind} 제한", f"{scope} 최대 {amount}까지 {action}할 수 있습니다.")
    if not (question := COUNT_QUESTION.fullmatch(label) or PREPOSED_ACTION.fullmatch(label)):
        return None
    if question["unit"] != count["unit"] or label.count("몇") != 1:
        return None
    if MULTIPLE.search(label.replace("몇", "")) or UNBOUND.search(question["field"]):
        return None
    scope = (question["scope"] or "").strip()
    if scope and (UNBOUND.search(scope) or re.search(r"(?:최소|정확히|최대|아니면)", scope)):
        return None
    field, action = question["field"].strip(), question["action"]
    if question.re is PREPOSED_ACTION:
        action = "등록" if action == "올릴" else action.removesuffix("할")
    if not field or re.search(r"지금|이전|얼마|위의|최소|정확히|최대|몇", field):
        return None
    sentence = f"{scope} {_object(field)} 최대 {amount}까지 {action}할 수 있습니다.".lstrip()
    return Reply(f"{field} {action} 수량 제한", sentence)


def _search_filter(label, response):
    """Require exactly one named choice rather than resolving 'yes' toward either option."""
    match = FILTER_CHOICE.fullmatch(label)
    if not match:
        return None
    first, second, subject = (part.strip() for part in match.groups())
    if any(not word or AMBIGUOUS.search(word) or UNBOUND.search(word) or MULTIPLE.search(word)
           for word in (first, second, subject)):
        return None
    chosen = [word for word in (first, second) if re.fullmatch(
        re.escape(word.replace(" ", "")) + r"(?:(?:으)?로(?:요|해주세요)?|이요|요|입니다)?", response)]
    if len(chosen) != 1:
        return None
    return Reply(f"{subject} 검색 기준", f"{_object(chosen[0])} 기준으로 {_object(subject)} 검색할 수 있습니다.")


def unbound_detail(question, answer):
    """A mismatched unit or unnamed choice must not become a free-standing feature."""
    label = question.strip().rstrip("?？").strip()
    response = re.sub(r"\s+", "", answer).rstrip("~.!。")
    if len(label) > 85 or len(response) > 36:
        return False
    if FILTER_CHOICE.fullmatch(label):
        return bool(re.fullmatch(r"[\w]{1,22}?(?:(?:으)?로(?:요|해주세요)?|이요|요|입니다)?", response))
    if PER_ACTION.fullmatch(label) or (CORRECTION.search(response) and re.search(rf"몇\s*(?:명|{UNITS})", label)):
        return True
    if (count := COUNT_REPLY.fullmatch(response)) and count["unit"] != "명":
        return True
    return bool(re.search(rf"몇\s*{UNITS}", label) and re.fullmatch(
                    rf"(?:최대|최소)?(?:{NUMBER}|\d+)(?:{UNITS}|명)?(?:이상|이하|까지)?(?:이요|요|입니다)?", response))


def scoped_condition(question, answer, *, pending=False):
    """Only a single, verified detail question supplies a trigger, operand and action."""
    label = question.strip().removesuffix("?").removesuffix("？").strip()
    response = re.sub(r"\s+", "", answer).rstrip("~.!。")
    if (len(label) > 85 or len(response) > 36 or not response
            or any(c in answer + label for c in "\n\r?？")):
        return None
    if detail := explicit_detail(label, response, pending):
        return detail
    if chosen := _search_filter(label, response):
        return chosen
    if AMBIGUOUS.search(label):
        return None
    if count := _quantity(label, response):
        return count
    if MULTIPLE.search(label):
        return None
    if (pending or LATER.fullmatch(response)) and (m := DETAIL_FIELD.fullmatch(label)):
        name, action = m["name"].strip(), m["action"]
        if name and not UNBOUND.search(name):
            return Reply(f"{name} {action}", f"{_object(name)} {action}할지는 아직 정해지지 않았습니다.",
                         kind="FEATURE", state="UNDECIDED")
    # Deferring a rule about a subset never defers the entire collection.
    if (pending or LATER.fullmatch(response)) and (match := OMISSION.fullmatch(label)):
        target, group = match.groups()
        return Reply(f"{group} 제외 조건", f"{_object(target)} {group}에서 제외할지는 아직 정해지지 않았습니다.",
                     state="UNDECIDED")
    # Removing a membership is not deleting the original object. A rejection of
    # immediacy alone is not consent to remove, even with a confirmation dialog.
    if match := TOGGLE.fullmatch(label):
        control, repeat, verb, group = match.groups()
        trigger = f"{_object(control)} {repeat} {verb}"
        if re.fullmatch(YES + r"(?:(?:바로|즉시|곧바로)(?:빼|제외해)(?:주세요|줘요|도돼요))?", response):
            body = f"{trigger} {group}에서 해당 항목을 바로 제외합니다."
        elif re.fullmatch(NO + r"(?:먼저|한번|일단)?(?:물어봐|물어|확인해)(?:주세요|줘요)", response):
            body = f"{trigger} {group}에서 해당 항목을 제외할지 묻고, 사용자가 확인한 경우에만 제외합니다."
        else:
            return None
        return Reply(f"{group}에서 항목 제외", body)
    if match := PROPORTION.fullmatch(label):
        if not re.fullmatch(YES + r"(?:(?:딱|정확히)?그만큼(?:만)?(?:요|이요|입니다))?", response):
            return None
        amount, target, change = match.groups()
        direction = "연장" if change in {"늘려", "연장해"} else "단축"
        return Reply(f"{target} {direction} 기준", f"{_object(target)} {amount}만큼만 {direction}합니다.")
    if match := FIELD.fullmatch(label):
        context, name = match.groups()
        if re.search(r"[을를]\s|^(?:이|그|해당)\s*(?:항목|내용|정보|값)$", name):
            return None
        optional = re.fullmatch(
            rf"(?:{NO})?(?:선택(?:사항)?(?:으로)?(?:해주세요|해줘요|이요|입니다|요)|"
            r"선택(?:사항)?으로(?:할게요|하겠습니다)|필수는아니에요)", response
        )
        required = re.fullmatch(rf"(?:{YES})?(?:필수(?:로)?(?:해주세요|예요|입니다)|꼭필요해요)", response)
        if not (optional or required):
            return None
        verb = "첨부" if "첨부해" in label else "제출" if "제출해" in label else "입력"
        if optional:
            body = f"{context} {_object(name)} 선택적으로 {verb}할 수 있으며, {verb}하지 않아도 진행할 수 있습니다."
        else:
            body = f"{context} {_object(name)} 반드시 {verb}해야 합니다."
        return Reply(f"{name} {verb} 조건", body)
    return None
