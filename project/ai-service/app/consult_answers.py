"""Interpret short consultation replies only within their verified question and source."""
from dataclasses import dataclass, field
from hashlib import sha256
import re

from contracts.v3.adapters.models import Item, Question


def answer_evidence(sources, question_id, answer):
    """Mirror ConsultationInputBuilder. Never select a run by reply text or source order."""
    matches = []
    for sid, text in sources.items():
        if not sid.startswith("answer-"):
            continue
        header, _, body = text.partition("\n")
        match = re.fullmatch(r"\[사장님 상담 답변 / 원 상담 ([1-9][0-9]{0,18}) / 질문 (.+)\]", header)
        if not match or match[2] != question_id:
            continue
        expected = "answer-" + sha256(f"{match[1]}:{question_id}".encode()).hexdigest()
        suffix = f"\n답변: {answer}"
        question = body.removesuffix(suffix)
        if (sid != expected or not body.endswith(suffix) or not question.strip()
                or "\n답변:" in question):
            return None, None
        matches.append((sid, question))
    # Java supplies exactly one saved turn per question in this draft revision.
    return matches[0] if len(matches) == 1 else (None, None)


# Use complete replies. A "yes" followed by a qualification must not drop the qualification.
AFFIRM = re.compile(
    r"(?:(?:네+|예+|넵|응|맞아요|좋아요|그래요|그렇습니다|맞습니다)\s*[,!.~]?\s*)?"
    r"(?:그(?:랬|렇게\s*(?:했|됐|되었))으면\s*좋겠(?:어요|습니다)|"
    r"(?:그게|그\s*방법이|그\s*방식이|그렇게\s*하는\s*게)\s*좋(?:아요|습니다|겠어요|겠습니다|겠네요)|"
    r"그렇게\s*(?:해\s*주(?:세요|시면\s*좋겠어요)|하면\s*좋겠어요)|부탁드려요)?[.!\s~]*"
)
# Classify the whole utterance. A named exception, alternative, or time limit
# after the reply belongs to the normal evidence path, never to this shortcut.
REFERENT = r"(?:(?:그건|그거는|그것은|그걸|그거|그부분은|그기능은|그항목은|그부분도)[,，]?)?"
YES_PREFIX = r"(?:(?:네+|예+|넵|응|맞아요|좋아요)[,，.!~]*)?"
NO_WORD = r"(?:아니요|아니오|아뇨)"
NO_PREFIX = r"(?:" + NO_WORD + r"[,，.!~]*)?"
NEED = r"(?:필수(?:예요|이에요|에요|입니다|로요|로해주세요)?|필요(?:해요|합니다|한기능입니다))"
REQUIRED = re.compile(
    YES_PREFIX + REFERENT + r"(?:(?:꼭|반드시)?" + NEED +
    r"|(?:꼭|반드시)(?:이?요|(?:넣어|포함해|추가해|해)(?:주세요|줘요?)|해야(?:해요|합니다))?)[.!~。]*"
)
NOT_REQUIRED = re.compile(
    NO_PREFIX + REFERENT + r"(?:필수(?:는|가)?아(?:니에요|니예요|닙니다)|선택사항(?:이에요|입니다)|"
    r"없어도(?:돼요|되요|됩니다|괜찮아요|괜찮습니다))[.!~。]*"
)
IN_SCOPE = re.compile(
    YES_PREFIX + REFERENT + r"(?:넣어|포함해|추가해|지원해|진행해|해)(?:주세요|주시면좋겠어요|줘요?)[.!~。]*"
)
DECLINE = re.compile(
    r"(?:" + NO_WORD + r"|" + NO_PREFIX + REFERENT + r"(?:이번(?:엔|에는|에)|이번범위에서)?"
    r"(?:(?:빼|제외해|생략해)(?:요|고요|주세요|줘요?|주시면좋겠어요|도돼요)|뺄게요|"
    r"(?:제외|생략)(?:합니다|할게요)?|안(?:해|넣어|보내)(?:주셔|셔)?도(?:돼요|됩니다)|"
    r"필요(?:가|는)?없(?:어요|습니다)|필요하지않(?:아요|습니다)|하지말아주세요))[.!~。]*"
)
CONSIDERING = re.compile(
    r"(?:(?:글쎄요|음+)[,，. …]*)?" + REFERENT + r"(?:아직[은도]?|일단|우선|지금은)?(?:좀더|조금더|더|조금|좀|한번)?"
    r"(?:(?:생각|고민|검토)(?:을|를)?(?:좀|더|좀더)?(?:해)?(?:볼게요|보겠습니다|봐야(?:겠어요|해요|합니다)|할게요|하겠습니다)|"
    r"(?:나중에|추후에?|다음에|이따가)(?:정|결정|선택|확정)(?:할게요|하겠습니다)|"
    r"(?:(?![가-힣]*(?:제외|빼고|말고|포함|필수|정했|않))[가-힣]{1,12}(?:과|와|이랑|랑))?"
    r"(?:상의|협의|논의)(?:하고|한후에?|한뒤에?)"
    r"(?:정|결정|확정)(?:할게요|하겠습니다)|"
    r"(?:보류|유보)(?:할게요|하겠습니다|해주세요))[.!~。…]*"
)
QUALIFIED = re.compile(r"(?:네+|예+|넵|응|맞아요)\s*[,!.]?\s*(?:단,?\s*)?([가-힣0-9 ]{1,26}?(?:에만|에서만|까지만|일만|때만|후에만|만))요?[.!~]*")
REPLY_PREFIX = re.compile(r"^(?:네+|예+|넵|응|아니요|아니오|아뇨)(?:\s*[,!.]\s*|\s+)")
HEADCOUNT = re.compile(r"(?P<prefix>최대|최소|정원)?\s*(?P<n>\d[\d,]*)\s*명(?:까지|으로|입니다|으로\s*제한|이요|요)?[.!。]?$")
CAPACITY = re.compile(r"신청\s*인원|인원\s*제한|정원|몇\s*명|참여\s*가능\s*인원|인원수|최대\s*인원")
INTERVAL = re.compile(r"(\d{1,3})\s*(시간|분|일)\s*(이내|안|전까지|전|후)(?:입니다|이에요|요)?[.!。]?$")
# Distinguish an undecided choice from a refusal to deliver the feature.
# The same decision may be a verb (정하지 못했다), a noun plus an auxiliary
# (결정을 못 했다), or a passive form (선택이 안 됐다).
CHOICE = r"(?:결정|확정|선택|판단)"
CHOICE_FORM = (
    r"(?:(?:아직|지금은|현재는|여태)\s*)?(?:"
    + CHOICE + r"(?:을|를|은|는|이|가|도)?\s*(?:(?:아직|잘)\s*)?"
    r"(?:(?:안|못)\s*(?:했|하겠|해|함|내렸|내리겠|내려|됐|되었|된)|"
    r"(?:하|내리|되)지\s*(?:않았|못했|못하겠|못해|않은|않음|못한))|"
    r"(?:안|못)\s*(?:" + CHOICE + r"|정)(?:했|해|하겠|한)|"
    r"(?:정하|정해지)지\s*(?:않았|못했|못하겠|못해|않은|않음|못한)|"
    r"(?:안|못)\s*(?:정해졌|골랐|고르겠))"
)
DEFERRED_DECISION = re.compile(CHOICE_FORM)
UNKNOWN = re.compile(
    r"(?:그건|그건요|그부분은|그거는|그거요|그것은|그건아직|그문제는)?(?:아직[은도]?|잘|지금은|저도|현재는)*"
    r"(?:(?:마음|의견|입장|생각|방향)(?:은|을|이|도))?(?:아직|잘)*"
    r"(?:모르겠(?:어요|습니다|는데요|네요|다|어)|몰라요?|"
    + CHOICE_FORM + r"(?:어요|습니다|는데요|네요|었어요|요|상태예요|상태입니다|어|다)?|"
    r"(?:미정|고민중|검토중|보류)(?:입니다|이에요|예요)?)[.!~。…]*"
)
REASON_END = r"(?:이라서?|라서|여서|어서|아서|해서|워서|와서|돼서|느라|때문에|니까|보니|탓에|인데)"
EXPLANATION = re.compile(r"^[^.!?。]{1,45}?" + REASON_END + r"[,，]?")
UNKNOWN_COST = re.compile(
    r"(?:(?:예산|비용|금액|개발비|가격)(?:은|는|이|을|도)?)?(?:얼마(?:나|정도|쯤)?"
    r"(?:가|를)?(?:드는지|들지|들어가는지|들어갈지|드는지도|필요한지|인지|일지)(?:도|는)?|"
    r"(?:예산|비용|금액|개발비|가격)(?:은|는|이|을|도)?)"
)
INCOMPLETE_TOPIC = re.compile(
    r"(?:" + REASON_END + r"|인지는|지도|건지|인걸|어려워|했는데|하니까|하다가)$|"
    r"^(?:그건|그걸|그거|아직|좀|처음|처음이|저도|저는|글쎄요?|음+|어+|모르겠|결정|선택|마음|방향|생각|의견)$"
)


