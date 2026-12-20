"""Bind a verified reply to its original action without inventing requirements."""
import re

from app.consult_brief import object_form
from app.consult_followup import Reply
from app.consult_operands import UNSAFE, subject
from app.consult_predicate import particle
from app.consult_prompt import QUESTION_LIMIT


_COMPOUND = re.compile(
    r"(?:^|\s)(?:안|못|다만|꼭|직접|일단|오직|만약|혹시|그리고|제외|일부|무조건|필수|어느|무슨|그걸|그것|그거)(?:\s|$)|"
    r"않|없이|여부|제외|아니|하거나|말고|또는|동시에|마다|최대|최소|미정|보류|아직|대신|예산|어떻게|"
    r"(?:하고|하며|지고|리고|했고|거나|만|면|지만|까지만|한테만|[과와])\s|[?!？,:;，\n\r/]|[0-9]")
_DESIRE = (
    r"수\s*있(?:으면\s*(?:좋겠|하겠|해|합니)|게\s*(?:하|만들)고\s*싶|도록\s*해\s*주세|게\s*해\s*주세|어야\s*합니)"
    r"(?:어요|습니다|요|다)"
)
_ACTOR = r"(?P<actor>[가-힣 ]{1,28})[이가은는]\s+"
_TARGET = r"(?P<target>[가-힣 ]{1,24})[을를]\s*"
_RESPONSE = re.compile(
    _ACTOR + r"(?P<where>[가-힣 ]{1,20}?(?:에|에서))?\s*"
    r"(?P<target>댓글|답글|의견|후기|리뷰|답변|메모|질문|평가|평점|감상평)[을를]\s*"
    r"(?P<action>남길|쓸|작성할|등록할|올릴|달|적을)\s*" + _DESIRE)
_RECEIVE = re.compile(
    _TARGET + r"(?P<people>[가-힣 ]{1,19}?)(?:에게서?|한테서?|로부터)\s*"
    r"(?P<action>추천|제안|신청|제보)\s*받고\s*싶(?:어요|습니다)")
_PROGRESS = re.compile(
    _ACTOR + r"(?P<work>[가-힣 ]{1,18}?)[이가은는]\s*어디까지\s*"
    r"(?:진행|완료|처리)?(?:됐|되었)는지\s*(?P<where>[가-힣 ]{1,14}에서)?\s*"
    r"(?:볼|확인할|조회할)\s*" + _DESIRE)
_POST = re.compile(
    _ACTOR + _TARGET + r"(?:올려\s*두는|올리는|등록하는|게시하는|업로드하는)\s*"
    r"(?:곳|공간|게시판|페이지|사이트|웹사이트|앱)[을를]\s*"
    r"만들(?:려고\s*(?:합니다|해요)|고\s*싶(?:어요|습니다)|어\s*주세요)")


def _single(noun):
    return (noun and noun.strip() == noun and not _COMPOUND.search(noun)
            and not re.search(r"^(?:그|그것|그거|이것|이거|그런|어떤|이런|해당|그걸|것|정보|내용|기능)$|"
                              r"(?<!읽)(?<!부)(?<!쓸)[을를]\s(?!읽은 |본 |구매한 |산 |쓴 |주문한 |맡긴 )|"
                              r"[이가은는]\s(?!분|사람|회원)", noun))


def primary_rows(text):
    """Recover the initial request independently of subsequent decisions."""
    brief = text.strip().rstrip(".!。~ ")
    if len(brief) > 115 or UNSAFE.search(brief) or re.search(r"[.?!\n\r]", brief):
        return []
    if m := _RESPONSE.fullmatch(brief):
        actor, where, target, verb = m.groups()
        if _single(actor) and (not where or _single(where)):
            actor = re.sub(r"^제 (?=.+(?:읽은|본) )", "작성자의 ", actor)
            action = "등록" if verb in {"등록할", "올릴"} else "작성"
            context = (where + " ") if where else ""
            body = f"{subject(actor)} {context}{object_form(target)} {verb} 수 있어야 합니다."
            return [(f"{target} {action}", body, "KNOWN")]
    if m := _RECEIVE.fullmatch(brief):
        target, people, action = m.groups()
        if _single(people) and _single(target):
            body = f"{subject(people)} {object_form(target)} {action}할 수 있어야 합니다."
            return [(f"{target} {action} 접수", body, "KNOWN")]
    if m := _PROGRESS.fullmatch(brief):
        actor, work, where = m.groups()
        if _single(actor) and _single(work) and (not where or _single(where)):
            if re.fullmatch(r"(?:맡긴|의뢰한) (?:분|사람|고객)들?", actor):
                actor = f"{object_form(work)} {actor.replace(' 분', ' 사람')}"
            context = (where + " ") if where else ""
            body = f"{subject(actor)} {context}{work} 진행 상황을 확인할 수 있어야 합니다."
            return [(f"{work} 진행 상황 조회", body, "KNOWN")]
    if m := _POST.fullmatch(brief):
        actor, target = m.groups()
        if _single(actor) and _single(target):
            return [(f"{target} 등록", f"{subject(actor)} {object_form(target)} 등록할 수 있어야 합니다.", "KNOWN")]
    return []


_OPERATION = (r"(?P<target>[가-힣 ]{1,24}?)[을를]\s*"
              r"(?P<verb>남길|달|쓸|작성할|올릴|등록할|신청할|조회할|열람할|확인할|볼|예약할|읽을|내려받을)")
_ACCESS = re.compile(
    r"(?:로그인(?:을)?\s*(?:하지\s*않아도|안\s*해도|없이도?)|로그인하지\s*않은\s*(?:분|사람)도)"
    r"\s*" + _OPERATION + r"\s*수\s*있(?:게\s*할까요|도록\s*할까요|어야\s*하나요|나요)")
