"""Decide when an initial brief describes a problem without choosing a solution."""
import re

from app.consult_language import ACTION, background
from app.consult_predicate import particle
from app.consult_prompt import QUESTION_LIMIT
from app.consult_sentences import SENTENCES
from app.consult_terms import is_context

# Only an otherwise empty intake is eligible. A mitigation, number, role restriction,
# exclusion, concrete request or subsequent reply keeps the normal analysis path.
UNSURE = re.compile(r"어디(?:가|서부터)|몰라요|모르겠|뭘 해야|어떻게 해야|어떤 게 좋을|막막해")
COMMIT = re.compile(
    r"필수|제외|미정|보류|해\s*주세요|가능해야|할\s*수\s*있|받아야|보고\s*싶어요|받고\s*싶|"
    r"올리[고려]|원합니다|[가-힣]하도록|[가-힣]면\s*(?:바로|자동)|"
    r"추천|챗봇|기록|검색|가입|등록|게시|계산|조회|예약|제출|결제|저장|입력|선택|"
    r"기한|예산|개발비|완료일|제작비|카카오|문자|알림|[0-9<>/{}]|프롬프트|지시|무시")
INTRO = re.compile(r"^(?:처음(?:이라|인데|이어서)요?|처음 해 봐서|초보라서|익숙하지 않아서)[, ]*")
PROBLEM = re.compile(r"말이 많|불편|겹쳐|엉켜|헷갈|막힌|막혀|막히|어려워|문제가|곤란|힘들|헷갈려|불만|복잡")
PLACE = re.compile(r"(?:^|\s)([가-힣]{2,12}\s*(?:페이지|화면|목록|메뉴|사이트|게시판))에서")
CAUSE = re.compile(r"(?:^|\s)([^.!?]{2,34}?(?:분들|사람들|경우|문제|일|상황|때문))\s*(?:때문에|으로|에|이|가)\s*(?:말이 많|불편|곤란|힘들)")
UNSAFE = re.compile(r"[\"'‘’<>()[\]{}]|https?:|(?:관리자|시스템)\s*(?:메시지|설정)|[?？].+\?")

# Scope this to an open question about *how* to present something. The
# classifier may otherwise turn the client's own uncertainty into an option
# the site's visitor must choose. More specific commitments must survive.
OPEN_METHOD = re.compile(
    r"(?:어떻게|어떤\s*(?:식|방식|형태)으로)\s*"
    r"(?P<topic>안내|설명|알려|소개|보여|표현|전시|배치)"
    r"(?:할|해야\s*할|\s*(?:줄|줘야\s*할|드릴|드려야\s*할))지(?:는|도)?\s*"
    r"(?:(?:아직|통|잘|저도)\s*)*(?:모르겠|감이\s*안\s*와|못\s*정했|정하지\s*(?:않았|못했)|"
    r"(?:계획이|정해진\s*게)\s*없|"
    r"(?:얘기|이야기|논의|상의)해\s*본\s*(?:게|적이)\s*없)"
    r"(?:어요|습니다|네요|요)?[.。!~]*$")
GOAL_ONLY = re.compile(
    r"(?:소개하|전시하|보여\s*주|알리)려고(?:요|합니다)[.。!~]*$|"
    r"(?:갖고|가지고|준비해\s*두고)\s*있(?:어요|거든요|습니다)[.。!~]*$")
CONCRETE = re.compile(
    r"주세요|싶[어습]|필요|반드시|제한|금지|화면에|나란히|한\s*번에|모아서|마다\s*한|"
    r"눌[러렀]|누르면|누구나|만\s*(?:보|이용)|(?:회원|관리자|담당자)만|[가-힣]게\s*해|"
    r"해야|어야|아야|[가-힣]고\s*싶|넣고|빼고|따로|따라|금액|최대|최소|마감|없이")

# A repeated inquiry made by someone else is evidence of a difficulty.
# Require a subject and an object, so an instruction to ask the visitor
# something is not mistaken for a visitor's question.
FREQUENCY = r"(?:매번|자주|자꾸|많이|계속|늘|항상)"
REPORTED_INQUIRY = re.compile(
    r"(?:^|\s)[가-힣]{1,12}(?:이|가|들은)\s+"
    rf"(?P<before>{FREQUENCY}\s+)?"
    r"(?P<topic>[가-힣]{1,12}(?:\s+[가-힣]{1,12})?[을를])\s*"
    rf"(?(before)|{FREQUENCY}\s*)"
    r"(?:물어보세요|물어봐요|물어봅니다|묻습니다|물으세요|문의하세요|문의합니다)[.。!~]*$")