def has_no_decision(compact):
    if UNKNOWN.fullmatch(compact) or CONSIDERING.fullmatch(compact):
        return True
    context = EXPLANATION.match(compact)
    return bool(context and UNKNOWN.fullmatch(compact[context.end():]))


def unpriced(compact):
    subject = UNKNOWN_COST.match(compact)
    return bool(subject and has_no_decision(compact[subject.end():]))
PRICE_QUESTION = re.compile(
    r"(?:얼마(?:나|정도|쯤|가|정도나)?(?:드|들|나오|인가|예요|일까|할까|정도일|정도예|입니까)|"
    r"(?:예상)?(?:견적|개발비|비용|가격|예산)(?:은|는|을|이|이얼마|좀)?(?:어느정도|알고싶|알려|문의|궁금|부탁|받고싶|이궁금|얼마|어떻게되))"
)
QUOTE_REQUEST = re.compile(
    r"(?:먼저|우선|일단)?(?:개발|예상|대략적인)?견적(?:서)?(?:을|만|부터)?(?:좀)?"
    r"(?:(?:받아보|받)고싶(?:어요|습니다|은데요)|받아볼게요|요청(?:합니다|할게요|해요|드려요))[.!~。]*"
)
MONTH_COUNTS = dict(zip("한두세네일이삼사오육칠팔구십", (1, 2, 3, 4, *range(1, 11))))
SCHEDULE_PREFIX = r"(?:(?:희망)?(?:개발|작업|제작|완료|납품|납기|기간|일정)(?:기간|일정)?(?:은|는|까지)?[:：]?)?"
DURATION = re.compile(
    SCHEDULE_PREFIX + r"(?P<prefix>최대|약|대략)?"
    r"(?P<n>[1-9][0-9]{0,2}|[한두세네일이삼사오육칠팔구십](?=개월|달))"
    r"(?P<unit>개월|달|주일|주|일)(?P<limit>이내|내|안|정도)?(?:으로|에|로)?"
    r"(?:(?:개발|작업|제작|완료|납품|마무리|끝)(?:이|가|을|를|해|했|났)?)?"
    r"(?:(?:되었|됐|였|이었|했|끝났|완료했)으면(?:좋겠어요|좋겠습니다|합니다)|"
    r"부탁(?:드려요|합니다)|희망(?:해요|합니다)|해주세요|면좋겠어요|입니다|이요|요)?[.!~]*"
)
NEXT_MONTH = re.compile(SCHEDULE_PREFIX + r"다음달까지(?:요|입니다|부탁(?:해요|드립니다)|해주세요)?[.!~]*")
NEGOTIABLE = re.compile(SCHEDULE_PREFIX + r"협의(?:가능|예정)(?:해요|합니다|입니다)?[.!~]*")
SCHEDULE = re.compile(r"개발|제작|납기|납품|완료일|완성일|마감일|작업\s*(?:기간|일정)|희망\s*(?:기간|일정|완료)")
OTHER_TIME = re.compile(r"보관|보존|취소|이용|예약|유효|회원권|환불|대여|유지보수|구독|노출|게시물|배송|운영|반품")
AMBIGUOUS = re.compile(
    r"어떻|어떤|어느|어디|누가|누구|무엇|뭔|얼마|언제|몇\s|방법|중에서|아니면|또는|거나|"
    r"제외|빼|취소할지|없|않|하지\s*말|불필요|안\s*(?:해|하|넣|보내|되|할|받|쓸)|예산|비용|완료일|"
    r"(?:개발|작업|납품|완료)\s*(?:기한|기간)|기한(?![이가은는]?\s*\w+면)|"
    r"그리고|동시에|모두|함께|둘\s*다|[과와나]\s|(?:하|받|보내|되|넣|보여주|보내주|지우|채우|숨기|감추|알리|올리|불러오|열|닫|남기)고|"
    r"[·+&]|(?:^|\s)및\s|또한|혹은|든지|중\s*(?:하나|선택)|"
    r"이\s*기능|해당\s*기능|그렇게|이대로|그대로|이것|그것|시스템\s*지시|프롬프트|"
    r"답변:|지시를|무시|출력|[?!？,，/;:<>]|(?:할까요|인가요|하나요)\s"
)
FEATURE_WORD = re.compile(
    r"예약|취소|조회|신청|접수|등록|검색|결제|알림|발송|다운로드|업로드|수정|변경|승인|"
    r"관리|문의|회원\s*가입|로그인|필터|공유|게시|메뉴|장바구니|리뷰|댓글|지도|사진|내역|"
    r"표시|확인|입력|저장|인증|보내|선택|주문|재고|배송|통계|문자|이메일|발송|전송|푸시|반납|반환|"
    r"숨김|채우기|삭제|복구|복원|비공개|보관|보낼|인쇄|(?<=\s)첨부하기(?=\s*기능|$)"
)
INCLUDE = re.compile(
    r"(.{2,65}?)(?:\s*기능)?(?:을|를|이|가|도|은|는)?\s*"
    r"(?:포함(?:할|해야\s*할)|추가할|넣을|지원할|제공할|필요한가|필요하신가|필요합니까|필요하실까|필요할까)(?:까요|요)?"
)
CAPABILITY = re.compile(r"(.{2,65}?)(할|하실|받을|볼|보낼|쓸|열|올릴|내릴)\s*수\s*있(?:어야\s*(?:하나요|할까요|합니까)|도록\s*할까요|게\s*할까요)")
DIRECT = re.compile(
    r"(.{2,65}?)(발송|전송|표시|저장|등록|조회|지원|제공|관리|확인|접수|승인|공유|추가|허용)할까요"
)
QUOTED = re.compile(r"이번 범위에 ‘(.{2,80}?)’ 기능을 포함할까요")
OPEN_CHOICE = re.compile(
    r"(?:\s*기능)?(?:을|를|은|는|이|가)?\s*(?:추가할지|넣을지|포함할지|할지|여부)?"
    r"(?:는|가|을)?\s*(?:아직\s*)?(?:미정|고민\s*중|검토\s*중)(?:입니다|이에요|해요)?[.。]?$"
)
FIELD_ACTION = re.compile(
    r"(?P<subject>[\w ]{1,62}?)(?:을|를|은|는)?\s*"
    r"(?P<obligation>꼭|반드시|필수로|의무적으로)?\s*"
    r"(?P<action>입력|기재|작성|선택|첨부|제출|업로드)"
    r"(?P<ending>하(?:게|도록)\s*(?:할까요|해야\s*하나요)|해야\s*(?:하나요|합니까|할까요)|"
    r"해야만?\s*(?P<gate>접수|제출|저장|완료|등록|신청|발송|예약|결제|진행|이용)"
    r"\s*(?:(?:되|할\s*수\s*있)(?:게|도록)\s*할까요|할\s*수\s*있나요|되나요)|"
    r"(?:을|를|이|가|은|는)?\s*필수(?:인가요|입니까|로\s*할까요))"
)


