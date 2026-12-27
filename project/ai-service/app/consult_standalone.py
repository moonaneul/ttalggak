"""Separate a complete scope decision or project term from an adjacent request."""
from datetime import date
import re

from app.consult_answers import UNBOUND_ACTION, scope_decision
from app.consult_brief import PROJECT, object_form
from app.consult_operands import UNSAFE
from app.consult_surface_check import usable_title


# A storefront on its own could be a place of purchase. Require a build
# or design action when interpreting the cost of a platform as an order.
_PRODUCT = rf"(?:{PROJECT}|쇼핑몰|온라인 *몰|온라인 *스토어|플랫폼|애플리케이션|웹 *앱|웹 *서비스)"
_BUILD = r"(?:개발|제작|구축|리뉴얼|개편|외주)"
_SPENDING = (r"(?:(?:쓸|낼|사용할|투입할)(?: 수 있는)?|(?:배정|책정|할당|준비)(?:된|한|해 둔))"
             r" *(?:돈|금액|비용|예산)")
_COST = re.compile(
    r"(?:(?:이번|이) *)?(?:"
    rf"(?P<label>[가-힣A-Za-z]{{2,14}} )?{_PRODUCT}(?:를|을|의)? *(?:"
    rf"{_BUILD}(?: *(?:비용|금액|예산|비)|에 *{_SPENDING})?|"
    rf"(?:만드는|{_BUILD}하는) *(?:비용|데))|"
    rf"(?:사이트|웹 *사이트|홈페이지|앱|웹|외주|프로젝트|개발)에 *{_SPENDING}|"
    r"(?:개발|외주|프로젝트) *(?:비용|금액|예산|비))"
    r"(?:에는|에|은|는|로는|으로는)? *(?:따로 *)?"
    r"(?P<cap>최대(?:한)?|상한|아무리 *(?:늘려도|높여도|많이 *잡아도)|많아도)? *"
    r"(?P<amount>(?:[1-9]\d{0,2}(?:,\d{3}){1,3}|[1-9]\d{0,11})(?:\.\d+)? *(?:억|천만|백만|만|천)? *원)"
    r" *(?P<bound>까지|이내|이하|미만|안쪽)?(?:는|을|으로는|으로)? *"
    r"(?:(?P<limit>(?:이|이 *제|가)? *(?:한계|한도|최대|상한선)(?:예요|이에요|입니다)|"
    r"넘(?:길|을) *수 *없(?:어요|습니다))|"
    r"입니다|이에요|이고요|이구요|인데요|요|(?:잡았|잡아 *두었|잡아 *뒀|배정했|책정했|정했)(?:어요|습니다)|"
    r"생각하고 있어요|가능합니다|(?:쓸|낼|사용할|투입할) 수 (?:있습니다|있어요))")
_DATE = re.compile(
    rf"(?:(?:이 )?{PROJECT}(?:를|을|의)? *)?"
    r"(?:희망 *완료일|(?:개발|제작|구축) *(?:완료일|기한|완성일|납품일|완료|납품))(?:은|는|이|가)? *"
    r"(20\d{2})(?:년 *|(?P<sep>[./-]))(\d{1,2})(?(sep)(?P=sep)|월 *)(\d{1,2})(?(sep)일?|일)"
    r"(?:까지)? *(?:입니다|이에요|로 정했어요|로 해 주세요|부탁드립니다|로 잡았어요)")
_DISCUSS = (
    r"(?:[가-힣]{2,10}(?:이?랑|하고|와|과) +)?"
    r"(?:나중에 |차차 |다음에 |좀 |조금 )?(?:더 )?"
    r"(?:의논|협의|상의|논의|회의|검토|생각|고민|얘기|이야기|결정)"
    r"(?:하자|하죠|할게요?|하겠습니다|해 *(?:보죠|봅시다|볼게요?)|해 *봐야(?:죠|겠어요|겠습니다| 해요| 합니다))")
