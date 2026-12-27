"""Source-grounded Korean clause boundaries and developer-facing card wording.

Parsing happens on verbatim evidence. Rendering happens *after* scope selection
and never changes the source, scope key or the user's saved title.
"""
import re

from app.consult_answers import (
    AFFIRM, DECLINE, DEFERRED_DECISION, INCOMPLETE_TOPIC, has_no_decision, pending_name, unpriced,
)
from app.consult_predicate import (
    DEFERRED, GUEST, MANDATORY, MINIMUM, OPERATING_LIMIT, POLICY, REQUEST, ROLE_ONLY, SCREEN, VAGUE,
    object_action, particle, short_cutoff, structured_request,
)


OP = (r"조회|열람|표시|소개|확인|추천|등록|접수|예약|검색|신청|수정|변경|취소|결제|승인|입력|"
      r"저장|다운로드|업로드|관리|발송|전송|알림|공유|제출|연동|출력|발급|수집|선택|주문|"
      r"대여|반납|정산|인증|배정|삭제|복사|추출|내보내기|분류|정렬|비교|작성|제작|이체|허용|대출|배달|배송|출석|입금")
ACTION = re.compile(OP)
BRIEF_LABEL = re.compile(r"^[\w /·-]{0,32}(?:" + OP + r")(?:\s*기능)?[.!。]?$")
WISH = re.compile(r"싶(?:어|습|은)|좋겠|해\s*주|주세요|주십시오|필요해|원해|원합|할\s*수\s*있|받아[요.]|받습니다|받고$|보여\s*주고$")
NO_ACTION = re.compile(r"^(?:그냥\s*)?(?:알아서\s*해\s*주세요|(?:아직\s*)?(?:잘\s*)?(?:몰라요|모르겠어요|안\s*정했어요))[.!~]*$")
JOIN = re.compile(
    r"(?:(?:보여\s*주|받|넣|지원하|제공하|추가하|제외하|빼|허용하|필요하|하)(?:고|되|지만)|"
    r"가능하게\s*하고|포함하되|가능하지만|가능하고|(?:은|는)\s*포함|(?:은|는)\s*제외)(?=[,，;\s])"
)
SEPARATE_NOUNS = re.compile(r"(?:" + OP + r")(?:와|과| 및)(?=\s)")
SCOPE = re.compile(r"기능|게시판|챗봇|메뉴|결제|리뷰|사진|장바구니|댓글|지도|쿠폰|회원|로그인|" + OP)
NEGATIVE = re.compile(r"제외|빼|필요\s*없|불필요|하지\s*않|넣지|미정|없어도")
FILLER = re.compile(
    r"^(?:(?:음+|어+|아니|글쎄요?|그냥|저기요?|있잖아요?|저도요?|혹시|근데)(?:[，,.]\s*|\s+)|"
    r"[^,，]{0,25}(?:몰라요?|모르지|모르겠어요?|정한\s*[^,，]{1,12}없고)[,，]\s*)+"
)
ROLES = (r"(?:손님|고객|운영자|점주|사장|관리자|이용자|사용자|직원|학생|강사|비회원|회원|구매자|판매자|담당자|"
         r"원장|학부모|교사|어르신|보호자|작가|독자|[가-힣]{1,12}(?:객|자|사|님|생|원|주인|주민|담당))")
CONTEXT = re.compile(r"^.{1,36}?(?:웹|사이트|앱|홈페이지|페이지)(?:에서|에)\s+")
DIRECT_INPUT = re.compile(r"(?P<field>.+?)(?:을|를)\s*(?:글로\s*)?(?:쓰|적으|입력하|말하|보내|설명하|알려\s*주|고르|선택하)면\s*(?P<result>.+)")
RECOMMEND = re.compile(r"(?P<object>.*?)(?:추천(?:해|하)|골라|찾아|선택해)\s*(?:주)?(?:는|면|길|도록|었으면|줬으면|세요|줘)")
NO_SUBJECT = re.compile(
    r"^(?:(?:제가|저는|저도|아직|잘|뭐|도무지)\s*)*(?:뭘|무엇을|뭐를|어떤\s*(?:걸|것을|기능을|사이트를))\s*"
    r"(?:만들|요청|의뢰|원|하|넣|적|해야|필요)[^.!?]{0,24}?(?:모르|몰라|정하지|막막)"
)
SEARCH_FIELD = re.compile(r"(?:기준|필터|조건|분류|검색어|(?:\w{1,24})(?:으)?로\s+(?:.{1,28}\s+)?검색|검색.*(?:으)?로\s*(?:한정|제한))")
# "Search products" leaves the field open. "Search a product name and show
# its location" already specifies both the lookup key and the visible result.
FIELD_TO_RESULT = re.compile(
    r"(?:이름|제목|명칭|이메일|번호|코드|키워드|검색어|[가-힣]{1,10}명)[을를]\s*검색하면"
    r"[^.!?]{1,160}(?:표시|보여|제공|반환|확인할\s*수|조회할\s*수)")