def field_obligation(question, required, no, unknown):
    """Rejecting a requirement does not reject the form, the input, or the workflow."""
    label = question.strip().rstrip("?？").strip()
    if AMBIGUOUS.search(label):
        return None
    field = FIELD_ACTION.fullmatch(label)
    if not field or not (required or field["obligation"] or re.search("해야|필수", field["ending"])):
        return None
    subject = field["subject"].strip()
    name = re.sub(r"^.+?(?:할\s*때|할\s*경우|하려면|\s시)\s+", "", subject)
    if (not name or re.search(r"^(?:해당|그|이)?\s*(?:항목|정보|내용|필드|값)$", name)
            or re.search(r"(?:할\s*때|할\s*경우|하려면|\s시|필수로|반드시|꼭)$|(?:^|\s)(?:안|못|말고)(?:\s|$)", name)):
        return None
    action = field["action"]
    particle = "을" if "가" <= name[-1] <= "힣" and (ord(name[-1]) - 0xAC00) % 28 else "를"
    key = "field_" + sha256(f"{subject}:{action}{field['gate'] or ''}".encode()).hexdigest()[:14]
    title = f"{name} {action}"
    if gate := field["gate"]:
        if unknown:
            return key, title + " 조건", f"{gate}할 때 {subject}{particle} 반드시 {action}해야 할지는 아직 정해지지 않았습니다."
        if no:
            return key, title + " 선택 사항", f"{subject}{particle} {action}할 수 있고, {name} 없이도 {gate}할 수 있습니다."
        return key, title + " 필수", f"{gate}하려면 {subject}{particle} 반드시 {action}해야 합니다."
    if unknown:
        return key, title + " 조건", f"{subject}{particle} 반드시 {action}해야 할지는 아직 정해지지 않았습니다."
    if no:
        return key, title + " 조건", f"{subject}{particle} {action}하지 않아도 됩니다."
    return key, title + " 필수", f"{subject}{particle} 반드시 {action}해야 합니다."