_UNDECIDED = (
    r"(?:아직(?:은)? *)?(?:미정(?:입니다|이에요|이요)?|보류(?:입니다|할게요|하겠습니다)?|"
    r"(?:잘 *)?(?:몰라요|모르겠어요|모르겠습니다|모르겠네요)|"
    r"(?:(?:결정|정|확정)하지 *(?:못 *했|않았)|(?:결정|확정)을? *못 *했|못 *(?:정|결정|확정)했)"
    rf"(?:어요|습니다|고요|구요|네요|어)|{_DISCUSS}|"
    r"(?:다음|나중)(?:에| (?:모임|회의|미팅)에서)?(?: 의견을 더 들어 보고| 상의한 뒤| 검토 후)? "
    r"(?:정|결정|논의)(?:할게요|하겠습니다)|(?:생각|검토|상의|논의|회의)(?:을|를)?(?: 좀)? *(?:해 *)?(?:볼게요|보죠|보겠습니다))")
_HOLD = re.compile(
    r"([\w ]{2,36}?)(추가할지|도입할지|넣을지|할지|보여 *줄지|보낼지|[은는을를])(?: 어쩔지)?(?:는)? *"
    + _UNDECIDED)
_SCOPE = r"(?:(?:이번(?:에는|엔|에)|(?:이번 *)?(?:외주|의뢰|작업|개발|범위|견적)(?:에서|에)(?:는)?) *)?"
_NO = (
    r"(?:뺍시다|빼고요|제외하고요|(?:빼|제외해) *주세요|빼도 (?:됩니다|돼요)|하지 않기로 했습니다|"
    r"원(?:하지|치) (?:않습니다|않아요)|필요(?:는|가)? 없(?:어요|습니다|고요)|"
    r"(?:(?:저희|우리)(?:끼리|가)? )?안 (?:하|넣|만들)기로 (?:합의했|정했|했)(?:어요|습니다|고요|구요)|"
    r"(?:하지|넣지|포함하지|구현하지) 않(?:습니다|겠습니다|을 (?:거예요|겁니다))|"
    r"안 *(?:넣습니다|넣을게요|만들겠습니다|넣기로 했습니다)|"
    r"제외(?:할게요|하겠습니다|합니다)|뺄게요|빼기로 했(?:어요|습니다))")
_OMIT = re.compile(
    rf"([\w ]{{2,36}}?)(?:은|는|을|를|도|이|가) *{_SCOPE}{_NO}")
_NO_ACTION = re.compile(
    r"([\w ]{2,32}?)(보낼|할|보여 *줄) 필요(?:는|가)? 없(?:어요|습니다|고요)")
_IDEA = r"(?:의견|제안|얘기|이야기|논의)"
_WITHDRAW = (
    rf"(?:그건 |그 기능은 |그 부분은 )?{_SCOPE}(?:{_NO}|접었(?:어요|습니다)|"
    r"(?:만들|넣|구현하|포함하)지 않(?:겠습니다|기로 했(?:어요|습니다))|"
    r"안 *(?:만들|넣|구현하|포함하)기로 했(?:어요|습니다))")
_WITHDRAWN = re.compile(
    rf"([\w ]{{2,32}}?)(보내|하|보여 *주)자는 {_IDEA}(?:(?:도|이|가)? 있었지만|[은는]) {_WITHDRAW}")
_DROPPED_FEATURE = re.compile(
    rf"([\w ]{{2,32}}?는 기능)(?:도|[은는]) (?:잠깐 |한때 )?{_IDEA}(?:가|이|도)? "
    rf"(?:나왔|있었)(?:는데|지만) {_WITHDRAW}")

# A restriction on an operation is not a decision to drop that operation.
_MIXED = re.compile(
    r"아니|대신|말고|지만|(?:하고|되고|받고|보내고|주고|남기고|올리고|넣고|면서|거나|면|라도|든지|만|인데) |또는|및 |"
    r"않|없|제외|거절|금지|반드시|필수|선택 사항|꼭|굳이|^(?:그건|그거|이건|이거|그것|기능|항목|내용|여부)$|"
    r"에서 |(?:할|될) 때 |경우|번호|주소|본명|성명|이름|개인정보|비밀번호|견적|예산|제작비|개발비|완료일|기한|"
    r"\d|내일|오늘|전까지|후까지|요일|까지[는도]|가능 여부|할지|그대로|확정|무조건|숨기|가리|마스킹|표시하지|"
    r"(?:^| )(?:왜|어떻게|어디|뭘|언제|누가|누구|무엇|어떤|어느|얼마|어떡)|(?:는데|하나|해야|어야|아야) ?$")