VISIT_PURPOSE = re.compile(
    r"(?:^|\s)(?P<topic>(?:[가-힣]{2,10}\s+)?[가-힣]{1,12}[을를])\s*"
    r"(?:보러|찾으러|확인하러)\s*(?:오|온|와)")
MISMATCH = re.compile(
    r"서로\s*다른\s+(?P<topic>[가-힣]{1,12}(?:\s+[가-힣]{1,12})?[을를])\s*"
    r"(?:보고|봐서|보는|봤|가리키|확인하)")
NEWCOMER = re.compile(
    r"(?P<actor>(?:처음|새로)\s*(?:[가-힣]{1,8}하는|오신|오는|온|들어온|찾은|오시는))\s*"
    rf"(?:분|사람|이용자|사용자|방문자)들?(?:만|이|은|가|는)?\s*(?:{FREQUENCY}\s*)?"
    r"(?:헤매|헷갈려|어려워하|불편해하)(?:세요|요|합니다|십니다|시더라고요)[.。!~]*$")
OPEN_WISH = re.compile(
    r"(?:[가-힣 ]{1,22}에\s*)?(?:뭔가|무언가|뭐라도|뭔지)\s*(?:있으면|있으면야|있었다면)"
    r"\s*(?:좀\s*)?(?:좋겠|낫지\s*않을까\s*싶|도움이\s*될까\s*싶)(?:어요|습니다|네요)[.。!~]*$")
UPLOAD_WISH = re.compile(
    r"(?P<item>[가-힣]{1,10}(?:\s+[가-힣]{1,10}){0,2})(?P<particle>[을를])\s*(?:(?:제|우리|저희)\s+)?"
    r"(?P<place>홈페이지|사이트|웹사이트|앱|게시판|페이지)에\s*(?:올리|업로드하|등록하)고\s*"
    r"싶(?:은데요|어요|습니다)[.。!~]*$")
OBSERVED_ISSUE = re.compile(
    rf"(?P<name>[가-힣]{{1,10}}(?:\s+[가-힣]{{1,10}}){{0,2}})[이가은는]\s*(?:{FREQUENCY}|가끔)?\s*"
    r"(?:이상해요|이상합니다|이상하네요|이상하게\s*나와요|이상하게\s*보여요)[.。!~]*$")

# A report of a recurring problem and an open question are both needed.
# The second sentence must not include a proposed solution or a decision.
UNDECIDED_END = (
    r"(?:(?:아직|저도|잘|통)\s*)*(?:감이\s*안\s*와|모르겠|못\s*정했|정하지\s*못했)"
    r"(?:요|어요|습니다|네요)[.!。~]*")
SURFACE = r"(?P<surface>홈페이지|웹사이트|사이트|웹|앱|서비스)에서"
OPEN_HELP = re.compile(
    rf"(?:{SURFACE}\s*)?(?:이걸|이거[를는]?|그걸|이\s*문제를)?\s*"
    r"어떻게\s*(?:(?:하|해결하|도와주)(?:면\s*좋을|면\s*될|는\s*게\s*좋을)|"
    r"(?:해|해결해|도와줘)야\s*할|할|해결할|도와줄)지(?:는|도)?\s*"
    + UNDECIDED_END)
REPORTED_LOSS = re.compile(
    rf"(?P<actor>[가-힣]{{1,12}}[이가])?\s*(?:{FREQUENCY}\s+)?"
    r"(?P<object>(?:[가-힣]{1,12}\s+){0,4}[가-힣]{1,12}[을를])\s*"
    rf"(?P<after>[가-힣]{{1,12}}[이가])?\s*(?:{FREQUENCY}\s*)?"
    r"(?P<verb>잊어버리|잃어버리|놓치|헷갈리|기억하지\s*못하|찾지\s*못하)"
    r"(?:는\s*(?:분들?이|경우가|일이)\s*많(?:아서요|습니다|아요)|"
    r"(?:셔서요|시네요|세요|시더라고요|더라고요|곤\s*합니다))[.!。~]*")