def scope_decision(name, excluded):
    """Keep the full trigger, object and addressee of a verified delivery verb."""
    delivery = re.fullmatch(r"(.+?)(?:도|을|를)?\s*(보내는|발송하는|전송하는) 기능", name)
    if delivery:
        channel = "전송" if delivery[2] == "전송하는" else "발송"
        title = f"{delivery[1].strip()} {channel}"
        if excluded:
            return title, f"{name}은 이번 작업에서 제외합니다."
        return title, f"{name}의 포함 여부는 아직 정해지지 않았습니다."
    if excluded:
        return name, f"이번 작업 범위에서 ‘{name}’ 항목을 제외합니다."
    return name, f"‘{name}’ 항목의 포함 여부는 아직 정해지지 않았습니다."


# Future stem, modifier, polite request form -> title noun, modifier and
# declarative. Only the final verb changes. Conditions and operands come from
# the saved question and must survive even when the answer is just one word.
ACTION_FORMS = {
    ("숨길", "숨기는", "숨겨"): ("숨김", "숨기는", "숨깁니다"),
    ("감출", "감추는", "감춰"): ("숨김", "숨기는", "숨깁니다"),
    ("지울", "지우는", "지워"): ("삭제", "삭제하는", "삭제합니다"),
    ("채울", "채우는", "채워"): ("채우기", "채우는", "채웁니다"),
    ("알릴", "알리는", "알려"): ("알림", "알리는", "알립니다"),
    ("내려받을", "내려받는", "내려받아"): ("다운로드", "내려받는", "내려받습니다"),
    ("올릴", "올리는", "올려"): ("올리기", "올리는", "올립니다"),
    ("비울", "비우는", "비워"): ("비우기", "비우는", "비웁니다"),
    ("보여줄", "보여주는", "보여"): ("표시", "보여 주는", "보여 줍니다"),
    ("내보낼", "내보내는", "내보내"): ("내보내기", "내보내는", "내보냅니다"),
    ("비공개할", "비공개하는", "비공개해"): ("비공개", "비공개로 설정하는", "비공개로 설정합니다"),
    ("비공개로 할", "비공개로 하는", "비공개로 해"): ("비공개", "비공개로 설정하는", "비공개로 설정합니다"),
}
for _noun in ("삭제", "보관", "복원", "복구", "공개", "복사", "이동", "갱신", "다운로드", "업로드", "기억", "게시",
              "저장", "변환", "인쇄", "수정", "정렬", "분류", "통지", "출력", "공유", "열람", "전송"):
    ACTION_FORMS[(_noun + "할", _noun + "하는", _noun + "해")] = (_noun, _noun + "하는", _noun + "합니다")


@dataclass(frozen=True)
class SingleAction:
    title: str
    activity: str
    statement: str

    def describe(self, required, no, unknown):
        if no:
            return "EXCLUDED", f"{self.activity} 기능은 이번 작업에서 제외합니다."
        if unknown:
            return "UNDECIDED", f"{self.activity} 기능의 포함 여부는 아직 정해지지 않았습니다."
        if required:
            return "KNOWN", f"{self.activity} 기능은 필수입니다."
        return "KNOWN", self.statement


BATCH = re.compile(r"한꺼번에|한\s*번에|일괄(?:로|적으로)?|한데\s*모아|모두")
UNBOUND_ACTION = re.compile(
    r"무슨|몇|며칠|어찌|어떨|왜\s|(?:^|\s)(?:안|못|말고|그걸|이걸|저걸|그거|이거|저거)(?:\s|$)|"
    r"(?:^|\s)(?:그|이|저|해당)\s*(?:대상|항목|내용|것|기능)(?:[을를도])?(?:\s|$)|"
    r"^(?:지금|바로|자동으로|한꺼번에|일괄로?|미리|대신|먼저)$|[.!。]"
)
PASSIVE_OPERATION = re.compile(
    r"(?:(?P<trigger>[\w ]{2,42}?(?:면|때|시|후|전))\s+(?:(?P<then>그때|그\s*시각에)\s+)?)?"
    r"(?P<item>[\w ]{1,32}?)(?P<particle>[이가])\s*"
    r"(?P<method>자동으로|자동|바로|즉시|한꺼번에|일괄로)?\s*"
    r"(?P<verb>올라가|(?:게시|발송|등록|저장|접수|전송|공개|갱신|삭제|복원|보관)되)"
    r"(?:게|도록)\s*할까요"
)


def passive_operation(match):
    """Preserve the triggering event separately from the subject of a resulting action."""
    item = match["item"].strip()
    if UNBOUND_ACTION.search(item) or re.search(r"^(?:그|해당|이)?\s*(?:것|거|대상|항목|결과)$", item):
        return None
    verb = match["verb"]
    if verb == "올라가":
        # A price, score or ranking can rise too. Only a publication has this sense.
        if not re.search(r"(?:글|게시물|공지|공지사항|공고|소식|안내문|기사|콘텐츠|포스팅)$", item):
            return None
        verb = "게시되"
    trigger = match["trigger"] or ""
    then = match["then"] or ""
    if then and re.search(r"시간|시각|시점", trigger):
        then = "지정한 시각에"
    method = "자동으로" if match["method"] == "자동" else match["method"]
    lead = " ".join(v for v in (trigger, then, item + match["particle"], method) if v)
    title = " ".join(v for v in (trigger, item, (method or "").replace("자동으로", "자동"), verb[:-1]) if v)
    return SingleAction(title, f"{lead} {verb}는", f"{lead} {verb[:-1]}됩니다.")