_ACTION_NOUN = re.compile(
    r"기능|알림|메시지|발송|전송|허용|다운로드|업로드|내보내기|공유|댓글|평가|추천|계산|할인|변경|"
    r"취소|검색|분류|정렬|저장|처리|기록|연동|신청|등록|로그인|가입|결제|인증|예약|추적|조회|공개|동기화|"
    r"알림톡|구독|통계|삭제|신고|상담|환불|대여|승인|출력|인쇄|발급|번역|복사|수정|미리보기")
# A compound without a space can name a feature in an explicit omission.
# Do not accept bare entities or extend this to optional input/hold decisions.
_OMITTED_ACTION = re.compile(
    rf"(?:[가-힣A-Za-z]{{2,10}})?(?:{_ACTION_NOUN.pattern}|주문|이체|선택|첨부|접수)")
EXCLUSION_ID = "q-clarify_exclusion"
EXCLUSION_QUESTION = "이번 작업에서 제외할 기능의 이름을 알려 주시겠어요?"


def named_exclusion(question, answer):
    """A short noun can name an exclusion only in our own unambiguous follow-up."""
    if question != EXCLUSION_QUESTION or not 1 <= len(answer) <= 135 or UNSAFE.search(answer):
        return None
    result = decision_clause(answer)
    if result:
        return result if result["state"] == "EXCLUDED" else None
    label = re.fullmatch(r"([가-힣a-zA-Z ]{2,36}?)(?:이요|요|입니다)?[.!。]*", answer.strip())
    if not label:
        return None
    name = label[1].strip()
    if (not usable_title(name) or not _OMITTED_ACTION.fullmatch(name.split()[-1])
            or re.search(r"(?:아니|대신|그대로|아직|보류|포함|제외|말고|말아|빼|취소해|필요|미정|없|않|(?:^| )안 )", name)):
        return None
    return decision_clause(name + "은 제외합니다")


def _commercial(s):
    # Reuse the same answer grammar only for a complete project clause.
    # A quote request on a marketplace or a subscription length is a feature.
    from app.consult_answers import QUOTE_REQUEST, schedule_reply
    if m := re.fullmatch(r"(?:(?:이번|이) )?(?:개발|제작|프로젝트|외주) *(?:예산|비용|금액|비)(?:은|는|의 경우)? (.+)",s):
        if QUOTE_REQUEST.fullmatch(m[1].replace(" ", "")):
            return dict(state="UNDECIDED",title="개발 예산",
                        text="개발 예산은 미정이며 개발자의 견적 제안을 희망합니다.")
    if m := re.fullmatch(r"(?:(?:희망|이번) )?(?:개발|제작|외주) *기간(?:은|는|으로)? (.+)",s):
        if period := schedule_reply(m[1].replace(" ", "")):
            state, text = period
            return dict(state=state,title="희망 개발 기간",text=text)
    # Distinguish the project's ceiling from merchandise amounts quoted nearby.
    ceiling=re.fullmatch(
        r"(?:(?:이|이번|만들|제작할|개발할) )?(?:[가-힣]{2,8} )?"
        r"(?:웹페이지|웹사이트|사이트|웹|앱|온라인 서비스|홈페이지|프로젝트)"
        r"(?: (?:외주|제작|개발|구축))?"
        r"(?:에 쓸 수 있는 (?:돈|건|금액)은?| (?:개발 )?예산(?:은|이)?|에는) "
        r"(?P<limit>다 합쳐서 |많아야 |기껏해야 |최대 )?"
        r"(?P<value>[1-9]\d{0,7}(?:,\d{3})* *(?:만|천만|억)? *원)"
        r"(?P<end>까지 쓸 수 있(?:어요|습니다)|[을를]? 못 넘(?:겨요|깁니다)|입니다|이에요|이 한도입니다)",s)
    if (ceiling and not re.search(r"기존|다른|예전|이전|과거|작년|취소|판매|쇼핑|가격|거래|주문 금액|결제",s)
            and ("에는" not in s or "까지 쓸 수" in s)
            and (ceiling['limit'] in ('많아야 ','기껏해야 ','최대 ') or
                 re.search(r"까지|못 넘|한도",ceiling['end']))):
        return dict(state="KNOWN",title="개발 예산",text=f"개발에 사용할 예산은 최대 {ceiling['value']}입니다.")
    if m := _COST.fullmatch(s):
        if m["label"] and re.search(r"^(?:기존|지난|과거|예전|이전|옛날|다른|작년|저번|취소한|타사|당시)|"
                                    r"(?:면|말고|제외|대신|만|보다) $", m["label"]):
            return None
        amount, bound = m["amount"], m["bound"]
        cap = m["cap"] or m["limit"]
        if "." in amount and not re.search(r"억|만|천", amount):
            return None
        if cap and bound == "미만":
            return None
        limit = "최대 " if cap or bound in ("까지", "이내", "이하", "안쪽") else ""
        suffix = " 미만" if bound == "미만" else ""
        return dict(state="KNOWN", title="개발 예산", text=f"개발에 사용할 예산은 {limit}{amount}{suffix}입니다.")
    if m := _DATE.fullmatch(s):
        try:
            day = date(int(m[1]), int(m[3]), int(m[4]))
        except ValueError:
            return None
        return dict(state="KNOWN", title="희망 완료일",
                    text=f"{day.year}년 {day.month}월 {day.day}일까지 개발을 마치길 희망합니다.")
    return None