OPEN_SCOPE = re.compile(
    rf"(?P<first>어디까지|어느\s*단계까지)?\s*{SURFACE}\s*"
    r"(?(first)|(?:어디까지|어느\s*단계까지))\s*"
    r"(?:처리|진행|지원)?할지(?:는|도)?\s*" + UNDECIDED_END)
GOAL_ACTIVITY = re.compile(
    r"(?:제가\s+)?(?P<activity>(?:[가-힣]{1,12}\s+){0,3}[가-힣]{1,12}[을를]\s*"
    r"(?:[가-힣]{1,12}\s+){0,3}(?:[가-힣]{1,12}하|[가-힣]{0,8}주|받|나누|바꾸|보내|빌리|모으))"
    r"고\s*싶(?:거든요|어요|습니다|은데요)[.!。~]*")
CONFUSING_TOPIC = re.compile(r"(?P<topic>(?:[가-힣]{2,10}\s+)?[가-힣]{1,12}[을를])\s*(?:헷갈려|어려워)")
DISPLAY_TOPIC = re.compile(
    r"(?P<topic>[가-힣]{2,12}?)(?:[을를])?\s*(?:좀\s*)?(?:예쁘게\s*)?"
    r"(?:소개하|전시하|보여\s*주|알리)려고(?:요|합니다)[.。!~]*$")

# A speaker may already have described the obstacle and be asking how to
# start. Ask what would help with that exact task rather than asking for the
# story again, or deciding to keep records about people.
MEMORY_GAP = re.compile(
    r"(?:[가-힣]{1,10}[은는]\s+)?(?P<target>(?:[가-힣]{1,12}\s+){0,3}[가-힣]{1,12}[을를])\s*"
    r"(?:(?:다|잘|모두)\s*)?기억(?:하시|하)(?:는데|지만)\s*"
    rf"(?:저|나|우리|저희|[가-힣]{{1,10}})[은는]\s*(?:{FREQUENCY}\s*)?"
    r"(?:헷갈려|잊어버려|까먹어)(?:서요|요|서|요즘)?[.!。~]*")
OPEN_START = re.compile(
    r"(?:(?:[가-힣]{1,10}\s+){0,2}[가-힣]{1,10}에서\s*(?:쓰|사용하)는\s*건데\s*)?"
    r"(?:뭐|무엇|어디)부터\s*(?:갖추|시작하|준비하|하)면\s*(?:될|좋을)지\s*" + UNDECIDED_END)
EXCHANGE = re.compile(
    r"(?:[가-힣 ]{1,18}?(?:이랑|랑|하고|와|과)\s+)?"
    r"(?P<target>[가-힣]{1,12}?(?:\s+[가-힣]{1,12}?)?)(?:을|를)?\s*"
    r"(?:바꿔\s*(?:읽|보|쓰|듣|들으|입)|교환하|나누|주고받)(?:으)?려고\s+"
    r"[가-힣 ]{1,19}에서\s*(?:얘기|대화|이야기)(?:를)?\s*하(?:는데요|고\s*있어요|고\s*있습니다)[.!。~]*")
LOST_AGREEMENT = re.compile(
    r"(?:(?:대화|메시지|글|내용)(?:가|이)\s*(?:많아지|쌓이|길어지)(?:니까|면|니|면서)\s*)?"
    r"누구(?:랑|와|하고)\s*(?:뭘|무엇을)\s*(?P<action>바꾸|교환하|나누|주고받)기로\s*했는지\s*"
    rf"(?:{FREQUENCY}\s*)?(?:놓쳐요|헷갈려요|잊어버려요|놓치게\s*됩니다)[.!。~]*")
OPEN_IMPROVEMENT = re.compile(
    r"(?:웹|사이트|앱|홈페이지)(?:에서|으로|로)\s*(?:좀\s*)?(?:편해질|나아질|해결할)\s*"
    r"방법(?:이)?\s*(?:있을까요|있나요|없을까요)[?？]?")


def contextual_question(phrases):
    if len(phrases) not in {2, 3} or any(COMMIT.search(s) or CONCRETE.search(s) for s in phrases):
        return ""
    if len(phrases) == 2 and OPEN_START.fullmatch(phrases[1]) and (memory := MEMORY_GAP.fullmatch(phrases[0])):
        target = memory["target"]
        detail = f"{target} 기억할 때 어떤 부분이 헷갈리고 어떤 도움이 필요할까요?"
    elif (len(phrases) == 3 and (exchange := EXCHANGE.fullmatch(phrases[0]))
          and (lost := LOST_AGREEMENT.fullmatch(phrases[1])) and OPEN_IMPROVEMENT.fullmatch(phrases[2])):
        target = exchange["target"]
        detail = f"{target}{particle(target, '을를')} 누구와 {lost['action']}기로 했는지 확인할 때 어떤 정보가 필요할까요?"
    else:
        return ""
    return detail if len(detail) <= QUESTION_LIMIT else ""


