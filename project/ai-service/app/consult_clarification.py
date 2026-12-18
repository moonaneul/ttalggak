"""Decide when an initial brief describes a problem without choosing a solution."""
import re

from app.consult_language import background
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
    r"(?:(?:아직|통|잘|저도)\s*)*(?:모르겠|감이\s*안\s*와|못\s*정했|정하지\s*않았|"
    r"(?:얘기|이야기|논의|상의)해\s*본\s*(?:게|적이)\s*없)"
    r"(?:어요|습니다|네요|요)?[.。!~]*$")
GOAL_ONLY = re.compile(
    r"(?:소개하|전시하|보여\s*주|알리)려고(?:요|합니다)[.。!~]*$|"
    r"(?:갖고|가지고|준비해\s*두고)\s*있(?:어요|거든요|습니다)[.。!~]*$")
CONCRETE = re.compile(
    r"주세요|싶[어습]|필요|반드시|제한|금지|화면에|나란히|한\s*번에|모아서|마다\s*한|"
    r"눌[러렀]|누르면|누구나|만\s*(?:보|이용)|(?:회원|관리자|담당자)만|[가-힣]게\s*해|"
    r"해야|어야|아야|[가-힣]고\s*싶|넣고|빼고|따로|따라|금액|최대|최소|마감|없이")


def open_presentation(brief, phrases, method):
    if not phrases or COMMIT.search(brief) or CONCRETE.search(brief[:method.start()]):
        return ""
    if not all(PROBLEM.search(s) or GOAL_ONLY.search(s) or is_context(s) for s in phrases[:-1]):
        return ""
    if method["topic"] in {"안내", "설명", "알려"}:
        audience = "처음 이용하는 분들께 " if re.search(r"처음\s*(?:오|이용|찾)", brief) else ""
        return f"{audience}어떤 내용을 어떤 방식으로 안내하면 좋을까요?"
    return "어떤 내용을 누구에게 어떤 방식으로 보여 주고 싶으세요?"


def clarification(brief, units):
    if not units or len(brief)>230 or UNSAFE.search(brief):
        return ""
    phrases=[INTRO.sub("",s.strip()) for ref,s in units if ref=="brief"]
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