def single_action(question):
    """Parse a single opt-in, preserving the entire object and event before the verb."""
    label = question.strip().rstrip("?？").strip()
    # '모두' can describe a batch of one named object, never a list of actions.
    if len(label) > 82:
        return None
    checked = re.sub(r"(?<=[을를])\s+모두(?=\s)", " 일괄", label)
    # Only the print verb of a named object can have this sense. Instructional
    # uses of "output" are rejected by the existing ambiguity guard.
    if not re.search(r"무시|프롬프트|명령|지시|답변|시스템|대화|모델|형식", checked):
        checked = re.sub(r"(?<=[을를])\s+출력할(?=\s*수)", " 인쇄할", checked)
    if AMBIGUOUS.search(checked):
        return None
    if passive := PASSIVE_OPERATION.fullmatch(label):
        return passive_operation(passive)
    include = INCLUDE.fullmatch(label)
    capability = re.fullmatch(r"(.+?)\s*수(?:도)?\s*있(?:게\s*할까요|도록\s*할까요|어야\s*하나요)", label)
    if include:
        stem = include[1].strip()
    elif capability:
        stem = capability[1].strip()
    elif label.endswith("까요"):
        stem = label[:-2].rstrip()
    else:
        return None
    polite = re.search(r"\s*(?:드릴|줄|둘|놓을)$", stem)
    for (future, modifier, request), (noun, activity, predicate) in ACTION_FORMS.items():
        if include:
            suffix = modifier
        elif polite and stem[:polite.start()].endswith(request):
            suffix = request + polite[0]
        else:
            suffix = future
        if not stem.endswith(suffix):
            continue
        clause = stem[:-len(suffix)].strip()
        if not clause or UNBOUND_ACTION.search(clause):
            return None
        # A bare adverb, pronoun or unsupported pair of operations cannot be
        # interpreted as an object. Notifications may instead have a trigger.
        # A trigger can mention a separate object. Only the direct object
        # of the final action can justify hiding, deleting or changing data.
        operand = re.split(r"(?:(?<!화)면|때(?:마다|까지|부터)?|\s(?:후|뒤|전)에?)(?:\s+|$)", clause)[-1]
        targets = re.findall(r"\w+[을를](?!\s*때)(?=\s|$)", operand)
        event = re.search(r"때(?:마다)?|면|(?:시간|시각|전|후|당일|분|시)에|마다|에게|한테|(?:으)?로$", clause)
        if len(targets) > 1 or (not targets and not (noun in {"알림", "통지"} and event)):
            return None
        name = re.sub(r"[을를](?=$|\s+(?:자동으로|자동|한꺼번에|한\s*번에|일괄|미리|모두))", "", clause)
        name = BATCH.sub("일괄", name).replace("자동으로", "자동")
        if noun in {"알림", "통지"}:
            name = re.sub(r"(?:으)?로$", "", name)
        if capability:
            return SingleAction(f"{name} {noun}", f"{stem} 수 있는", f"{stem} 수 있어야 합니다.")
        return SingleAction(f"{name} {noun}", f"{clause} {activity}", f"{clause} {predicate}.")
    return None


def pending_name(text):
    match = OPEN_CHOICE.search(text)
    return text[:match.start()].strip() if match and match.start() else None


# A display order is a constraint on a collection. Neither the collection
# nor a date field should be guessed from a bare "oldest first".
ORDER_QUESTION = re.compile(
    r"(?P<collection>[\w ]{2,40}?)(?:은|는|을|를)\s*"
    r"(?:(?:어떤|무슨|어느)\s*(?:순서|기준|순)(?:으?로)|어떻게)\s*"
    r"(?:정렬할|표시할|나열할|배치할|보여\s*(?:드릴|줄))까요[?？]?"
)
ORDER_REPLY = re.compile(
    r"(?P<field>[\w ]{0,28}?)(?P<order>오래된|이른|빠른|늦은|높은|낮은|많은|적은|최근|최신|가나다|오름차|내림차)"
    r"\s*순(?:서)?(?:으?로)?(?:이요|요|입니다|으로요|로요|\s*(?:해|보여|정렬해)\s*주세요)?[.!~。]*"
)


def order_rule(question, reply, unknown):
    if not question:
        return None
    collection = question["collection"].strip()
    if AMBIGUOUS.search(collection) or UNBOUND_ACTION.search(collection):
        return None
    key = "order_" + sha256(collection.encode()).hexdigest()[:14]
    title = f"{collection} 정렬 기준"
    if unknown:
        return key, title, f"{title}은 아직 정해지지 않았습니다."
    if not reply:
        return None
    field = re.sub(r"(?:[을를])?\s*기준(?:으로)?$", "", reply["field"].strip())
    if len(field) > 1 and "가" <= field[-2] <= "힣":
        suffix = "이" if (ord(field[-2]) - 0xAC00) % 28 else "가"
        field = field.removesuffix(suffix)
    mode = reply["order"]
    if (not field or AMBIGUOUS.search(field) or UNBOUND_ACTION.search(field)
            or re.search(r"미정|잘못|할지|말고|모르|이거나|혹은|먼저|다음|[이고]나|중에|그냥|순으로|"
                         r"^(?:가장|제일|가능하면|되도록|가급적|그건|그것|저는|꼭|이왕이면|음+)$", field)):
        return None
    topic = "은" if "가" <= collection[-1] <= "힣" and (ord(collection[-1]) - 0xAC00) % 28 else "는"
    if mode in {"가나다", "오름차", "내림차"}:
        order = f"{field} 기준 {mode}순으로"
    else:
        particle = "이" if "가" <= field[-1] <= "힣" and (ord(field[-1]) - 0xAC00) % 28 else "가"
        modifier = mode + "인" if mode in {"최근", "최신"} else mode
        order = f"{field}{particle} {modifier} 것부터"
    return key, title, f"{collection}{topic} {order} 표시합니다."