def background(text):
    """A response particle can qualify a following sentence, but is never an action."""
    stripped = FILLER.sub("", text).strip()
    compact = re.sub(r"\s+", "", stripped)
    return bool(not stripped or AFFIRM.fullmatch(stripped) or DECLINE.fullmatch(stripped)
                or NO_ACTION.fullmatch(stripped) or VAGUE.fullmatch(stripped)
                or has_no_decision(compact) or unpriced(compact) or NO_SUBJECT.match(stripped))


def scoped_clauses(text):
    """Split independent predicates, avoiding lists of parameters and workflow restrictions."""
    if len(text) > 320 or POLICY.search(text):
        return [text]
    for boundary in JOIN.finditer(text):
        left = text[:boundary.end()].strip()
        right = text[boundary.end():].lstrip(" ,，;")
        if (SCOPE.search(left) and SCOPE.search(right)
                and (NEGATIVE.search(text) or WISH.search(right) or BRIEF_LABEL.fullmatch(right))
                and not re.search(r"때|동안|경우|중에는|상태에서", left)):
            return [left, *scoped_clauses(right)]
    for sep in re.finditer(r"[,，;]\s*", text):
        left, right = text[:sep.start()].strip(), text[sep.end():].strip()
        if (SCOPE.search(left) and SCOPE.search(right)
                and (NEGATIVE.search(left) or NEGATIVE.search(right) or BRIEF_LABEL.fullmatch(left))):
            return [left, *scoped_clauses(right)]
    for boundary in SEPARATE_NOUNS.finditer(text):
        right = text[boundary.end():].strip()
        if not NEGATIVE.search(text) and ACTION.search(right) and not re.search(r"중|또는|동시에", right):
            return [text[:boundary.end()].removesuffix(" 및").rstrip("와과"), *scoped_clauses(right)]
    return [text]


def requested(text):
    if re.fullmatch(r".{1,24}서비스(?:를|가)\s*(?:원합니다|필요해요)[.!]?", text):
        return False
    plain = text.rstrip(".!。")
    return bool(REQUEST.search(text) or ROLE_ONLY.search(text) or MINIMUM.fullmatch(plain)
                or MANDATORY.fullmatch(plain) or SCREEN.fullmatch(plain)
                or BRIEF_LABEL.fullmatch(text) or ((SCOPE.search(text) or DIRECT_INPUT.search(text)
                or re.search(r"엑셀|xlsx|csv|파일", text, re.I)) and WISH.search(text)))


def _subject(text):
    name = CONTEXT.sub("", text)
    name = re.sub(r"^(?:" + ROLES + r"(?:은|는|이|가|도|만)\s+|(?:직접|꼭|반드시)\s+)+", "", name)
    return re.sub(r"(?:을|를|은|는|이|가|만|도)$", "", name.strip())


def _recommendation(text):
    trigger = DIRECT_INPUT.search(text)
    if not trigger or not (action := RECOMMEND.search(trigger["result"])):
        return None
    field = re.sub(r"^(?:(?:내가|제가|그때그때|매번|그날그날|직접)\s*)+", "", trigger["field"])
    # A role need not be in a domain dictionary. Preserve its subject marker,
    # especially exclusive "만" or inclusive "도", rather than prepending a user.
    actor = "사용자가"
    if explicit := re.match(r"(" + ROLES + r"(?:이|가|은|는|만|도)|[가-힣]{2,12}(?:이|가))\s+", field):
        actor, field = explicit[1], field[explicit.end():]
    if not field:
        return None
    obj = re.sub(r"^(?:그에\s*맞는|알맞은|어울리는|적합한)\s*", "", action["object"]).strip()
    if not obj:
        if subject := re.search(r"([\w]{2,16})(?:의)?\s+(?:느낌|분위기|취향|종류|스타일)", field):
            obj = subject[1].removesuffix("의")
        else:
            return None
    bot = "챗봇" if "챗봇" in text else "시스템"
    verb = "검색" if "찾아" in action[0] else "추천"
    key = re.sub(r"(?:을|를)$", "", obj)
    title = f"{key} {verb}" + (" 챗봇" if bot == "챗봇" else "")
    if len(title) > 55:
        return None
    target = obj if obj.endswith(("을", "를")) else obj + particle(obj, "을를")
    return title, (f"{actor} {field}{particle(field, '을를')} 입력하면 "
                   f"{bot}{particle(bot, '이가')} 그에 맞는 {target} {verb}합니다.")


