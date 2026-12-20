"""Interpret high-confidence grammatical constructions before free paraphrasing.

Substitution uses the operands in the current request, never profile or evaluation metadata.
An unmatched or mixed construction falls through to the ordinary consultation flow.
"""
import re
from app.consult_composition import operational, triggered
from app.consult_deferred import pending_term

PROJECT = r"(?:홈페이지|웹\s*사이트|웹\s*페이지|페이지|서비스|프로그램|웹|앱|사이트|시스템|이번\s*(?:의뢰|작업|개발))"
BUILD_COST = re.compile(
    rf"(?:이\s*)?{PROJECT}(?:을|를)?\s*(?:만드는데|만드는\s*데|제작하는\s*데|개발하는\s*데)\s*"
    r"(?:쓸|사용할|투입할)\s*(?:돈|예산|비용)은\s*([\d,]+(?:\.\d+)?\s*(?:억|만|천)?\s*원)(?:입니다|이에요|예요)?[.!。]?")
MONEY = re.compile(
    rf"^(?:이\s*)?{PROJECT}(?:을|를|의)?\s*(?:만드는|제작하는|개발하는|구축하는|고치는|수정하는|제작|개발|수정|구축)\s*"
    r"(?:덴|데는|데|비용|비용은|비는|에는|에|은|는)?\s*(?:최대\s*)?([\d,]+(?:\.\d+)?\s*(?:억|만|천)?\s*원)"
    r"(?:까지|까지는|이내|이하)?\s*(?:쓸 수 있어요|생각하고 있어요|가능합니다|입니다|예요|잡았어요|정도)?[.!。]?$")
WHEN = re.compile(
    rf"^(?:이\s*)?{PROJECT}(?:을|를|의)?\s*(?:제작|개발|구축|수정|오픈|완성|완료|납품)(?:은|는|을|를)?\s*"
    r"(\d{4}(?:년\s*\d{1,2}월\s*\d{1,2}일|[./-]\d{1,2}[./-]\d{1,2}))까지\s*(?:부탁(?:합니다|해요|드려요)|해주세요|해 주세요|입니다)?[.!。]?$")


CAP = re.compile(r"(?:제작비|제작 비용|구축비|개발비|개발 비용)(?:은|는|용으로)?\s*"
                 r"([\d,]+(?:\.\d+)?\s*(?:억|만|천)?\s*원)\s*(?:안으로|이내로?|이하로?|까지)"
                 r"\s*(?:생각해요|생각합니다|잡았어요|가능합니다|예상해요|입니다)?[.!。]?")


DEADLINE = re.compile(rf"(?:이\s*)?{PROJECT}(?:은|는)\s*"
                      r"(\d{4}(?:년\s*\d{1,2}월\s*\d{1,2}일|[./-]\d{1,2}[./-]\d{1,2}))까지\s*"
                      r"(?:부탁드립니다|부탁드려요|부탁합니다|부탁해요|완성해 주세요|필요해요|필요합니다)[.!。]?")
STATED_BUDGET = re.compile(rf"(?:{PROJECT}\s*(?:(?:만들|제작할|개발할|제작|개발|구축)\s*)?예산|제작비|개발비|구축비|"
                           r"(?:제작|개발|구축)\s*예산)(?:은|이|는|가)?\s*(?:따로\s*|별도로\s*)?"
                           r"([\d,]+(?:\.\d+)?\s*(?:억|만|천)?\s*원)(?:이에요|입니다|이요|(?:으로|을)?\s*"
                           r"(?:생각하고 있어요|생각합니다|생각 중입니다|잡았어요|계획하고 있습니다))?[.!。]?")
SHORT_DATE = re.compile(
    r"(?:마감일?|희망\s*완료일|납품일|완료일)(?:은|이|는|가)?\s*"
    r"(\d{4}(?:년\s*\d{1,2}월\s*\d{1,2}일|[-./]\d{1,2}[-./]\d{1,2}))(?:까지)?(?:이에요|입니다|이요)?[.!。]?"
)