def confirmed_feature(question):
    """Recognize single, positive opt-ins. Never generate a feature from an open question."""
    label = question.strip().rstrip("?？").strip()
    quoted = QUOTED.fullmatch(label)
    if quoted:
        noun = pending_name(quoted[1]) or quoted[1]
        label = f"{noun} 기능을 포함할까요"
    if AMBIGUOUS.search(label) or not FEATURE_WORD.search(label):
        return None
    capability = CAPABILITY.fullmatch(label)
    if capability:
        verb = capability[1].strip()
        return f"{verb}{capability[2]} 수 있는 기능", f"{verb}{capability[2]} 수 있어야 합니다."
    include = INCLUDE.fullmatch(label)
    if include:
        name = include[1].strip()
        if FEATURE_WORD.search(name) and not re.search(r"할지|미정|고민|여부", name):
            return name, f"{name} 기능을 포함합니다."
    action = DIRECT.fullmatch(label)
    if action:
        phrase = action[1] + action[2]
        return f"{phrase}하는 기능", f"{phrase}합니다."
    if label.endswith("보낼까요"):
        phrase = label.removesuffix("보낼까요")
        return f"{phrase}보내는 기능", f"{phrase}보냅니다."
    return None


@dataclass
class Reviewed:
    handled: set = field(default_factory=set)
    items: list = field(default_factory=list)
    questions: dict = field(default_factory=dict)
    # Only complete, authenticated limits formed by the rules below. Keep
    # the entire card so a changed title, body or citation cannot inherit it.
    independent_limits: list = field(default_factory=list)

    def clarify(self, answer, *, original=""):
        from app.consult_answer_details import access_question

        qid = answer["question_id"]
        prompt = {
            "q-budget": "희망 예산은 얼마인가요? 아직 정하지 않았다면 견적을 요청하시겠어요?",
            "q-delivery_date": "언제까지 개발을 마치면 될까요? 일정은 협의할 수 있나요?",
        }.get(qid, "어떤 기능을 어떻게 사용하고 싶으세요?")
        alternatives = re.match(r"^([\w ]{2,26}?)\s+(?:또는|아니면|혹은)\s+([\w ]{2,26}?)\s+중", original)
        if qid == "q-detail" and (retry := access_question(original)):
            prompt = retry
        elif alternatives:
            prompt = f"‘{alternatives[1]}’와 ‘{alternatives[2]}’ 중 어느 기능을 포함할까요?"
        elif re.search(r"정렬|순서|어떤\s*순", original):
            prompt = "어떤 항목을 기준으로 어떤 순서로 표시할까요?"
        elif re.search(r"입력|첨부|제출|선택", original) and re.search(r"꼭|필수|반드시|해야", original):
            prompt = "어떤 항목이 필수이고 어떤 항목이 선택 사항인가요?"
        elif original and "취소" in original and re.search(r"언제|몇|며칠|기한", original):
            prompt = "어떤 시점을 기준으로 언제까지 취소할 수 있나요?"
        self.questions[qid] = Question(
            question_id=qid, related_item_ids=[],
            question=prompt,
            reason=("이전 답변만으로는 요청 범위를 정하기 어려워요. 원하는 내용을 구체적으로 적어 주세요."
                    if original else "이전 질문과 답변을 연결할 수 없어요. 원하는 내용을 다시 적어 주세요."),
        )


def schedule_reply(compact):
    if NEXT_MONTH.fullmatch(compact):
        return "KNOWN", "다음 달까지 개발을 마치길 희망합니다."
    if NEGOTIABLE.fullmatch(compact):
        return "UNDECIDED", "개발 일정은 협의할 수 있습니다."
    duration = DURATION.fullmatch(compact)
    if not duration:
        return None
    unit = {"달": "개월", "주일": "주"}.get(duration["unit"], duration["unit"])
    number = MONTH_COUNTS.get(duration["n"], duration["n"])
    period = f"{number}{unit}"
    if duration["prefix"] == "최대" or duration["limit"] in ("내", "이내", "안"):
        return "KNOWN", f"{period} 이내에 개발을 마치길 희망합니다."
    if duration["prefix"] or duration["limit"]:
        period += " 정도"
    return "KNOWN", f"희망하는 개발 기간은 {period}입니다."


def project_example_answer(answer):
    """Non-numeric project replies use the same path alone and in a batch."""
    compact = re.sub(r"\s+", "", answer["text"])
    return (answer["question_id"] == "q-budget" and QUOTE_REQUEST.fullmatch(compact)
            or answer["question_id"] == "q-delivery_date" and NEGOTIABLE.fullmatch(compact))