def scope_label(label):
    """Turn a topicalized action into a heading only when its verb is explicit."""
    if not label:
        return label
    # The undecided state is already stored separately. Preserve the action
    # but not the dangling deliberative phrase inside a generated heading.
    subject = re.sub(r"(?<=는) (건|것은|거는) (?:할지|할 지) 말지(?:는|도)?$", r" \1", label)
    subject = re.sub(r" (보여|알려|보내|적어|올려) 주는 (건|것은|거는)$",
                     lambda m: " " + {"보여":"보여 주는", "알려":"알리는", "보내":"보내는",
                                      "적어":"적는", "올려":"올리는"}[m[1]] + " " + m[2], subject)
    match = re.fullmatch(
        r"(?P<prefix>(?:[\w]+ ){0,9})(?P<stem>[\w]*하|올리|적|받|고르|보|찾|찍|"
        r"나누|남기|알리|보여 주|보내|읽|누르|내리|담|지우|쓰|바꾸|고치|모으|만드|여)"
        r"는 (?:건|걸|게|것[은을이]|거[는를])(?: 이번에)?", subject)
    if not match:
        return label
    stem = match["stem"]
    stem = {"만드": "만들", "여": "열"}.get(stem, stem)
    # Keep modifiers and strip a particle only from the final object word.
    prefix = match["prefix"]
    if obj := re.search(r"(?<!\S)([가-힣]{2,})(을|를) $", prefix):
        if particle(obj[1], "을를") == obj[2] and not obj[0].strip().endswith(("마을", "가을", "노을")):
            prefix = prefix[:obj.start()] + obj[1] + " "
    return prefix + stem + "기"


def single_scope(text):
    """Recognize one clearly named activity and a separate, explicit scope decision.

    No compound clause, recipient, exception or file field is interpreted here.
    Only the indexer can attach the original evidence and make a draft item.
    """
    found = re.fullmatch(
        r"(?P<subject>(?:[가-힣A-Za-z]{2,14} ){0,2}[가-힣A-Za-z]{2,18}[을를] "
        r"[가-힣]{1,12}는 (?:건|걸|게|것은|것을|거는|거를)) "
        r"(?:(?P<omit>(?:(?:이번에|이번엔|이번에는|일단) )?(?:빼|제외해) ?주세요)|"
        r"(?:좀 )?(?:더 |나중에 )?(?:생각|고민)해 ?볼게요|아직 (?:미정이에요|고민 중이에요))[.!。]?",
        text.strip())
    if not found:
        return
    subject = found["subject"]
    if re.search(r"아니|누구|언제|미정|그것|이것|예산|기한|지금|또는|거나|하고 |"
                 r"안 |못 |말고|제외|미포함|파일에|명단에|가리|숨기|지우|빼는|제한|금지|차단|거부|"
                 r"않는|없는|단지|공개|권한|이전|포함하|만 |에게|한테|부터|까지|에서 ",subject):
        return
    label = scope_label(subject)
    if not label or label == subject:
        return
    return label, "EXCLUDED" if found["omit"] else "UNDECIDED"


def _action_name(text):
    if site := re.fullmatch(r"(.{1,34}?)\s*(?:을|를)?\s*만들고\s*싶(?:어요|은데요|습니다)", text):
        return site[1] + " 제작"
    if re.search(r"크게|확대", text) and (obj := re.search(r"(\w+)(?:을|를)\s*(?:크게|확대)", text)):
        return obj[1] + " 확대"
    if re.search(r"올리면|등록하면|제출하면", text) and (trigger := re.search(r"^(.{2,36}?)(?:을|를)\s*(?:올리면|등록하면|제출하면).+?(" + OP + ")", text)):
        return _subject(trigger[1]) + " " + trigger[2]
    label = re.sub(r"(?:을|를|은|는|이|가|만|도)?\s*(?:넣어|추가해|지원해|보여|제공해|받아|받고|원해|필요해|제외|빼|보내|필요\s*없|받습|넣지|포함).*$", "", text)
    label = _subject(label)
    if re.search(r"보여|볼\s*수|보고\s*싶", text) and not ACTION.search(label):
        label += " 조회"
    if re.search(r"받고|받아|받습", text) and re.search(r"(?:예약|주문|신청)$", label):
        label += " 접수"
    if re.search(r"예약할|예약하게|예약해", text):
        before = re.split(r"날짜|일자|시간|요일|골라|선택", label)[0].strip()
        noun = re.split(r"에서\s+|(?:은|는|이|가)\s+", before)[-1].strip()
        label = f"{noun} 예약" if 1 < len(noun) <= 18 else "예약 신청"
    elif action := re.search(r"(.{0,26}?)(" + OP + r")(?:할|하|해|을|를|은|는|만|도|이|가|하고|하고자|해야|했|$)", label):
        label = (action[1] + action[2]).strip()
    return re.sub(r"(?:을|를)(?=\s+(?:" + OP + r")$)", "", label)