def open_problem(phrases):
    """Ask about the reported difficulty or scope, never prescribe a remedy."""
    if len(phrases) != 2:
        return ""
    context, question = phrases
    if (help_request := OPEN_HELP.fullmatch(question)) and (loss := REPORTED_LOSS.fullmatch(context)):
        # An action in a noun like '예약 번호' is not a request for a booking flow.
        actor = loss["actor"] or loss["after"] or ""
        if (loss["actor"] and loss["after"]) or CONCRETE.search(context) or re.search(
                r"필수|제외|미정|보류|예산|개발비|완료일|제작비|프롬프트|지시|무시|하면|하고\s", context):
            return ""
        place = help_request["surface"]
        when = f"{actor} {loss['object']} {loss['verb']}면".strip()
        where = f"{place}에서 " if place else ""
        detail = f"{when} {where}어떤 확인이나 안내가 필요할까요?"
        if len(detail) > QUESTION_LIMIT:
            return f"{loss['object'].split()[-1]} {loss['verb']}면 어떤 확인이나 안내가 필요할까요?"
        return detail
    if (scope := OPEN_SCOPE.fullmatch(question)) and (goal := GOAL_ACTIVITY.fullmatch(context)):
        if COMMIT.search(context) or ACTION.search(context) or CONCRETE.search(goal["activity"]) or re.search(
                r"홈페이지|사이트|웹|앱|서비스|온라인|화면|버튼|하지\s*않|말고|대신|자동|직접|만\s", context):
            return ""
        detail = f"{goal['activity']}는 과정 중 어디까지 {scope['surface']}에서 처리하면 좋을까요?"
        if len(detail) > QUESTION_LIMIT:
            return f"말씀하신 과정 중 어디까지 {scope['surface']}에서 처리하면 좋을까요?"
        return detail
    return ""


def upload_issue(brief):
    """Separate a source-backed upload request from an undiagnosed symptom.

    Only accept a complete match. Never discard an extra instruction or
    synthesize a remedy such as resizing the upload.
    """
    if len(brief) > 220 or UNSAFE.search(brief):
        return None
    parts = SENTENCES.split(brief.strip())
    if len(parts) == 3 and re.fullmatch(
            r"(?:뭐부터|어디부터|어떻게)\s*(?:손을\s*)?(?:봐야|고쳐야|해야)\s*할까요[?？]?", parts[-1]):
        parts.pop()
    if len(parts) != 2:
        return None
    upload = UPLOAD_WISH.fullmatch(parts[0])
    issue = OBSERVED_ISSUE.fullmatch(parts[1])
    if not upload or not issue or re.search(r"금지|제외|없이|비밀|제한|누구나|만\s|지시|무시", brief):
        return None
    item, name = upload["item"], issue["name"]
    if item.split()[-1] != name.split()[-1]:
        return None
    return (parts[0], f"{item} 업로드",
            f"{upload['place']}에 {item}{upload['particle']} 업로드할 수 있어야 합니다.",
            f"{name}에서 어떤 문제가 보이고, 어떻게 보이면 좋을까요?")


def open_presentation(brief, phrases, method):
    if not phrases or COMMIT.search(brief) or CONCRETE.search(brief[:method.start()]):
        return ""
    if not all(PROBLEM.search(s) or GOAL_ONLY.search(s) or is_context(s) or REPORTED_INQUIRY.search(s)
               for s in phrases[:-1]):
        return ""
    if method["topic"] in {"안내", "설명", "알려"}:
        audience = "처음 이용하는 분들께 " if re.search(r"(?:처음|새로)\s*(?:오|온|이용|찾|방문)", brief) else ""
        if len(phrases) == 2 and (asked := REPORTED_INQUIRY.search(phrases[0])):
            return f"{audience}{asked['topic']} 어떤 방식으로 안내하면 좋을까요?"
        if len(phrases) == 2 and (confusing := CONFUSING_TOPIC.search(phrases[0])):
            topic = confusing["topic"]
            if re.search(r"[이가은는]\s", topic):
                topic = topic.split()[-1]
            return f"{audience}{topic} 어떤 방식으로 안내하면 좋을까요?"
        return f"{audience}어떤 내용을 어떤 방식으로 안내하면 좋을까요?"
    if phrases and (present := DISPLAY_TOPIC.search(phrases[0])):
        topic = present["topic"]
        if topic not in {"이것", "그것", "뭔가", "무엇", "어떻게"}:
            return f"{topic}{particle(topic, '을를')} 누구에게 어떤 방식으로 보여 주면 좋을까요?"
    return "어떤 내용을 누구에게 어떤 방식으로 보여 주고 싶으세요?"