def review_answers(answers, quotes, draft_id, blocked):
    from app.consult_decision import FieldQuestion, decision, needs_context
    from app.consult_followup import constraint
    from app.consult_reply_scope import scoped_condition, unbound_detail
    review = Reviewed()
    for answer in answers:
        ref = answer["ref"]
        question = answer["question"] or ""
        text, sid = quotes[ref]
        stripped = text.strip()
        compact = re.sub(r"\s+", "", stripped)
        if not compact:
            continue
        qid = answer["question_id"]
        topic = qid.removeprefix("q-")
        required = bool(REQUIRED.fullmatch(compact))
        optional = bool(NOT_REQUIRED.fullmatch(compact))
        yes = bool(required or IN_SCOPE.fullmatch(compact)
                   or AFFIRM.fullmatch(stripped) and re.search("[가-힣]", stripped))
        no = bool(DECLINE.fullmatch(compact))
        if not sid or not question or blocked.search(question) or blocked.search(text):
            review.handled.add(ref)
            review.clarify(answer)
            continue
        period = schedule_reply(compact)
        schedule = (topic == "delivery_date" or SCHEDULE.search(question)
                    or re.match("개발|작업|제작|완료|납품|납기|일정", compact))
        price = (PRICE_QUESTION.search(compact) and not re.search(r"\d|[.。!?]\s*\S|제외|빼고|빼\s*주세요|하지\s*않", stripped)
                 and (topic == "budget" or re.search("견적|예산|개발비|비용|가격|만들려면|개발하려면", question + stripped)))
        if topic == "budget" and QUOTE_REQUEST.fullmatch(compact):
            price = True
        capacity = HEADCOUNT.fullmatch(stripped) if CAPACITY.search(question) else None
        interval = INTERVAL.fullmatch(stripped) if "취소" in question else None
        qualifier = QUALIFIED.fullmatch(stripped)
        if qualifier:
            yes = True
        unknown_cost = unpriced(compact)
        unknown = has_no_decision(compact) or unknown_cost
        business_detail = topic not in {"budget", "delivery_date"} and not (price or schedule or unknown_cost)
        if business_detail:
            label = question.strip().rstrip("?？").strip()
            action = single_action(question)
            name = action.title if action else ""
            if not action and (feature := confirmed_feature(question)):
                name = scope_decision(feature[0], excluded=False)[0]
            vote = decision(compact, name)
            if vote == "AMBIGUOUS":
                review.handled.add(ref)
                review.clarify(answer, original=question)
                continue
            yes = yes or vote == "YES"
            no = no or vote == "NO"
            unknown = unknown or vote == "DEFER"
            # Keep existing obligation and gate rules for single predicates.
            # A two-alternative question needs an explicit option, never a bare yes.
            field = FieldQuestion.parse(label)
            if field and (field.alternatives or not FIELD_ACTION.fullmatch(label)):
                association = field.resolve(compact, yes=yes, no=no, pending=unknown)
                if not association:
                    review.handled.add(ref)
                    review.clarify(answer, original=question)
                    continue
            else:
                association = scoped_condition(question, stripped, pending=unknown)
            if association is None and topic == "detail" and not qualifier:
                association = constraint(question, stripped, positive=yes, negative=no, pending=unknown)
            if association:
                review.handled.add(ref)
                key="scope_"+sha256(question.strip().encode()).hexdigest()[:14]
                item_id="consult-"+sha256(f"{draft_id}:{key}".encode()).hexdigest()[:24]
                review.items.append(Item(item_id=item_id,item_key=key,kind=association.kind,
                    state=association.state,title=association.title,text=association.text,source_ids=[sid]))
                continue
            if unbound_detail(question, stripped):
                review.handled.add(ref)
                review.clarify(answer, original=question)
                review.questions[qid].question = (
                    "어떤 정보를 기준으로 검색하면 될까요?" if "기준" in question else
                    "어떤 항목의 수량인지, 수량과 단위를 어떻게 적용하면 될지 알려 주시겠어요?"
                )
                continue
        order_question = ORDER_QUESTION.fullmatch(question.strip())
        order_reply = ORDER_REPLY.fullmatch(stripped)
        if REPLY_PREFIX.search(stripped) and not (yes or no or unknown or optional) and not FEATURE_WORD.search(stripped):
            review.handled.add(ref)
            review.clarify(answer, original=question)
            continue
        if not (yes or no or price or period or capacity or interval or unknown or optional or order_question or order_reply):
            if needs_context(stripped, commercial=not business_detail):
                review.handled.add(ref)
                review.clarify(answer, original=question)
            continue
        review.handled.add(ref)
        key, kind, state = topic, "CONDITION", "KNOWN"
        standalone_limit = False
        if no and "안보내" in compact and not re.search(r"보내|보낼|전송|발송|알림", question):
            review.clarify(answer, original=question)
            continue
        scoped = topic not in {"budget", "delivery_date"} and not qualifier and not unknown_cost
        if order_question or order_reply:
            order = order_rule(order_question, order_reply, unknown) if scoped else None
            if not order:
                review.clarify(answer, original=question)
                continue
            key, title, summary = order
            state = "UNDECIDED" if unknown else "KNOWN"
        elif (scoped and (yes or no or unknown or optional)
                and (rule := field_obligation(question, required or optional, no or optional, unknown))):
            key, title, summary = rule
            state = "UNDECIDED" if unknown else "KNOWN"
        elif optional:
            # An optional feature may still be wanted. Do not treat it as rejected.
            review.clarify(answer, original=question)
            continue
        elif scoped and (yes or no or unknown) and (action := single_action(question)):
            kind, title = "FEATURE", action.title
            state, summary = action.describe(required, no, unknown)
            if not re.fullmatch(r"scope_[a-f0-9]{14}", topic):
                key = "feature_" + sha256(title.encode()).hexdigest()[:14]
        elif yes or no:
            feature = confirmed_feature(question)
            if not feature or topic in {"budget", "delivery_date"}:
                review.clarify(answer, original=question)
                continue
            title, summary = feature
            if qualifier:
                if re.search(r"제외|아니|단지|안\s|말고|불가|않|없", qualifier[1]):
                    review.clarify(answer, original=question)
                    continue
                summary = f"{qualifier[1]} {summary}"
            if not re.fullmatch(r"scope_[a-f0-9]{14}", topic):
                key = "feature_" + sha256(title.encode()).hexdigest()[:14]
            kind = "FEATURE"
            if no:
                state = "EXCLUDED"
                title, summary = scope_decision(title, excluded=True)
            elif required:
                summary = f"‘{title}’ 항목은 이번 작업의 필수 요건입니다."
        elif unknown:
            state = "UNDECIDED"
            if unknown_cost:
                if topic != "budget" and not re.search("비용|예산|개발비|견적|가격", question):
                    review.clarify(answer, original=question)
                    continue
                key = topic = "budget"
            if topic not in {"budget", "delivery_date"}:
                tentative = confirmed_feature(question)
                proposed = re.fullmatch(r"(.{1,42}?)(?:도|은|는|을|를)?\s*(?:받을|할|제공할|쓸|지원할)까요[?？]?", question)
                if tentative:
                    title = tentative[0]
                elif proposed and not AMBIGUOUS.search(proposed[1]) and FEATURE_WORD.search(proposed[1]):
                    title = proposed[1]
                else:
                    review.clarify(answer, original=question)
                    continue
                kind = "FEATURE"
                title, summary = scope_decision(title, excluded=False)
                key = topic if re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", topic) and topic != "detail" else "feature_" + sha256(title.encode()).hexdigest()[:14]
            else:
                title = "개발 예산" if topic == "budget" else "희망 완료일"
                summary = f"{title}은 아직 정해지지 않았습니다."
        elif capacity:
            if re.search(r"또는|아니면|혹은", question) or question.count("몇") > 1:
                review.clarify(answer, original=question)
                continue
            if not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", topic) or topic in {"detail", "budget", "delivery_date"}:
                key = "capacity"
            subject = re.search(r"([\w]{2,10})\s*(?:의\s*)?정원", question)
            title = (subject[1] + " " if subject else "") + ("정원" if "정원" in question else "참여 인원")
            prefix = capacity["prefix"] if capacity["prefix"] in {"최대", "최소"} else ""
            if not prefix and ("최대" in question or "까지" in stripped + question):
                prefix = "최대"
            summary = f"{title}은 {prefix + ' ' if prefix else ''}{capacity['n']}명입니다."
            standalone_limit = True
        elif interval:
            anchor = re.search(r"(주문|결제|접수|방문|예약|신청|이용|수업|행사)(?:\s*(?:시작|완료|일자|시각))?\s*(후|이후|부터|전)?", question)
            if not anchor or re.search(r"또는|아니면|혹은|수수료|환불|변경", question):
                review.clarify(answer, original=question)
                continue
            if not re.fullmatch(r"scope_[a-f0-9]{14}", topic):
                key = "cancellation"
            title = "취소 가능 기한"
            period = interval[1] + interval[2] + " " + interval[3]
            if interval[3].startswith("전") and anchor[2] in {"후", "이후", "부터"}:
                review.clarify(answer, original=question)
                continue
            origin = anchor[0].strip()
            summary = f"{origin} {period}{'' if period.endswith('까지') else '에'} 취소할 수 있습니다."
            standalone_limit = True
        elif price:
            key, state, title = "budget", "UNDECIDED", "예상 비용 문의"
            summary = "예산은 미정이며 개발자의 견적 제안을 희망합니다."
        elif schedule and not OTHER_TIME.search(question):
            key, title = "delivery_date", "희망 개발 기간"
            state, summary = period
        else:
            # A duration with no verified project context cannot imply a delivery date.
            review.clarify(answer, original=question)
            continue
        item_id = "consult-" + sha256(f"{draft_id}:{key}".encode()).hexdigest()[:24]
        item = Item(item_id=item_id, item_key=key, kind=kind, state=state, title=title, text=summary, source_ids=[sid])
        review.items.append(item)
        if standalone_limit and not _FILE_ACCESS.search(question + " " + text):
            review.independent_limits.append(item.model_copy(deep=True))
    return review