def _statement(text, original):
    if BRIEF_LABEL.fullmatch(text) and not CONTEXT.match(text):
        # Even a clear noun label needs an independently readable description.
        phrase = text.removesuffix("기능").strip()
        if noun := re.fullmatch(r"(.{1,25})\s+(" + OP + ")", phrase):
            obj, action = noun.groups()
            if action in {"조회", "열람", "예약", "검색", "등록", "신청", "수정", "취소", "선택",
                          "승인", "관리", "저장", "변경", "다운로드", "업로드", "대여", "반납", "공유",
                          "확인", "접수", "작성", "발급", "제출", "출력", "분류", "주문", "비교", "정렬"}:
                suffix = "" if obj.endswith(("을", "를")) else particle(obj, "을를")
                return f"{obj}{suffix} {action}할 수 있어야 합니다."
            if action in {"표시", "소개"}:
                return f"{obj}{particle(obj, '을를')} {action}합니다."
        return f"{phrase} 기능을 제공합니다."
    endings = [
        (r"(?P<op>볼|받을|할|올릴|내릴|쓸|보낼|고를|살|읽을|들을|찾을|알)\s*수\s*있(?:으면\s*좋겠(?:어요|습니다)|게\s*해\s*주세요|어야\s*해요|도록\s*해\s*주세요)$", r"\g<op> 수 있어야 합니다"),
        (r"보여\s*주(?:고|세요)$", "표시합니다"),
        (r"(예약|신청|주문)(?:은|는|을|를)\s*받(?:고|아요|아\s*주세요)$", r"\1을 접수합니다"),
        (r"받(?:고|아요|아\s*주세요)$", "받습니다"),
        (r"(?:넣어|추가해|포함해)\s*주세요$", "제공합니다"),
        (r"해\s*주세요$", "합니다"),
        (r"하(?:고|되|지만)(?:\s*싶(?:어요|은데요|습니다))?$", "합니다"),
        (r"보내고\s*싶(?:어요|은데요|습니다)$", "보낼 수 있어야 합니다"),
        (r"받고\s*싶(?:어요|은데요|습니다)$", "받을 수 있어야 합니다"),
        (r"보고\s*싶(?:어요|은데요|습니다)$", "조회할 수 있어야 합니다"),
        (r"(?:을|를)?\s*만들고\s*싶(?:어요|은데요|습니다)$", " 제작을 요청합니다"),
        (r"(?:이|가)?\s*필요해요$", " 기능을 제공합니다"),
        (r"(?:을|를)\s*원(?:해요|합니다)$", " 기능을 제공합니다"),
    ]
    body = text
    for pattern, replacement in endings:
        if re.search(pattern, body):
            body = re.sub(pattern, replacement, body)
            break
    if body != text:
        body = body.replace("골라 예약", "선택해 예약")
        if "크게" not in body:
            body = body.replace("볼 수 있어야", "조회할 수 있어야")
    if body == text and original.startswith(text):
        if CONTEXT.match(text) and BRIEF_LABEL.fullmatch(text):
            return f"{text}{particle(text, '을를')} 제공합니다."
        return original
    return body + "."