def term(text):
    for key,pattern in (("budget",MONEY),("budget",CAP),("budget",STATED_BUDGET),("budget",BUILD_COST),
                        ("delivery_date",WHEN),("delivery_date",DEADLINE)):
        m=pattern.fullmatch(text.strip())
        if m:
            return key,m[1]
    return None


FINISH_DATE = re.compile(
    r"(\d{4}년\s*\d{1,2}월\s*\d{1,2}일)(?:에|까지)\s*(?:완성|완료|납품)(?:되면 좋겠어요|해 주세요|해 주시면 좋겠습니다)[.。]?"
)


def display_term(text):
    """Short dates are interpreted here only after the commercial key is known."""
    if match := SHORT_DATE.fullmatch(text.strip()) or FINISH_DATE.fullmatch(text.strip()):
        return "delivery_date", match[1]
    return term(text)


def commercial_parts(text):
    """Split only a fully recognized date + budget pair. Keep literal source slices."""
    text = text.strip()
    if len(text) > 320:
        return []
    if match := term(text):
        return [(text, *match)]
    parts = re.split(r"\s*(?:이고요?|이며|이구요|[,，](?!\d))\s*", text)
    if len(parts) != 2:
        return []
    matched = [(part, *rule) for part in parts if (rule := display_term(part))]
    return matched if {row[1] for row in matched} == {"budget", "delivery_date"} else []


def separate(brief):
    return " ".join(s for s in re.split(r"(?<=[.!?。])\s+|\n+",brief)
                    if not commercial_parts(s) and not pending_term(s))


def item(title, text):
    title=title.strip()
    text=text.strip()
    if len(title)>46 or len(text)>270 or not title or not text.endswith("니다."):
        return []
    return [dict(title=title,text=text)]


def topic(phrase):
    words=phrase.strip().split()
    return " ".join(words[-3:])


def object_form(noun):
    return noun+("을" if "가"<=noun[-1]<="힣" and (ord(noun[-1])-44032)%28 else "를")