def _wording(topic):
    """Normalize informal connectors after resolving the complete statement."""
    topic = re.sub(r"(?<=[가-힣])한테(?= )", "에게", topic)
    # Leave 이랑 intact. The 이 can belong to the preceding noun, as in 길이.
    # No notification channel is known unless present in the request.
    topic = re.sub(r"에게 (?:소식|알림)이 가는 기능$", "에게 알림을 보내는 기능", topic)
    return topic


# Decide *what* is unresolved before generating a feature statement. A
# requirement to fill in a field can be undecided while the field is present.
_REQUIRED = re.compile(
    r"(?P<field>[\w ]{2,25}?)[을를] (?P<must>꼭|반드시|필수로) "
    r"(?P<op>입력 *받을|입력할|적을|남길|제출할|등록할|첨부할|받을|올릴)"
    r"(?: 건지|지)(?:는)? *" + _UNDECIDED)
_FUTURE = re.compile(
    r"(?P<phrase>[\w ]{2,31}?)(?P<verb> *줄|할|받을|넣을|볼|보낼|올릴|남길|달)"
    r"(?: 건지| 것인지|지)(?:는)? *" + _UNDECIDED)
_FORM = {"줄": " 주는", "받을": "받는", "넣을": "넣는", "볼": "보는", "보낼": "보내는",
         "올릴": "올리는", "남길": "남기는", "달": "다는", "할": "하는"}
_SCOPE_NOUN = re.compile(r"([\w ]{2,34}?는) (?:것|거|건|일|기능)(?:까지)?(?:[은는을를도])? *" + _SCOPE + _NO)


def _specific_decision(s):
    if m := _REQUIRED.fullmatch(s):
        field = m["field"].strip()
        if _MIXED.search(field) or UNBOUND_ACTION.search(field):
            return None
        op = m["op"]
        noun = ("첨부" if op in {"첨부할", "올릴"} else "제출" if op == "제출할" else
                "등록" if op == "등록할" else "수집" if op == "받을" else "입력")
        return dict(state="UNDECIDED", title=f"{field} 필수 {noun} 여부",
                    text=f"{object_form(field)} 필수로 {op}지는 아직 정하지 않았습니다.")
    if m := _SCOPE_NOUN.fullmatch(s):
        action = m[1].strip()
        # A source location is part of a dropped operation. Removing a field
        # from a display or export is a constraint and stays in the core.
        if (not _MIXED.search(action.replace("에서 ", " ")) and not UNBOUND_ACTION.search(action)
                and not re.search(r"보이지|가리|숨|누락|빼는|지우|막는|제거", action)):
            title, body = scope_decision(_wording(action + " 기능"), True)
            return dict(state="EXCLUDED", title=title, text=body)
    if m := _FUTURE.fullmatch(s):
        phrase, verb = m["phrase"], m["verb"].strip()
        if (basic := _HOLD.fullmatch(s)) and basic[2] not in {"은", "는", "을", "를"}:
            return None  # ordinary scope term, including 하게 하다, handled below
        if _MIXED.search(phrase) or UNBOUND_ACTION.search(phrase) or re.search(
                r"^(?:어떻게|무엇|어떤|뭐|누가|누구|언제)|(?:거나|[할낼줄을볼길달릴]지|꼭|대신) ", phrase):
            return None
        if verb == "달" and phrase.strip().endswith(("버튼까지", "메뉴까지", "기능까지", "링크까지")):
            topic = phrase.strip().removesuffix("까지")
        else:
            topic = phrase.rstrip() + (" " if phrase.endswith(" ") and verb != "줄" else "") + _FORM[verb] + " 기능"
        if not 4 <= len(topic) <= 40:
            return None
        topic = _wording(topic)
        return dict(state="UNDECIDED", title=topic,
                    text=f"{object_form(topic)} 이번 작업에 포함할지는 아직 정하지 않았습니다.")
    return None