def render(item, saved):
    """Rephrase supported actions. Retain a complete formal statement or short noun as such."""
    original = item.text.strip()
    text = FILLER.sub("", original).rstrip(".!~。").strip()
    if not text:
        return item
    if item.item_key in {"budget", "delivery_date"}:
        if item.state == "KNOWN" and re.fullmatch(r"(?:개발\s*)?예산(?:은|이|:|：)?\s*[\d,.]+\s*(?:만|천|억)?\s*원", text):
            amount = re.search(r"[\d,.]+\s*(?:만|천|억)?\s*원", text)[0]
            return item.model_copy(update={"text": f"개발 예산은 {amount}입니다."})
        return item
    if len(original) > 320:
        # Never rephrase an enumeration or drop its tail. A complete leading
        # predicate can still give the card a meaningful name.
        if match := re.match(r"(.{2,36}?)(?:을|를)\s*(" + OP + r")할\s*때", original):
            return item.model_copy(update={"title": _subject(match[1]) + " " + match[2]})
        return item
    if item.title != original and item.title != "요청 내용" and not item.item_key.startswith("scope_"):
        # Already interpreted replies and explicit provider titles carry their own context.
        if original.endswith("받고"):
            return item.model_copy(update={"text": original.removesuffix("받고") + "받습니다."})
        return item
    text = re.sub(r"(" + ROLES + r")인\s*제가", lambda m: m[1] + particle(m[1], "이가"), text)
    title = body = None
    if item.state == "UNDECIDED":
        title = pending_name(text)
        if deferred := DEFERRED.fullmatch(text):
            title = deferred[1]
        if decision := DEFERRED_DECISION.search(text):
            subject = text[:decision.start()].strip()
            title = re.sub(r"(?:을|를|은|는|이|가)$", "", subject) or title
        title = scope_label(title)
        if "취소" in text and re.search(r"언제|몇|시간|전까지", text):
            title = "취소 가능 기한"
        elif title and not re.search(r"언제|어떻게|얼마|몇|누가|누구|어느", title):
            body = f"‘{title}’ 항목의 포함 여부는 아직 정해지지 않았습니다."
    elif item.state == "EXCLUDED":
        title = scope_label(_action_name(text))
        if title and len(title) < 42:
            body = f"이번 작업 범위에서 ‘{title}’ 항목을 제외합니다."
    elif (item.kind == "CONDITION" and item.item_key not in saved
          and (cutoff := short_cutoff(original))):
        # Inspect the original punctuation before trimming ellipses or fillers.
        verb, body = cutoff
        title = f"{verb} 가능 기한"
    elif result := _recommendation(text):
        title, body = result
    elif result := structured_request(text):
        title, body = result
    elif screen := SCREEN.fullmatch(text):
        predicate, verb, medium = screen.groups()
        capability = predicate + verb + " 수 있어야 합니다"
        action = object_action(capability, _subject)
        name, description = action if action else (_action_name(capability), capability + ".")
        title = name + (" " + medium if medium != "기능" else "")
        actor = re.match(r"(?:" + ROLES + r")(?:이|가|은|는|만)\s+", description)
        start = actor.end() if actor else 0
        body = description if medium == "기능" else f"{description[:start]}{medium}에서 {description[start:]}"
    elif minimum := MINIMUM.fullmatch(text) or MANDATORY.fullmatch(text):
        title = minimum[1].removesuffix(" 기능")
        body = _statement(title, title)
        if body.endswith("할 수 있어야 합니다."):
            body = body.removesuffix("할 수 있어야 합니다.") + "하는 기능을 필수로 제공합니다."
        else:
            body = f"{title} 기능을 필수로 제공합니다."
    elif excel := re.search(r"(.+?)(?:만|을|를)\s*(?:모아서?|추려서?|골라서?)?\s*(엑셀|CSV|xlsx)(?:\s*파일)?(?:로|을)\s*(?:받|다운로드|내려받|저장)", text, re.I):
        operation = "저장" if excel[0].endswith("저장") else "다운로드"
        title = f"{_subject(excel[1])} {excel[2]} {operation}"
        body = _statement(text, original)
        body = re.sub(r"(?:내려)?받을 수", "다운로드할 수", body)
    elif menu := re.fullmatch(r"(.+?)\s*보여\s*줄\s*(.+?)(?:만|이|가)?\s*필요(?:해요|합니다)", text):
        title = f"{menu[2]} 조회"
        body = f"{menu[2]}에 {menu[1]} 표시합니다."
    elif re.search(r"(?:로그인|가입)\s*(?:없이|하지 않아도)", text):
        subject = re.search(r"([\w]{2,12})(?:을|를)\s*(?:볼|조회할|열람할|신청할|예약할|검색할|주문할)", text)
        operation = re.search(r"(예약|주문|검색|신청)할", text)
        title = "비회원 " + (subject[1] + " " if subject else "") + (operation[1] if operation else "조회")
    elif re.search(r"\d+\s*명", text):
        title = "이용 인원 제한"
    elif sorting := re.fullmatch(r"(.+?)(?:을|를|은|는)\s*(\w+순)(?:으로|로)\s*정렬(?:해\s*주세요|합니다|해요)", text):
        title = f"{sorting[1]} {sorting[2]} 정렬"
        body = f"{sorting[1]}{particle(sorting[1], '을를')} {sorting[2]}으로 정렬합니다."
    elif result := object_action(text, _subject):
        title, body = result
    if not title:
        title = _action_name(text)
    if not body:
        body = _statement(text, original)
    if not title or len(title) > 55 or re.search(r"주세요|싶|해야|하고|어야|는지|좋겠|[.!?]", title):
        action = ACTION.search(text)
        title = action[0] if action else item.title
    if item.item_key in saved:
        title = saved[item.item_key].title
    return item.model_copy(update={"title": title, "text": body})


def unresolved_wording(item):
    """Do not publish a wish, partial predicate or a reply fragment as an action."""
    if item.item_key in {"budget", "delivery_date"} or len(item.text) > 320:
        return False
    dangling = re.compile(r"(?:하고|받고|또는|아니면|그리고|거나|할지|[,，:])$")
    colloquial = re.compile(r"(?:좋겠어요|싶어요|싶은데요|싶습니다|주세요|해줘요?|원해요?|주실래요|모르겠는데요|해줬으면\s*해요)$")
    title, body = (value.strip().rstrip(".!。~") for value in (item.title, item.text))
    if title == body and not SCOPE.search(body) and not re.search(r"\d|최대|최소", body):
        return True
    if item.state == "UNDECIDED" and INCOMPLETE_TOPIC.search(title) and not SCOPE.search(title):
        return True
    return bool(dangling.search(title) or dangling.search(body) or colloquial.search(title)
                or colloquial.search(body) or (title == body and len(body) > 18 and " " in body))


# A named measure is the requested output, unlike an open-ended list of records.
MEASURE_VIEW = re.compile(
    r"(?:시간|시각|일시|날짜|금액|가격|잔액|수량|건수|인원|횟수|비율|평균|합계|"
    r"[가-힣]{1,12}(?:률|율|액|점수)|별\s*[가-힣]{1,12}량)\s*(?:[을를]|만)?\s*(?:조회|확인|표시|열람)")
PERMISSION_ACTION = re.compile(
    r"(?:조회|열람|접근|확인|수정|편집|삭제|등록|작성|승인|취소|다운로드|업로드|공유|제출|신청|예약|변경)"
    r"(?!자|한\s|하지\s*않은|[을를]\s*(?:취소|변경|승인)|\s+(?:내역|목록|담당|명단))|"
    r"볼(?=\s*수)|올릴(?=\s*수)")
ACTOR = re.compile(
    rf"(?:^|\s)(?:누구나|누구든지?|(?:{ROLES}|사람|분|본인|사서|[가-힣]{{1,8}}(?:팀|인|장))"
    r"들?(?:만[이가]?|이|가|은|는|도))\s+")