_LOGIN_CHOICE = " 때 ‘로그인 필수’와 ‘로그인 없이 가능’ 중 어느 쪽인가요"
_ACCESS_RETRY = re.compile(_OPERATION + re.escape(_LOGIN_CHOICE))
_ACCESS_NAME = {
    "남길": "작성", "달": "작성", "쓸": "작성", "올릴": "등록", "볼": "조회",
    "읽을": "열람", "내려받을": "다운로드",
}
_NO_LOGIN = re.compile(
    r"(?:(?:네+|예+|넵|맞아요)[,.!，]*)?로그인(?:을)?(?:안해도|하지않아도|없이도?)"
    r"(?:돼요|되요|됩니다|가능해요|가능합니다|괜찮아요|괜찮습니다|되게해주세요|요)")
_LOGIN_ONLY = re.compile(
    r"(?:(?:아니요|아뇨|아니오)[,.!，]*)?로그인(?:을)?한(?:분|사람|이용자|사용자|회원|고객)들?만"
    r"(?:요|이요|가능해요|가능합니다|되게해주세요|할수있게해주세요)?")
_FORMAT = r"(?:보여\s*(?:드릴|줄)|표시할|나타낼|보여줄)까요"
_OPTION = r"([가-힣A-Za-z%]{1,15}?)(?:으로|로)"
_FORMAT_CHOICE = re.compile(
    r"([가-힣 ]{1,22}?)[을를은는]\s*" + _OPTION + r"\s*(?:" + _FORMAT +
    r")?\s*(?:[,，]\s*(?:아니면\s*)?|아니면\s+|또는\s+|혹은\s+)" + _OPTION + r"\s*" + _FORMAT)
_DEFER = re.compile(
    r"(?:(?:글쎄요|음+)[.,，…]*)?(?:그건|그거는|그부분은)?(?:일단|먼저|아직)?"
    r"(?:[가-힣]{1,12}(?:한테|에게|과|와))?(?:먼저|한번|좀더)?"
    r"(?:(?:물어보|여쭤보|확인해보|상의해보|의논해보)고(?:정|결정|선택)(?:할게요|하겠습니다)|"
    r"(?:물어봐|여쭤봐|상의해봐|의논해봐|확인해봐)야(?:겠어요|합니다|해요|할것같아요|할것같습니다))")
_ATTRIBUTION = re.compile(
    r"(?:어느|어떤)\s+([가-힣]{1,12})[이가]\s*"
    r"(추천|작성|제안|등록|제출|편집|수정|신청|촬영|요청)했는지\s*"
    r"(이름|별명|닉네임|소속|아이디)(?:도|을|를)\s*(?:함께|같이)?\s*" + _FORMAT)
_DISPLAY = re.compile(r"([가-힣 ]{1,25}?)(?:도|을|를)\s*(?:함께|같이)?\s*" + _FORMAT)


def _access_operation(label):
    if len(label) > 85 or UNSAFE.search(label):
        return None
    if access := _ACCESS.fullmatch(label) or _ACCESS_RETRY.fullmatch(label):
        target = access["target"].strip()
        if _single(target) and not re.search(r"(?:이나|나|명의|로그인|다른|회원|운영자|관리자)\s", target):
            return target, access["verb"]
    return None


def access_question(original):
    """Make a negative question explicit, retaining only its verified operation."""
    if operation := _access_operation(original.strip().rstrip("?？").strip()):
        target, verb = operation
        prompt = f"{object_form(target)} {verb}{_LOGIN_CHOICE}?"
        if len(prompt) <= QUESTION_LIMIT:
            return prompt
    return ""


def explicit_detail(label, response, pending):
    """A bare vote cannot decide negative access or a choice between units."""
    if UNSAFE.search(label + response):
        return None
    if access := _access_operation(label):
        target, verb = access
        operation = f"{object_form(target)} {verb} 수 있습니다."
        title = f"{target} {_ACCESS_NAME.get(verb, verb[:-1])} 조건"
        if _LOGIN_ONLY.fullmatch(response) or re.fullmatch(r"로그인필수(?:요|입니다|로해주세요)?", response):
            return Reply(title, "로그인한 사람만 " + operation)
        if _NO_LOGIN.fullmatch(response) or re.fullmatch(r"로그인없이가능(?:이요|입니다|하게해주세요)?", response):
            return Reply(title, "로그인 없이도 " + operation)
        return None
    if choice := _FORMAT_CHOICE.fullmatch(label):
        target, first, second = choice.groups()
        if not all(_single(s) for s in choice.groups()) or first == second:
            return None
        selected = [s for s in (first, second) if re.fullmatch(
            re.escape(s) + r"(?:으로|로)?(?:요|이요|입니다|해주세요|보여주세요|표시해주세요)?", response)]
        if len(selected) == 1:
            unit = selected[0]
            ending = "으로" if particle(unit, "을를") == "을" and (ord(unit[-1])-44032) % 28 != 8 else "로"
            return Reply(f"{target} 표시 방식", f"{object_form(target)} {unit}{ending} 표시합니다.")
        return None
    if not (pending or (_DEFER.fullmatch(response)
                        and not re.search(r"말고|아니|않|제외|포함|공개|안해|필수", response))):
        return None
    if attribution := _ATTRIBUTION.fullmatch(label):
        actor, action, field = attribution.groups()
        target = f"{action}한 {actor}의 {field}"
    elif (display := _DISPLAY.fullmatch(label)) and _single(display[1]):
        target = display[1]
    else:
        return None
    return Reply(target + " 표시", f"{object_form(target)} 표시할지는 아직 정해지지 않았습니다.",
                 kind="FEATURE", state="UNDECIDED")