def decision_clause(sentence):
    """Accept only a self-contained extra sentence. Never extract a partial match."""
    result = _decision(sentence)
    if result and usable_title(result["title"]):
        return result


def _decision(sentence):
    if not isinstance(sentence, str) or len(sentence) > 135 or UNSAFE.search(sentence):
        return None
    s = " ".join(sentence.split()).rstrip(".!。")
    # A complete scope decision about an operation. Never interpret a waived
    # prerequisite, optional input, or a conditional "if" as dropping a feature.
    if m := re.fullmatch(r"([가-힣A-Za-z]{2,16})[은는을를] (계산|인쇄|전송|발송|번역|집계|분석|내보내기)"
                         r"(?:은|는)? 안 해도 (?:돼요|됩니다)",s):
        s=f"{m[1]} {m[2]} 기능은 빼 주세요"
    if not re.search(r"대신|아니|말고|못하게|금지|않으면|없으면|(?:할|될) 때|경우|뺄지|말지",s):
        s=re.sub(r"(?:하지 (?:맙시다|않기로 해요)|(?:저희는 )?안 (?:할랍니다|할래요|하겠습니다)|"
                 r"(?:저희가 )?안 쓰기로 했으니 넣지 마시고요)$","제외합니다",s)
        s=re.sub(r"(?<=[을할낼줄킬릴길])지(?:는|도)? (?:좀 )?더 (?:봐야겠네요|이야기할게요)$","지는 미정입니다",s)
    # Restrict the ceiling to an explicitly stated development expense.
    cap=re.fullmatch(r"(?:예산(?:은|부터)(?: 말씀드리자면)? )?(?:이번에 )?"
                     r"(?:홈페이지|웹|사이트|서비스|앱)(?:을|을 |를|를 )? *(?:만드는|개발하는|제작하는) 데 "
                     r"(?:쓸|투입할) 돈은 (\d[\d,]* *(?:만|천만)? *원)(?:이|가) 전부(?:예요|입니다)",s)
    if cap:
        s=f"개발 예산은 최대 {cap[1]}입니다"
    if m:=re.fullmatch(r"([가-힣]{2,12}) 제외",s):
        if _ACTION_NOUN.fullmatch(m[1]):
            s=m[1]+"는 제외합니다"
    if m:=re.match(r"^([\w ]{2,24}?)까지 할지는 ",s):
        if _ACTION_NOUN.fullmatch(m[1].split()[-1]):
            s=m[1]+"은 "+s[m.end():]
    if term := _commercial(s):
        return term
    s = re.sub(r"(?<=[할낼줄을볼길달])진 ", "지는 ", s)
    if result := _specific_decision(s):
        return result
    hold = _HOLD.fullmatch(s)
    dropped = _DROPPED_FEATURE.fullmatch(s)
    match = hold or dropped or _NO_ACTION.fullmatch(s) or _WITHDRAWN.fullmatch(s) or _OMIT.fullmatch(s)
    if not match:
        return None
    topic = match[1].strip()
    if match.re is _NO_ACTION and re.search(
            r"입력|기입|제출|첨부|등록|작성|로그인|인증|동의|가입|서명|결제|확인|선택", topic):
        return None  # "need not fill in" permits omission; it does not remove the feature
    # Only an explicitly discarded *feature* may include a positive trigger.
    # In a plain clause, "if ... omit" is a restriction on the operation.
    check = re.sub(r"(?<=[되하나])면 ", " ", topic, count=1) if dropped else topic
    if len(topic) < 2 or UNBOUND_ACTION.search(topic) or _MIXED.search(check):
        return None
    verb = match[2].replace(" ", "") if match.lastindex == 2 else ""
    if verb in ("보낼지", "보낼", "보내"):
        if topic.endswith("까지"):
            if not re.search(r"(?:메일|편지|문자|메시지|알림|통지|안내|SMS|푸시)까지$", topic):
                return None
            topic = object_form(topic[:-2])
        topic += " 보내는 기능"
    elif verb in ("보여줄지", "보여줄", "보여주"):
        topic += " 보여 주는 기능"
    elif verb in ("넣을지", "추가할지", "도입할지"):
        topic = re.sub(r"(?:을|를|까지|도)$", "", topic).strip()
        if not topic or not (_ACTION_NOUN.fullmatch(topic.split()[-1]) or topic.endswith("기능")):
            return None
    elif verb in ("할지", "할", "하"):
        if re.search(r"는 (?:것|일|거)까지$", topic):
            topic = re.sub(r" (?:것|일|거)까지$", " 기능", topic)
        elif topic.endswith(("게", "도록")):
            topic += " 하는 기능"
        else:
            topic += "하는 기능"
    elif (not _ACTION_NOUN.fullmatch(topic.split()[-1]) and not topic.endswith(("기능", "하기"))
          and not (match.re is _OMIT and re.search(r"빼|제외", s) and _OMITTED_ACTION.fullmatch(topic.split()[-1]))):
        return None
    elif re.search(r"(?:를|을|은|는) ", topic) and not topic.endswith("기능"):
        return None
    topic = _wording(topic)
    if not 2 <= len(topic) <= 40:
        return None
    title, body = scope_decision(topic, not hold)
    if hold:
        body = f"{object_form(topic)} 이번 작업에 포함할지는 아직 정하지 않았습니다."
    return dict(state="UNDECIDED" if hold else "EXCLUDED", title=title, text=body)