ACTION_GROUP = {"편집": "수정", "열람": "조회", "볼": "조회", "올릴": "업로드"}


def repeated_permission(question, known):
    """Match actor, operation and (when named) object within a single statement."""
    actions = PERMISSION_ACTION.findall(question)
    if not re.search(r"누가|누구|어떤\s*(?:사람|역할|사용자)", question):
        return None
    if not actions and not re.search(r"권한|누가\s*.+할\s*수", question):
        return None
    if len(actions) != 1 or re.search(
            r"추가로|이외|외에도|다른|대신|예외|위임|부여할|중\s*누|누구에게\s*(?:제출|공유)", question):
        return False
    action = ACTION_GROUP.get(actions[0], actions[0])
    prefix = question.split(actions[0], 1)[0]
    targets = re.findall(r"(?:^|\s)((?:[가-힣]{1,12}\s+){0,2}[가-힣]{1,16})[을를은는도](?=\s|$)",
                         re.sub(r"누가\s*", "", prefix))
    for clause in re.split(r"[.!?。\n]", known):
        # A waived prerequisite can itself contain a verb (등록하지 않은 사람).
        # It identifies a viewer, not another action to be implemented.
        clause = re.sub(GUEST, "비회원도 ", clause)
        verbs = list(PERMISSION_ACTION.finditer(clause))
        if len(verbs) != 1 or ACTION_GROUP.get(verbs[0][0], verbs[0][0]) != action:
            continue
        before, after = clause[:verbs[0].start()], clause[verbs[0].end():]
        if re.search(r"않|없|불가|금지|거부|제외|미정|보류|제한|논의|고민", after):
            continue
        if any(t not in before for t in targets):
            continue
        actor = ACTOR.search(before)
        if actor and actor[0].strip().endswith("만") and re.fullmatch(
                r"(?:따로|별도로|모아서)\s*", before[actor.end():]):
            continue
        if actor and not re.search(r"올린|[가-힣]{1,12}한\s|만든|쓴\s|준\s|받은|하면|하고|하지\s*못", before[actor.end():]):
            return True
        if action in {"조회", "확인", "접근"} and re.search(GUEST, before):
            return True
    return False


COUNT_LIMIT = re.compile(
    r"(?P<bound>최대|최소|한도는?|당)?\s*(?:\d{1,6}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s*"
    r"(?P<unit>개|장|명|건|회|자|대)(?=까지|씩|만|이내|이하|이상|입니다|[을를]|\s|[.!?]|$)")

# A request to view the original media or a named value does not imply
# an additional table of fields. An open-ended record or list can need one.
EXPLICIT_VIEW = re.compile(
    r"(?:사진|영상|이미지|원본|녹음|파일|위치|상태|여부|결과값|날짜|일시|번호|이름|주소)"
    r"(?:[을를]|만)?\s*(?:직접\s*|따로\s*|그대로\s*)?(?:조회|열람|확인|볼\s*수|표시)|"
    r"[가-힣]+만\s*(?:따로|별도로|모아서)\s*(?:조회|확인|열람)")
VIEW_TARGET = re.compile(r"(내역|시간표|일정|명단|지도|현황)[을를]?\s*조회")
EXPLICIT_CAPTION = re.compile(
    r"[가-힣a-zA-Z0-9’”'\"](?:이?라고|이?라는\s*(?:표시|글자|문구)[를로]?)\s*"
    r"(?:표시|보여|노출|기재)(?!하지\s*않)")
CHOICE_OF_PRESENCE = re.compile(
    r"(?P<object>[가-힣]{1,16}?)(?:[이가]\s*(?:있는지\s*없는지|있는지\s*여부)|"
    r"(?:[을를]\s*)?\s*(?:보유|소지|지참|소유)?\s*(?:여부|유무))[을를]?\s*"
    r"(?:선택|고르|체크|입력|표시)")


def redundant_detail(question, known):
    """Distinguish a supplied output or choice from a genuinely open detail."""
    if re.search(r"추가|다른|외에|별도|함께|정렬|위치|색상|크기|순서|기간|형식|예외|필수|선택 사항", question):
        return False
    if EXPLICIT_CAPTION.search(known) and re.search(
            r"(?:어떻게|무엇으로|어떤\s*문구로|뭐라고|무엇이라고)\s*(?:표시|노출|보여|기재)|"
            r"(?:표시|보여|노출|기재)할\s*문구", question):
        # 'Sold out' does not settle the label for a different state.
        if state := re.search(r"([가-힣]{2,16})일\s*(?:때|경우)", question):
            if state[1] not in known:
                return False
        return True
    if EXPLICIT_VIEW.search(known) and not VIEW_TARGET.search(known) and re.search(
            r"(?:어떤|무슨)\s*(?:정보|데이터|항목|내용|값)|무엇을\s*(?:보여|표시|확인|조회)", question):
        return True
    # A presence/absence selector does not need the client's own inventory.
    if re.search(r"어떤|무엇|무슨|뭔가요", question):
        for field in CHOICE_OF_PRESENCE.finditer(known):
            if field["object"] in question and not re.search(r"경우|없으면|있으면|선택하면|선택한\s*뒤", question):
                return True
    return False


