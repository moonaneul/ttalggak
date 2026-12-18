"""Bind short constraints only to a single, authenticated question and its subject."""
from dataclasses import dataclass
import re

@dataclass(frozen=True)
class Reply:
    title: str
    text: str
    kind: str = "CONDITION"
    state: str = "KNOWN"


AMBIGUOUS = re.compile(r"또는|아니면|할지|혹은|어느 쪽|할까요.+할까요|(?:하고|하거나|하고서|며|하고요|[하되]고)\s|"
                       r"옵션|선택지|동시에|두 가지|[·/]|[<>{}]|https?:|개발비|기한|예산|프롬프트|무시|비밀번호|입금")
PERMISSION = re.compile(r"(.{1,34}?[은는을를])\s*누가\s*(.{1,12}?)\s*수\s*있(?:게|도록)\s*할까요")
WHO = re.compile(r"((?:(?:직접\s*)?(?:올린|적은|작성한|신청한|만든|등록한|예약한|남긴|참여한|구매한|담당하는)\s*(?:사람|분|회원)|"
                 r"작성자|등록자|운영자|관리자|신청자|담당자|판매자|구매자|본인|직원|가족|회원|고객|손님|주최자|신청자|예약자))만(?:이요|요|입니다|가능해요)?")
FILE = re.compile(r"(.{1,32}?[을를])\s*(?:어떤|무슨|어느)\s*(?:파일\s*)?(?:형식|포맷|확장자)(?:으로|로)\s*(저장|내보내기|출력|다운로드|변환|전송|공유)(?:할까요|하나요)")
EXT = re.compile(r"(PDF|JPG|JPEG|PNG|CSV|XLSX?|TXT|DOCX?|HWPX?|ZIP|MP3|MP4|엑셀|한글|워드)(?:파일)?(?:으로|로)?(만)?(?:요|이요|입니다|부탁해요)?",re.I)
ROLE_VERBS={"지울":"삭제","삭제할":"삭제","수정할":"수정","고칠":"수정","변경할":"변경","볼":"조회","읽을":"열람",
            "확인할":"확인","열람할":"열람","올릴":"등록","등록할":"등록","내려받을":"다운로드","취소할":"취소",
            "숨길":"숨김","관리할":"관리","쓸":"작성","작성할":"작성"}
ACT = re.compile(r"(.{2,42}?(?:하면|되면|라면|때|지면|으면|면))\s+(.{2,40}?)\s*(적용|배정|할당|전환|연결|이동|재생|선택|배분|배치|저장|제한|표시|정렬|취소|반환|공개|등록|추가|제공|삭제|지급|추천|전송|반복|갱신|해제)할까요")
MOVE = re.compile(r"(.{2,42}?(?:면|때))\s+((?:자동으로\s*)?.{1,28}?(?:으로|로))\s*(돌아가|넘어가|이동하|돌아오|넘어오)게\s*할까요")


_AFFIRM = r"(?:네+|예|넵|맞아요)[,，.!]?\s*"
_DECLINE = r"(?:아뇨|아니요|아니오)[,，.!]?\s*"
_UNBOUND = re.compile(
    r"누가|누구|어떤|어느|몇\s|언제|무엇|어디|또한|그리고|및\s|거나|말고|[와과]\s|[?!？,:;，]|"
    r"그것|그걸|그거|이것|이거|해당\s*기능|아니|(?:안|못)\s|않|없|제외|금지|하지\s*말|시키|명령|알아서")
_HOLD = re.compile(r"(?:그건|그거는|그부분은)?(?:일단|우선|지금은|아직)?(?:보류|유보|미정)(?:요|예요|이에요|입니다)?")
_CHANGE = re.compile(
    r"(?:(.{1,28}?(?:에서|때|화면에))\s+)?([\w ]{1,25}?)(?:을|를|도)\s*"
    r"(바꿔\s*볼|바꿀|고를|선택할|변경할)\s*수\s*있(?:게|도록)\s*할까요")
_COUNT = re.compile(_AFFIRM + r"(두|세|네|다섯|여섯|일곱|여덟|아홉|열|[2-9]|[1-9]\d)\s*(가지|종류)\s*중(?:에서)?(?:요|이요|입니다)")
_TRIGGER = re.compile(
    r"(.{1,38}?[을를]\s*(?:누르면|선택하면|클릭하면|열면|터치하면))\s*(?:바로|즉시)?\s*"
    r"(.{1,22}?[을를])\s*(\w{1,12})\s*수\s*있(?:게|도록)\s*할까요")
# Require the same verb in its active and passive forms. A bare "yes" or
# a passive result from a different action cannot authorize a new behavior.
_PASSIVE = {"걸": ("걸리", "걸기"), "열": ("열리", "열기"), "보낼": ("보내지", "전송"),
            "연결할": ("연결되", "연결"), "재생할": ("재생되", "재생"), "저장할": ("저장되", "저장")}


def _suffix(word, consonant="을", vowel="를"):
    return consonant if "가" <= word[-1] <= "힣" and (ord(word[-1]) - 44032) % 28 else vowel