def feature_signature(title):
    """Compare a short feature name and a simple inflected capability, retaining qualifiers."""
    name = pending_name(title) or title
    name = re.sub(r"(?:도|을|를)?\s*(?:보내는|발송하는|전송하는) 기능$", " 발송", name)
    name = re.sub(r"(?:할\s*수\s*있는|하는)?\s*기능[.!。]?$", "", name)
    name = re.sub(r"(?:을|를|이|가)(?=\s)", "", name)
    name = re.sub(r"\s+|[.!。]|직접", "", name).casefold()
    return (name.replace("문자메시지", "문자").replace("sms", "문자").replace("전송", "발송")
            .replace("신용카드", "카드").replace("e-mail", "이메일").replace("email", "이메일"))


def merge_replies(review, selected, saved, fixed, conflicts, warnings):
    """Apply only grounded statements. Never revive an exclusion or silently move a deadline."""
    disputed = {}
    for item in review.items:
        key = item.item_key
        if item.kind == "FEATURE" and (topic := disputed.get(feature_signature(item.title))):
            conflicts[topic] = list(dict.fromkeys(conflicts[topic] + item.source_ids))
            continue
        if key in conflicts or key in fixed:
            continue
        pool = {**saved, **selected}
        if item.kind == "FEATURE" or item.title.endswith(" 조건"):
            excluded = [i for i in pool.values() if i.state == "EXCLUDED"]
            signature = feature_signature(item.title)
            if any(i.item_key == key or i.title in item.title or item.title in i.text or
                   ((denied := feature_signature(i.title)) and denied in signature) for i in excluded):
                warnings.add("DRAFT_EXCLUSION_REQUIRES_EDIT")
                if key not in saved and key in selected and selected[key].state != "EXCLUDED":
                    selected.pop(key)
                continue
        if item.kind == "FEATURE":
            match = next((i for i in pool.values() if i.kind == "FEATURE"
                          and signature and feature_signature(i.title) == signature), None)
            if match:
                if key != match.item_key and key in selected and selected[key].state == "UNDECIDED":
                    selected.pop(key)
                key = match.item_key
                # A shared title identifies the topic, not its actor or limits.
                # Route unequal bodies through the existing conflict question.
                if match.state == item.state == "KNOWN" and match.text != item.text:
                    disputed[signature] = key
        if key in conflicts:
            continue
        current = pool.get(key)
        if current:
            if current.kind != item.kind or current.state == "EXCLUDED":
                continue
            if current.text == item.text and current.state == item.state:
                if item.kind == "FEATURE" and key not in saved and current.state == "KNOWN":
                    selected[key] = current.model_copy(update={
                        "source_ids": list(dict.fromkeys(current.source_ids + item.source_ids))})
                continue
            if current.state == "KNOWN":
                # A request for a quote cannot invalidate an amount already provided.
                if item.state != "UNDECIDED":
                    conflicts[key] = list(dict.fromkeys(current.source_ids + item.source_ids))
                    selected.pop(key, None)
                continue
            item = item.model_copy(update={"item_key": key, "item_id": current.item_id})
        selected[key] = item


_FILE_ACCESS = re.compile(
    r"파일|내려받|내보|가리|가려|숨기|숨겨|마스킹|출력|인쇄|열람|표시|보여|공개|노출|권한|공유|저장|전송|발송|"
    r"첨부|다운로드|엑셀|시트|CSV|PDF|목록|명단|개인정보|기록|(?:이|그|해당)\s*(?:항목|내용|자료)", re.I)


def export_review_required(turns):
    """A raw answer cannot unmask a private field, even if its card was dropped."""
    return any(a["question"] and _FILE_ACCESS.search(a["question"] + " " + a["text"]) for a in turns)