def missing_detail(text):
    """An observable outcome the client can describe without implementation knowledge."""
    if "추천" in text and not re.search(r"결과|함께|표시|이유", text):
        return "추천 결과에 어떤 정보를 보여 주면 될까요?"
    if re.search(r"엑셀|CSV|xlsx", text, re.I) and not re.search(r"열|항목|필드|번호", text):
        return "파일에 어떤 항목을 담아야 하나요?"
    if OPERATING_LIMIT.search(text):
        return ""
    if FIELD_TO_RESULT.search(text):
        return ""
    if re.search(r"(?:입력|선택)하면[^.!?]{1,60}검색", text):
        return "" if re.search(r"검색\s*결과|표시할\s*항목|정렬", text) else "검색 결과에 어떤 정보를 표시할까요?"
    # Separate features can be in different sentences. A menu lookup is
    # not evidence that the client is asking to look up existing bookings.
    if (re.search(r"메뉴[^.!?]{0,16}(?:조회|표시|보여)", text)
            and re.search(r"예약(?:[을만도]?\s*(?:받|접수)|할\s*수|합니다)", text)
            and not re.search(r"시간대|요일|영업|마감|취소|오픈|\d+\s*시", text)):
        if re.search(r"가격|이름|사진|메뉴명|메뉴\s*정보", text):
            return "예약할 수 있는 시간대는 언제인가요?"
        return "메뉴에 표시할 정보와 예약 가능한 시간대를 알려 주실 수 있나요?"
    if ("예약" in text and not re.search(r"취소|영업|시작|마감|시간대|조회|현황|변경|요일|오픈|\d+\s*시", text)
            and (not re.search(r"정원|인원|명", text) or re.search(r"예약[을만도]?\s*(?:받|접수)", text))):
        return "예약할 수 있는 시간대는 언제인가요?"
    if "검색" in text and not SEARCH_FIELD.search(text):
        return "어떤 정보를 기준으로 검색할 수 있어야 하나요?"
    if "메뉴" in text and not re.search(r"가격|이름|사진", text):
        return "메뉴에 어떤 정보를 표시할까요?"
    for clause in re.split(r"[.!?。\n]", text):
        if ("조회" not in clause or MEASURE_VIEW.search(clause) or EXPLICIT_VIEW.search(clause)
                or re.search(r"상세|항목|목록|표시|허용하지|열람|전용|에게는", clause)):
            continue
        if target := VIEW_TARGET.search(clause):
            return f"{target[1]}에 어떤 정보를 표시하면 될까요?"
        return "조회 결과에 어떤 정보를 표시할까요?"
    return ""