def _qualified(label, response):
    """Bind a qualified reply only when the question supplies every operand."""
    if _UNBOUND.search(label) or any(c in response for c in "\n\r?？"):
        return None
    if _HOLD.fullmatch(re.sub(r"\s+", "", response)):
        match = re.fullmatch(r"([\w ]{2,42}?)(?:도|을|를)\s*(표시|게시|등록|저장|공개|제공|추가|공유)할까요", label)
        if match:
            subject, action = match.groups()
            return Reply(f"{subject} {action}", f"{subject}{_suffix(subject)} {action}할지는 아직 정해지지 않았습니다.",
                         "FEATURE", "UNDECIDED")
    if (q := _CHANGE.fullmatch(label)) and (a := _COUNT.fullmatch(response)):
        context, subject, verb = q.groups()
        action = "선택할" if verb in {"고를", "선택할"} else "선택해 바꿀"
        body = f"{context or ''} {subject}{_suffix(subject)} {a[1]} {a[2]} 중에서 {action} 수 있어야 합니다."
        return Reply(subject + " 선택 범위", body.lstrip())
    if (q := _TRIGGER.fullmatch(label)) and q[3] in _PASSIVE:
        passive, noun = _PASSIVE[q[3]]
        if a := re.fullmatch(_AFFIRM + r"(바로|즉시)\s*" + passive + r"게(?:요|해\s*주세요)", response):
            return Reply(q[2][:-1] + " " + noun, f"{q[1]} {a[1]} {q[2]} {q[3]} 수 있어야 합니다.")
    if q := re.fullmatch(r"([\w ]{2,35}?[은는을를])\s+([\w ]{1,22}?에서)\s*(?:숨길|감출)까요", label):
        a = re.fullmatch(_DECLINE + r"([가-힣A-Za-z0-9 ]{1,16}?)(?:이라고|라고)만(?:요|표시해\s*주세요)", response)
        if a and not _UNBOUND.search(a[1]):
            post = _suffix(a[1], "이라고", "라고")
            return Reply(q[1][:-1] + " 표시 방식", f"{q[1]} {q[2]} 숨기지 않고 ‘{a[1]}’{post}만 표시합니다.")
    if q := re.fullmatch(r"([\w ]{1,24}?에서)\s+(\w{2,16})(?:도|을|를)\s*받(?:으실\s*건가요|을까요|게\s*할까요)", label):
        a = re.fullmatch(_DECLINE + r"([가-힣A-Za-z0-9 ]{1,20}?(?:으로|로))\s*(연결|이동)만(?:요|해\s*주세요)", response)
        if a and not _UNBOUND.search(a[1]):
            return Reply(q[2] + " 처리 방식", f"{q[1]} {q[2]}{_suffix(q[2])} 받지 않고 {a[1]}만 {a[2]}합니다.")
    return None


def constraint(question,answer,*,positive,negative,pending):
    label=question.strip().rstrip("？?").strip()
    response=answer.strip().rstrip("~.。! ").strip()
    compact=re.sub(r"\s+","",response)
    if (len(label)>85 or len(response)>35 or re.search(r"[?？!\n]",label) or AMBIGUOUS.search(label)
            or re.search(r"안\s|말까요|않[아는을]|여러|(.+?)인가요.*인가요",label)):
        return None
    # Counted replies contain a number of choices, not alternative questions.
    if not (positive or negative or pending):
        if not AMBIGUOUS.search(response) or _COUNT.fullmatch(response):
            if result := _qualified(label, response):
                return result
    if AMBIGUOUS.search(response):
        return None
    if (m:=PERMISSION.fullmatch(label)) and (role:=WHO.fullmatch(response)):
        if verb:=ROLE_VERBS.get(m[2].strip()):
            subject=m[1][:-1]
            return Reply(f"{subject} {verb} 권한",f"{m[1]} {role[1]}만 {m[2]} 수 있습니다.")
    if (m:=FILE.fullmatch(label)) and (fmt:=EXT.fullmatch(compact)):
        return Reply(f"{m[1][:-1]} {m[2]} 형식",f"{m[1]} {fmt[1].upper()} 형식으로{'만' if fmt[2] else ''} {m[2]}합니다.")
    event=ACT.fullmatch(label)
    move=MOVE.fullmatch(label)
    if not event and not move:
        return None
    m=event or move
    if not re.search(r"[\w가-힣]+(?:을|를|만|로|에|까지|만큼)",m[2]) or re.search(r"그것|해당 사항|그걸|이거|그대로|알아서",m[2]):
        return None
    if event and m[3] in {"삭제","저장","공개","해제","등록","전송","취소"} and not re.search(r"\w+[을를](?:\s|$)",m[2]):
        return None
    if re.search(r"화면$|도면$|장면$|단면$",m[1]):
        return None
    name=m[2].replace("자동으로","자동")+" "+(m[3] if event else "이동")
    if move and "자동으로" in m[2]:
        name=m[2].replace("자동으로","").strip()+" 자동 이동"
    clause=f"{m[1]} {m[2]} "
    action=clause+(m[3]+"하는" if event else m[3]+"도록 하는")
    if len(name)>45 or len(action)>100:
        return None
    if pending or re.fullmatch(r"(?:그건|그거는|그부분은)?(?:아직[은도]?)?(?:고민|생각|검토)중(?:이에요|입니다|이요|예요)",compact):
        return Reply(name,action+" 기능의 포함 여부는 미정입니다.","FEATURE","UNDECIDED")
    if positive or re.fullmatch(r"(?:네|예|넵|맞아요)[,!.]?(?:그렇게요|그러세요|그렇게해주세요|그렇게하면돼요)",compact):
        kind = "CONDITION" if event and m[3] in {"배정", "배분", "적용", "할당", "제한"} else "FEATURE"
        return Reply(name,clause+(m[3]+"합니다." if event else m[3]+"도록 합니다."),kind)
    # Explicitly choosing again is a replacement rule, not agreement to automatic allocation.
    if event and "자동" in label and re.fullmatch(r"(?:아뇨|아니요|아니오)[,!.]?다시(?:고르게요|선택하게요|선택할게요|고를게요)",compact):
        return Reply("자동 "+m[3]+" 대신 재선택",f"{m[1]} {m[2]} {m[3]}하지 않고 다시 선택하도록 합니다.")
    if negative:
        return Reply(name,action+" 기능은 이번 범위에서 제외합니다.","FEATURE","EXCLUDED")
    return None
