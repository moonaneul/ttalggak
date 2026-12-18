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


def constraint(question,answer,*,positive,negative,pending):
    label=question.strip().rstrip("？?").strip()
    response=answer.strip().rstrip("~.。! ").strip()
    compact=re.sub(r"\s+","",response)
    if (len(label)>85 or len(response)>35 or re.search(r"[?？!\n]",label) or AMBIGUOUS.search(label+" "+response)
            or re.search(r"안\s|말까요|않[아는을]|여러|(.+?)인가요.*인가요",label)):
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
        return Reply(name,clause+(m[3]+"합니다." if event else m[3]+"도록 합니다."),"FEATURE")
    # Explicitly choosing again is a replacement rule, not agreement to automatic allocation.
    if event and "자동" in label and re.fullmatch(r"(?:아뇨|아니요|아니오)[,!.]?다시(?:고르게요|선택하게요|선택할게요|고를게요)",compact):
        return Reply("자동 "+m[3]+" 대신 재선택",f"{m[1]} {m[2]} {m[3]}하지 않고 다시 선택하도록 합니다.")
    if negative:
        return Reply(name,action+" 기능은 이번 범위에서 제외합니다.","FEATURE","EXCLUDED")
    return None
