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


def clarification(brief, units):
    if not units or len(brief)>230 or UNSAFE.search(brief):
        return ""
    phrases=[INTRO.sub("",s.strip()) for ref,s in units if ref=="brief"]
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
