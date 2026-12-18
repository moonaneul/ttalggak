"""Resolve follow-up conditions, never interpreting the answer as a standalone feature."""
import re

from app.consult_followup import AMBIGUOUS, Reply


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


def _object(noun):
    return noun + ("을" if "가" <= noun[-1] <= "힣" and (ord(noun[-1]) - 44032) % 28 else "를")


def scoped_condition(question, answer, *, pending=False):
    """Only a single, verified detail question supplies a trigger, operand and action."""
    label = question.strip().removesuffix("?").removesuffix("？").strip()
    response = re.sub(r"\s+", "", answer).rstrip("~.!。")
    if (len(label) > 85 or len(response) > 36 or not response or AMBIGUOUS.search(label)
            or MULTIPLE.search(label) or any(c in answer for c in "\n\r?？")):
        return None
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
            rf"(?:{NO})?(?:선택(?:사항)?(?:으로)?(?:해주세요|해줘요|이요|입니다|요)|필수는아니에요)", response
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