# A bare "-고" is also used in workflows and lists. Require a separate object
# and a complete, independently removable scope decision on the right.
_COORDINATED = re.compile(
    r"(?P<target>[\w ]{2,58}?[을를은는]) "
    r"(?P<stem>받|보내|보여 *주|남기|올리|넣|[가-힣]{2,8}하)(?:고|되)"
    r"(?:[,，] *| +)(?:그리고 )?(?P<right>[\w ]{3,86})[.!。]*")
_REQUEST_END = {"받": "받아 주세요.", "보내": "보내 주세요.", "보여주": "보여 주세요.",
                "남기": "남겨 주세요.", "올리": "올려 주세요.", "넣": "넣어 주세요."}
_DEPENDENT = re.compile(
    r"(?:(?<!화)면|경우|때|때는|동안|일부|대신|중에는|없이|하고|받고|거나|지만|않고|후에|전에|다면) "
    r"|(?:^| )(?:안|못|시|아직|예를 들어|만약|그때는|그런데|다만|나서|있다가) "
    r"|보류|미정|아니|말고|제외|빼고|필요 없|않|여부|정정|번복|질문")


def _separate_exclusion(sentence):
    """Complete the positive request for inference, never the cited evidence."""
    match = _COORDINATED.fullmatch(" ".join(sentence.split()))
    if not match:
        return sentence
    target, stem, right = match.groups()
    if UNBOUND_ACTION.search(target) or (stem.endswith("하") and not _OMITTED_ACTION.fullmatch(stem[:-1])):
        return sentence
    omitted = decision_clause(right)
    if (not omitted or omitted["state"] != "EXCLUDED"
            or _DEPENDENT.search(f"{target} {omitted['title']} ")
            or target[:-1].strip().endswith(omitted["title"].removesuffix(" 기능"))):
        return sentence
    ending = _REQUEST_END.get(stem.replace(" ", ""), stem[:-1] + "해 주세요.")
    if re.search(r"[이가] ", target):
        ending = stem + "도록 해 주세요."
    return f"{target} {ending} {right}."


def split_scope(brief):
    """Return unassigned source text and its explicit decisions, or None."""
    from app.consult_split import split, _SENTENCE
    if isinstance(brief, str) and 2 <= len(brief) <= 700 and not UNSAFE.search(brief):
        sentences = _SENTENCE.split(brief.strip())
        parts = [_separate_exclusion(s) for s in sentences]
        if parts != sentences:
            brief = "\n".join(parts)
    return split(brief, decision_clause)
