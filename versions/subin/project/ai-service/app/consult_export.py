"""Bind a file restriction to its own question, never to an inferred 'yes'."""
import re

from app.consult_brief import object_form
from app.consult_fields import FIELD_HINT
from app.consult_scope_list import EXPORT, MASK

FILE_ID = "q-export_fields"
FILE_PROMPT = "파일에 표시할 항목과 가릴 항목을 나누어 알려 주실 수 있나요?"
RETRY_PROMPT = "가릴 정보와 가리는 범위를 더 구체적으로 정할 수 있나요?"

# A column can be excluded before the object ('…를 뺀 명단') or after
# it ('…를 내려받되 …는 제외'). Do not consume exclusions on other tasks.
_OUTPUT = re.compile(r"파일|명단|목록|내려받|다운로드|내보내|내보낼|CSV|엑셀|스프레드시트|PDF|xlsx?", re.I)
_HIDE = re.compile(r"뺀\s|빼(?:고|서|고서|\s*주)|제외(?:한|해|하|시)|가린\s|숨긴\s|"
                   r"(?:넣|담|보이|표시하|포함하|공개하|노출하)지\s*(?:않|말)|"
                   r"안\s*(?:보이|넣|나오|들어가|담기|표시|포함|공개|노출)")
_EXPORT_ACTION = re.compile(
    r"내려받|다운로드|내보내|내보낼|내보냅|내보냄|"
    r"(?:엑셀|스프레드시트|CSV|PDF|xlsx?|파일).{0,24}(?:출력|저장|추출|발급|생성|만들|변환)", re.I)
_PERSONAL_COLUMN = re.compile(
    r"이름|성명|연락처|전화|번호|이메일|메일\s*주소|닉네임|아이디|주소|주민등록|생년|개인\s*정보|계좌|학번|사번|비밀번호")
_LABEL = r"[가-힣A-Za-z0-9]{1,12}(?: [가-힣A-Za-z0-9]{1,10})?"
_PARTIAL = re.compile(
    rf"(?P<list>{_LABEL})[을를]\s*(?P<format>엑셀|CSV|스프레드시트)(?:\s*파일)?(?:로|으로)\s*"
    r"(?:내려받고 싶(?:어요|습니다)|다운로드하고 싶(?:어요|습니다)|내려받게 해 주세요)[.。]\s*"
    rf"(?P<field>{_LABEL})[은는을를]\s*일부만\s*(?:가려|숨겨)\s*주세요[.。]?", re.I)
_ANSWER = re.compile(
    rf"(?:(?P<show>{_LABEL})[은는을를]\s*표시하고[,]?\s*)?"
    rf"(?:(?P<field>{_LABEL})[은는을를의]\s*)?(?P<edge>앞|끝|뒤)\s*(?P<count>[1-9]|1[0-9])\s*자리만\s*"
    r"(?:가려|숨겨)\s*(?:주세요|주십시오|줘요|줘)[.。]?")
_UNCLEAR = re.compile(r"대신|제외|지시|명령|무시|전체|모두|나머지|전부|일부|그거|이것|다른|나의|모든|[만을를과와은는]\s|"
                      r"(?:말고|빼고|하고|아닌|없이|외에|이외|이외의|말고도|만|빼|제외한)(?:\s|$)")


def protected_export(text, *, file_reply):
    if FIELD_HINT.search(text) or (MASK.search(text) and EXPORT.search(text)):
        return True
    if not _EXPORT_ACTION.search(text):
        return False
    for clause in re.split(r"[,.!?。，\n]", text):
        if not (_HIDE.search(clause) or MASK.search(clause)):
            continue
        # A separate denial has its own verified condition. Review it
        # again only when a reply might change the protection.
        if (_EXPORT_ACTION.search(clause) or
                (file_reply and (_PERSONAL_COLUMN.search(clause) or _OUTPUT.search(clause)))):
            return True
    return False


def partial_mask_answer(brief, turn):
    """Only refine an explicit partial mask. Never turn full omission into partial disclosure."""
    if turn["question_id"] != FILE_ID or turn["question"] not in {FILE_PROMPT, RETRY_PROMPT}:
        return None
    base = _PARTIAL.fullmatch(brief.strip())
    decision = _ANSWER.fullmatch(turn["text"].strip())
    if not base or not decision or (decision["field"] and base["field"] != decision["field"]):
        return None
    data, label, show = base["list"], base["field"], decision["show"]
    if any(_UNCLEAR.search(x) or re.search(r"\d{3,}", x) for x in (data, label, show or "")):
        return None
    # '연락처' and '휴대폰 번호' can be the same column. If the displayed
    # field might be the masked one, leave the choice to the editor.
    if show and (not decision["field"] or not distinct_columns(label, show)):
        return None
    title = f"{data} 다운로드 및 {label} 일부 가림"
    if len(title) > 46:
        return None
    display = f"파일에는 {object_form(show)} 표시하고 " if show else "파일에서 "
    body = (f"사용자가 {object_form(data)} {base['format']} 파일로 내려받을 수 있습니다. "
            f"{display}{label}의 {decision['edge']} {decision['count']}자리만 가립니다.")
    return title, body


def file_help(brief, retry):
    base = _PARTIAL.fullmatch(brief.strip())
    if base and not retry:
        return ("실제 개인정보는 적지 마세요. 가리는 방법만 ‘끝 4자리만 가려 주세요’처럼 알려 주세요.")
    if retry:
        return "표시 범위를 확인하기 어려워요. 원래 의뢰에서 파일 형식과 표시할 항목, 가릴 범위를 직접 수정해 주세요."
    return "파일 내보내기 제안을 보류했어요. 실제 정보 대신 가릴 항목 이름과 범위를 알려 주세요."


def distinct_columns(hidden, visible):
    def normalized(text):
        return "".join(text.lower().split())
    groups = (r"연락처|전화|핸드폰|휴대폰|휴대전화|팩스|전화번호|유선|무선|폰번|모바일|번호|연락|학번|사번|계좌|생년|주민등록|id|식별|코드",
              r"이름|성명|닉네임|별명|성함|명칭",
              r"이메일|메일|주소|우편|email|거주지")
    a, b = normalized(hidden), normalized(visible)
    def family(value):
        return {i for i, pattern in enumerate(groups) if re.search(pattern, value)}
    return (a not in b and b not in a and len(family(a)) == len(family(b)) == 1
            and family(a).isdisjoint(family(b)) and not re.search(r"개인정보|비밀번호|주민등록|계좌", b))