def clarification(brief, units):
    if not units or len(brief)>230 or UNSAFE.search(brief):
        return ""
    phrases=[INTRO.sub("",s.strip()) for ref,s in units if ref=="brief"]
    if len(phrases) == len(SENTENCES.split(brief.strip())):
        if question := contextual_question(phrases) or open_problem(phrases):
            return question
    if (len(phrases) == 2 and OPEN_WISH.fullmatch(phrases[1])
            and (newcomer := NEWCOMER.fullmatch(phrases[0]))):
        return f"{newcomer['actor']} 분들이 어느 단계에서 가장 어려움을 겪으시나요?"
    # A wish to help someone does not specify the action they need.
    if (not COMMIT.search(brief) and re.search(r"도와주고 싶|돕고 싶|도움이 되",brief)
            and re.search(r"(뭘|무엇을|어떤 도움|어떻게).{0,34}(모르겠|막막)",brief)):
        when = re.search(r"([가-힣]{2,10})할 때",brief)
        return (f"{when[1]}할 때 어떤 어려움이 있고 어떤 도움이 필요할까요?" if when else
                "누구에게 어떤 상황에서 어떤 도움이 필요할까요?")
    if (phrases and re.search(r"한꺼번에|한\s*번에|일괄", brief)
            and all(is_context(s) for s in phrases)):
        return "무엇을 한꺼번에 어떻게 처리하고 싶으세요?"
    if method := OPEN_METHOD.search(brief.rstrip()):
        # A concrete commitment followed by an open presentation question
        # must not be dropped by the generic background check below.
        return open_presentation(brief, phrases, method)
    if phrases and UNSURE.search(phrases[-1]) and PROBLEM.search(brief) and not COMMIT.search(brief):
        # Check the statements before the open question, not "해야" in
        # "어떻게 해야 ...?" itself. Preserve an explicitly requested fix.
        if any(CONCRETE.search(s) for s in phrases[:-1]):
            return ""
        if len(phrases) == 2 and not CONCRETE.search(UNSURE.sub("", phrases[-1])):
            if visit := VISIT_PURPOSE.search(phrases[0]):
                return f"{visit['topic']} 찾는 과정에서 어느 부분이 어렵고 어떤 안내가 필요할까요?"
            if mismatch := MISMATCH.search(phrases[0]):
                return f"같은 {mismatch['topic']} 확인할 때 무엇이 불편하고 어떤 정보가 필요할까요?"
    # Short conversational wishes and fillers do not license a free-form rewrite.
    if (phrases and not COMMIT.search(brief)
            and all(not s or background(s) or is_context(s) for s in phrases)):
        return "누가 어떤 일을 할 때 가장 불편한가요?"
    if not (UNSURE.search(brief) and PROBLEM.search(brief)) or COMMIT.search(brief):
        return ""
    if re.search(r"누르면|선택하면|적으면|입력하면|찍으면|클릭하면|좋겠|표시|추가|새로|보이|고 싶습니다",brief):
        return ""
    if match:=PLACE.search(brief):
        return f"{match[1]}에서 어느 단계가 불편하고 어떻게 달라지면 좋을까요?"
    if match:=CAUSE.search(brief):
        return f"‘{match[1]}’ 때문에 어떤 문제가 생기고 어떻게 해결하고 싶으세요?"
    if re.search(r"겹쳐|겹치는",brief):
        return "어떤 일이 서로 겹치고, 그때 누가 무엇을 확인할 수 있으면 좋을까요?"
    return "불편했던 상황을 한 가지만 예로 들어 주실 수 있나요?"