def structured(brief):
    if len(brief)>500 or re.search(r"[<>{}]|시스템\s*지시|프롬프트|제외|빼고|기능은\s*미정|아직\s*고민",brief):
        return []
    if rows:=operational(brief) or triggered(brief):
        return rows
    # Presenting a prewritten explanation is not a request to infer the answer.
    m=re.fullmatch(r"(.{1,52}?)\s+((?:한|두|세|네|다섯|\d+)\s*(?:종류|개|장|건|명))[을를]\s*"
                   r"(고르면|선택하면)\s+(.{2,42}?(?:인지|되는지|있는지|맞는지))\s*"
                   r"(?:제가|저희가|운영자가)\s*(?:미리\s*)?(?:적어|써|작성해|등록해)\s*둔\s*(설명|안내문|글)이?\s*"
                   r"(?:떴으면|나오면|보이면)\s*좋겠어요[.]?",brief)
    if m:
        noun=m[1].split()[-1]
        return item(f"{noun} 선택에 따른 {m[5]} 표시",
                    f"{m[1].removeprefix('저희 ')} {object_form(m[2])} {m[3]} {m[4]} 미리 작성해 둔 {object_form(m[5])} 표시합니다.")
    # Keep the original start date distinct from a new start triggered by editing.
    m=re.fullmatch(r"(?:새로\s*)?(?:쓴|작성한|올린|등록한)\s*(.{1,18}?)[은는]\s*(하루|이틀|사흘|나흘|\d+\s*[일주])\s*"
                   r"동안\s*(.{1,18}?(?:맨 위|상단))에\s*(?:있으면 해요|있어야 해요|고정해 주세요)[.]\s*"
                   r"(?:중간에\s*)?(고치면|수정하면|고쳐도|수정해도)\s*(?:\2[을를]\s*)?다시\s*"
                   r"(세진 말고요|세지 마세요|세고요|세어 주세요)[.]?",brief)
    if m and m[4].endswith("면")==("세지" not in m[5] and "세진" not in m[5]):
        rule=("내용을 수정하면 수정 시점부터 표시 기간을 다시 계산합니다." if m[4].endswith("면")
              else "내용을 수정해도 표시 기간은 최초 작성 시점을 기준으로 계산합니다.")
        return item(f"{m[1]} 고정 표시 기간",f"새로 작성한 {object_form(m[1])} {m[2]} 동안 {m[3]}에 고정합니다. {rule}")
    # Preserve calendar exceptions as a single operation with the event they qualify.
    m=re.fullmatch(r"([^.!?]{2,32}?(?:날짜|일자))[을를]\s*(?:넣으면|입력하면|고르면)\s*(\d+\s*(?:주|일|개월))\s*뒤로\s*"
                   r"([가-힣]{2,12}일)[을를]\s*(?:잡아|설정해)\s*주세요[.]\s*그날이\s*([월화수목금토일])요일이면\s*"
                   r"([월화수목금토일])요일로\s*하루\s*미뤄\s*주세요[.]\s*([월화수목금토일])요일은\s*그대로입니다[.]?",brief)
    days="월화수목금토일"
    if m and days[(days.index(m[4])+1)%7]==m[5] and m[6]!=m[4]:
        return item(f"{m[3]} 계산과 요일별 조정",
                    f"{object_form(m[1])} 입력하면 {m[2]} 뒤를 {m[3]}로 정합니다. "
                    f"해당 날짜가 {m[4]}요일이면 {m[5]}요일로 하루 미루고 {m[6]}요일이면 그대로 둡니다.")
    # Distinguish the means of opening a page from the content shown on that page.
    m=re.fullmatch(r"(.{0,35}?(?:큐알|큐아르|QR|바코드|큐알코드|QR코드)[을를])\s*(.{1,16}?[이가])?\s*"
                   r"(?:찍으면|스캔하면|읽으면)\s*(?:제가|내가|저희가|우리가)?\s*(.{0,32}?(?:올린|등록한|갱신한)\s+)?"
                   r"(.{2,22}?)[이가]\s*(폰|휴대폰|화면|스마트폰)(?:에서|에)\s*(바로|즉시)?\s*"
                   r"(?:떴으면|열리면|보이면|나오면|나왔으면)\s*(?:좋겠어요|합니다|해요)[.]?",brief,re.I)
    if m:
        trigger=re.sub(r"(?:큐알|큐아르)[을를]$","QR 코드를",m[1])
        return item(f"{m[4]} 조회",f"{m[2]+' ' if m[2] else ''}{trigger} 스캔하면 {m[5]}에 "
                    f"{m[3] or ''}{object_form(m[4])} {m[6]+' ' if m[6] else ''}표시합니다.")
    # A single per-object calendar entry can yield a relative time, not a missed deadline.
    m=re.fullmatch(r"(.{1,20}?)마다\s*(.{2,24}?)\s*(?:날|날짜)[을를]\s*(달력|캘린더)에(?:서)?\s*(?:눌러서|선택해|골라)\s*"
                   r"(?:남기고|기록하고|저장하고)\s*마지막(?:으로)?\s*(.{2,24}?)\s*지\s*며칠\s*(?:됐는지|지났는지)\s*"
                   r"(?:보고 싶어요|보여 주세요|확인하고 싶어요)[.]?",brief)
    if m and m[2].replace(" ","")==m[4].replace(" ",""):
        return item(f"{m[1]}별 날짜 기록 및 경과 일수 조회",f"{m[1]}마다 {m[3]}에서 {m[2]} 날짜를 선택해 기록합니다. "
                    f"마지막으로 {m[4]} 날부터 오늘까지 며칠이 지났는지 표시합니다.")
    # Do not require a second, inferred input when the source is an ordered sequence.
    m=re.fullmatch(r"(.{1,42}?)(?:한테|에게)\s*(.{1,20}?)[을를]\s*(?:안 겹치게|겹치지 않게|중복 없이)\s*"
                   r"(?:추첨해서|추첨해|뽑아서)\s*(?:나눠 주는|배정하는|주는)\s*(?:기능|웹페이지|화면|사이트)(?:가|이)\s*필요.+",brief)
    if m:
        return item(f"{m[2]} 추첨 배정",f"{m[1]}에게 {object_form(m[2])} 추첨으로 배정합니다. "
                    f"같은 {m[2]} 값이 중복으로 배정되지 않도록 합니다.")
    # An object clarified in the last sentence qualifies the immediately preceding action.
    m=re.search(r"(?:^|[.]\s+)([^.!?]{1,40}?)\s*(?:하고|처럼)\s*(손가락|펜|마우스)(?:으로|로)\s*"
                r"(?:쓱\s*)?표시해 두고 싶(?:어요|거든요)[.]\s*([^.!?]{1,24}?(?:사진|그림|도면|이미지|지도))\s*위에(?:다가)?요[.]?$",brief)
    if m:
        return item(f"{topic(m[3])}에 위치 표시",f"{m[3]} 위에 {m[2]}으로 원하는 위치를 표시해 둡니다.")
    # Elapsed time crosses midnight. An example does not constrain the input range.
    m=re.fullmatch(r"(.{0,26}?)시작(?:하고|과|한 시각과)\s*(?:끝난|종료)\s*시각을\s*(?:치면|입력하면|적으면)\s*"
                   r"몇 시간\s*(?:쓴 건지|인지|사용했는지)\s*(?:나오게요|보여 주세요|알려 주세요)[.]\s*"
                   r"((?:밤|저녁|오후)?\s*\d+시)부터\s*((?:다음 날|이튿날)\s*(?:새벽|아침|오전)?\s*\d+시)면\s*(\d+시간)"
                   r"(?:이잖아요|입니다|이에요)[.]\s*(?:날짜|자정)[^.!?]{1,40}[.]?",brief)
    if m:
        return item(f"{m[1].strip()} 시간 계산".strip(),
                    f"시작 시각과 종료 시각을 입력하면 날짜가 바뀌어도 두 시각 사이의 경과 시간을 표시합니다. "
                    f"예를 들어 {m[2]}부터 {m[3]}까지는 {m[4]}으로 계산합니다.")
    # An identifier, not the person presenting it, controls repeat processing.
    m=re.fullmatch(r"(.{1,20}?)[을를]\s*(찍을|읽을|스캔할) 때마다\s*(오늘|당일)\s*(.{1,22}?)[이가]\s*(한 명|한 건|1명|1건)씩 늘어요[.]\s*"
                   r"(?:근데|그런데)?\s*(?:오늘|당일)\s*이미 (?:찍은|스캔한|읽은) (.{1,20}?)(?:면|이면)\s*"
                   r"(?:숫자|수)는 그대로 두고\s*[“'‘\"]([^‘’“”\"']{1,45})[”'’\"]라고 (?:띄워|보여) 주세요[.]?",brief)
    if m and m[1]==m[6]:
        return item(f"{m[4]} 집계 및 중복 확인",f"{object_form(m[1])} 처음 인식하면 당일 {object_form(m[4])} {m[5]} 늘립니다. "
                    f"같은 날 같은 {object_form(m[1])} 다시 인식하면 수를 늘리지 않고 ‘{m[7]}’라고 표시합니다.")
    # An exception to a recurring rule only applies to the occurrence the operator chose.
    m=re.search(r"매주\s*([월화수목금토일]요일)에\s*(?:쉬지만|닫지만)\s*가끔\s*(?:문을\s*)?열어요[.]\s*"
                r"(.{2,14}?[이가])\s*(.{2,16}?)에서\s*\1\s*하루를\s*(?:골라|선택해)\s*(.{1,12}?)(?:으로|로)\s*바꾸면\s*"
                r"(.{1,24}?)에도\s*그날은\s*(?:연다고|열린다고)\s*나와야\s*합니다[.]\s*다른\s*\1은\s*그대로\s*쉬는 날로\s*두고요[.]?$",brief)
    if m:
        return item(f"{m[1]} 휴무 예외 지정",f"매주 {m[1]}은 휴무입니다. {m[2]} {m[3]}에서 특정 {m[1]}을 {m[4]}으로 바꾸면 "
                    f"{m[5]}에도 해당 날짜만 {m[4]}으로 표시합니다. 다른 {m[1]}은 휴무로 유지합니다.")
    # In a result filter the base search is available without activating the filter.
    m=re.fullmatch(r"(.{1,29}?)(?:으로|로)\s+(.{1,22}?)[을를]\s*(?:찾고 싶어요|검색합니다|검색하고 싶어요)[.]\s*"
                   r"(?:찾은|검색한|나온)\s+(.{1,22}?)\s*중(?:에|에서)?\s*(.{1,34}?)만\s*(?:추려|골라|따로)\s*[보볼].{0,26}",brief)
    if m and m[2]==m[3]:
        return (item(f"{m[2]} 검색",f"{m[1]} 기준으로 {m[2]} 검색 결과를 보여 줍니다.")+
                item(f"{m[2]} 검색 결과 필터",f"사용자가 원하면 검색 결과 중 {m[4]}만 추려서 볼 수 있습니다."))
    # Separate the right to preview from general access after approval.
    m=re.fullmatch(r"(.{2,28}?)[은는]\s+(.{2,40}?)만\s*미리\s*볼 수 있(?:고요|고|습니다|어요)[.,]?\s*"
                   r"(.{1,22}?)[이가]\s*승인(?:하고 나서야|해야|하면|한 후에만)\s*(.{1,28}?)(?:한테도|에게도|에게)\s*"
                   r"(?:보여야|보이게|공개해야)\s*(?:해요|합니다|해 주세요)[.]?",brief)
    if m:
        return item(f"{m[1]} 미리보기 및 공개",f"승인 전에는 {m[2]}만 {m[1]} 미리보기를 이용할 수 있습니다. "
                    f"{m[3]} 승인 후에만 {m[4]}에게도 공개합니다.")
    # A single change has to be propagated, including every named destination.
    m=re.fullmatch(r"(.{2,36}?)[을를]\s*(?:한 군데|한 곳|한 화면)(?:에)?서\s*(?:고치면|바꾸면|변경하면|수정하면)\s*"
                   r"(.{2,56}?)(?:에도|도|에)\s*(?:같이|함께|동시에)\s*(?:바뀌|수정되|변경되|반영되)게.{0,24}",brief)
    if m:
        return item(f"{topic(m[1])} 일괄 변경",f"한 곳에서 {m[1]} 값을 수정하면 {m[2]}에도 같은 값이 반영됩니다.")
    # Alternatives are user actions, not strings the user must type.
    m=re.search(r"(?:^|[.]\s+)([^.,]{1,24}?[을를])\s*(누르면|선택하면)\s*([^.,]{2,28}?(?:으로|로)),\s*"
                r"([^.,]{1,24}?[을를])\s*(누르면|선택하면)\s*([^.,]{2,28}?(?:으로|로))\s*"
                r"([가-힣 ]{2,18}?)[이가]\s*(?:됐으면|되었으면|되면|되도록)\s*(?:해요|합니다|좋겠어요|해주세요)[.]?$",brief)
    if m:
        return item(f"선택에 따른 {m[7]}",f"{m[1]} {m[2]} {m[3]}, {m[4]} {m[5]} {m[6]} {m[7]} 기능을 실행합니다.")
    # An input ordering is often the ordering of the new output.
    m=re.fullmatch(r"(.{1,42}?순서대로)\s*(.{1,23}?[을를])\s*(입력하면|적으면|등록하면)\s*(바로\s*|즉시\s*)?"
                   r"(.{1,20}?)[이가]\s*(?:만들어지|생기|생성되)는\s*(?:페이지|화면|사이트|기능).{0,20}",brief)
    if m:
        return item(f"{m[5]} 생성",f"{m[1]} {m[2]} {m[3]} {m[4] or ''}{object_form(m[5])} 생성합니다.")
    return []