def clarify_detail(question, known):
    """Reject a model asking the client to implement, re-confirm or use the product."""
    question = re.sub(r"누구\s*가(?=\s|[?？]|$)", "누가", question)
    if re.search(r"사이트|홈페이지|웹사이트", question) and re.search(
            r"크기|이유|규모|원하|싶으|만들|목적", question):
        return "" if known else "이 서비스에서 사용자가 어떤 일을 할 수 있어야 하나요?"
    if not known:
        return question
    if re.search(r"(?:사이트|홈페이지|앱)(?:는|가|이|은)?\s*어디", question):
        if re.fullmatch(r"[가-힣 ]{1,30}목록[을를은는]?\s*(?:표시|조회)(?:합니다|할 수 있어야 합니다)[.]?", known):
            return "목록에 어떤 정보를 표시하면 될까요?"
        return missing_detail(known)
    repeated = repeated_permission(question, known)
    if repeated is not None:
        return missing_detail(known) if repeated else question
    if redundant_detail(question, known):
        return ""
    if FIELD_TO_RESULT.search(known) and re.search(
            r"검색어|키워드|무엇으로|어떤\s*(?:내용|정보|항목|값|필드|기준)|무엇을\s*(?:표시|검색|입력)", question):
        return ""
    if MEASURE_VIEW.search(known) and re.search(
            r"(?:어떤|무슨)\s*(?:정보|데이터|항목|내용|값)|무엇을\s*(?:보여|표시|확인|조회)", question):
        return ""
    # Do not conflate a per-file size, number of files and number of people.
    for limit in COUNT_LIMIT.finditer(known):
        unit = limit["unit"]
        if (limit["bound"] == "최대" and "최소" in question) or (limit["bound"] == "최소" and "최대" in question):
            continue
        if re.search(rf"몇\s*{unit}|{unit}수\s*(?:제한|한도|상한|는|가)", question):
            return missing_detail(known)
    if re.search(r"어떤 기능이 필요|어떤 기능을 어떻게|어떤 작업을 하고|정확히 무슨", question):
        return missing_detail(known) or (question if "제작을 요청" in known else "")
    # Runtime input values belong to the eventual end user. A client can
    # specify the fields and result format without trying out the workflow.
    if "입력하면" in known and "추천" in known and not re.search(r"결과|표시|함께|항목|기준", question):
        return missing_detail(known)
    if re.search(r"(?:입력|선택)하면[^.!?]{1,60}검색", known) and not re.search(
            r"결과|항목|정렬|필터|표시|개수|기준", question):
        return missing_detail(known)
    if re.search(r"필요하(?:세요|신가요|실까요)|필요한가요|원하시나요|포함할까요|해야\s*하나요", question) and re.search(
            r"조회|열람|신청|예약|확인|검색|저장|발송|제출|등록|이용|알림|추천|다운로드", question):
        return missing_detail(known)
    if re.search(GUEST + r"|회원만", known) and re.search(
            r"권한|누구|누가|회원|로그인|자격", question):
        return missing_detail(known)
    if re.search(r"(?:언제|어떻게)\s*(?:등록|신청|검색|이용|다운로드|입력|승인|수정|접수|사용)|싶으신가요", question):
        return missing_detail(known)
    if "기록" in known and re.search(r"어떻게\s*(?:기록|저장|남기)", question):
        return missing_detail(known)
    if "검색" in known and SEARCH_FIELD.search(known) and re.search(r"검색|기준|입력|키워드|찾|알려", question):
        return ""
    if OPERATING_LIMIT.search(known) and re.search(r"언제|시간|분|일|얼마|최대|기간|기한", question):
        return ""
    if re.search(r"이유|왜\s|어떻게\s*(?:하면|하나|해야|할\s*수|되나)", question):
        return missing_detail(known)
    if re.search(r"받는\s*방법|구현|기술\s*스택|프레임워크|기능을?\s*의미", question):
        return missing_detail(known)
    if re.search(r"형식|기준|항목|범위|조건", question) and question.endswith("주세요."):
        return question
    if re.search(r"표시하지|허용하지|열람 제한|공개하지|포함하지", known):
        return ""
    if "입력하면" in known and re.search(r"알려|입력해|몇|얼마|원하시", question):
        return missing_detail(known)
    if re.search(r"언제\s*이용|계획이에요|하시겠|주실|필수|어떻게.*(?:등록|올리|확인|조회|보여|다운로드)", question):
        return missing_detail(known)
    if ("제작을 요청" not in known and not re.search(r"어떤|무엇|어느|어디|누구|누가|몇|언제|어떻게|얼마", question)
            and re.search(r"할까요|하나요|나요|인가요|되나요|드릴까요|겠어요|주세요|하실까요", question)):
        return missing_detail(known)
    if "더 자세히 설명" in question:
        return missing_detail(known) or question
    if "사용자가 어떤 일을" in question or "어떤 기능이 필요한" in question:
        return missing_detail(known) or ("" if re.search(r"\d+\s*(?:명|시간|분|일)", known) else question)
    if re.search(r"로그인|회원\s*가입|결제|문자|카드", question) and not any(
            token in known for token in ("로그인", "회원", "결제", "문자", "카드")):
        return missing_detail(known)
    if (re.search(r"구현|개발\s*방법|기술\s*스택|프레임워크|어떤\s*기능을?\s*의미|"
                  r"받는\s*방법|어떻게\s*(?:사용|이용|골라|선택)|언제\s*방문|보여\s*드릴|"
                  r"가능하나요|가능한가요|보여\s*줄까요|원하세요|원하시나요|할\s*수\s*있나요", question)
            and not re.search(r"어떤|누가|언제까지|몇\s*명|어디|어느|무엇|누구", question)):
        return missing_detail(known)
    if "추천" in known and re.search(r"원하시|원하세|좋아하시|취향|느낌|기분|분위기", question):
        return missing_detail(known)
    return question


def combine_guest_view(selected, saved):
    """Combine an otherwise bare display action and its guest rule from the same source.

    Preserve both when either has independent fields, different roles, or a saved ID.
    """
    for key, rule in list(selected.items()):
        if key in saved or rule.state != "KNOWN" or rule.kind != "CONDITION":
            continue
        gate = re.fullmatch(r"(.+?로그인\s*없이\s+)(\w{2,14})(을|를)\s*조회할 수 있어야 합니다\.", rule.text)
        if not gate:
            continue
        matching = []
        for feature_key, feature in selected.items():
            if (feature_key in saved or feature.state != "KNOWN" or feature.kind != "FEATURE"
                    or feature.source_ids != rule.source_ids):
                continue
            shown = re.fullmatch(r"([\w ]{1,24})(?:을|를) 표시합니다\.", feature.text)
            if (shown and shown[1].endswith(gate[2]) and feature.title == shown[1] + " 조회"
                    and not re.search(r"만 |및 |와 |과 |에게 |에 ", shown[1])):
                matching.append((feature_key, feature, shown[1]))
        if len(matching) == 1:
            feature_key, feature, obj = matching[0]
            selected[feature_key] = feature.model_copy(update={
                "title": "비회원 " + feature.title,
                "text": f"{gate[1]}{obj}{gate[3]} 조회할 수 있어야 합니다.",
            })
            selected.pop(key)
