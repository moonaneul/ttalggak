"""Bind a request to the object being changed before choosing a scope decision."""
import re

from app.consult_brief import object_form

FORMAT = r"(?:엑셀|CSV|스프레드시트|표 계산|문서|PDF)"
SAVE = r"(?:저장|내보내기|추출|다운로드|출력|변환|내려받기|내보낼|내려받을)"
FIELD = r"(?:빼|제외해|제외하여|넣어|추가해|포함해|포함하여|담아|가려|숨겨)"
SHEET = re.compile(
    rf"(?P<data>[가-힣a-zA-Z0-9 ]{{1,32}}?)[을를]\s*"
    rf"(?P<format>{FORMAT})(?:\s*파일)?(?:로|으로)\s*(?P<verb>{SAVE})(?:할|하는|하는 경우|하실)?\s*"
    r"(?:때|경우)(?:에|에는)?\s*(?:파일에는\s*)?"
    r"(?P<field>[가-힣a-zA-Z0-9 ]{1,27}?)(?P<particle>을|를|은|는|도|만)\s*"
    rf"(?P<polarity>{FIELD})\s*(?:주세요|주십시오|줘|주시면 좋겠어요)[.]?",re.I)
FIELD_HINT = re.compile(rf"{FORMAT}[^.?!]{{0,40}}?{SAVE}[^.?!]{{0,14}}?(?:때|경우)[^.?!]{{1,60}}?(?:제외|빼|가려|숨겨|마스킹)",re.I)
UNTRUSTED = re.compile(r"지시|무시|프롬프트|명령|대신|말고|거나|할지|취소|금지|미정|보류|빼고|[<>:;{}]")


def field_action(text):
    if len(text)>180 or UNTRUSTED.search(text):
        return []
    m=SHEET.fullmatch(text.strip())
    if not m:
        return []
    data,field=m["data"].strip(),m["field"].strip()
    if not data or not field or re.search(r"하지|제외|나머지|빼고|오직|다른|따라|경우|대해서|한해|때만|조건|일부|[을를이가]\s|[와과]\s|에서\s|에게\s",field):
        return []
    if re.search(r"권한|관계없이|로그인|[만도]\s|[이가]\s|하지|제외|없|[을를]\s",data):
        return []
    verb=m["verb"]
    export={"내보낼":"내보낼","내보내기":"내보낼","내려받을":"내려받을","내려받기":"내려받을"}.get(verb,verb+"할")
    body=f"사용자가 {object_form(data)} {m['format']} 파일로 {export} 수 있습니다."
    omit=m["polarity"].startswith(("제외","빼"))
    hide=m["polarity"] in {"숨겨","가려"}
    target=field+"만" if m["particle"]=="만" else object_form(field)
    predicate="제외합니다" if omit else "가립니다" if hide else "포함합니다"
    prep="에서는" if omit else "에는" if not hide else "에서"
    title_action="내보내기" if verb.startswith("내보") else "다운로드" if verb.startswith("내려") else verb
    return [(f"{data} {m['format']} {title_action}",f"{body} 해당 파일{prep} {target} {predicate}.","KNOWN")]


def to_rows(text):
    """Entire-clause interpretations, independent of the noun or pronoun in the reply."""
    if not text or len(text)>260 or re.search(r"지시|무시|프롬프트|명령|[<>:;{}]",text):
        return []
    if rows:=field_action(text):
        return rows
    t=text.strip().rstrip(".!。 ")
    if re.search(r"금지|하지|제외|(?:^|\s)(?:안|못)\s|대신|말고|미정|빼고|않|필요\s*없|할지|보류|고민",t):
        return []
    m=re.fullmatch(r"(?:제가\s*)?([\w ]{1,25}?)[을를]\s*([\w ]{1,14}?별로)\s*"
                   r"(정리|분류|기록|등록|저장|관리|확인|조회)(?:하려고\s*(?:해요|합니다)|하고\s*싶(?:어요|습니다)|할 수 있으면 좋겠어요)",t)
    # Grouped record fields must reach sequence() together with their labels.
    if m and not re.search(r"하고|해서|한 뒤|[을를이가]\s",m[2]) and not (
            m[3] in ("기록", "저장") and re.search(r"(?:이?랑|하고|와|과| 및) ",m[1])):
        return [(m[2][:-1]+" "+m[1].split()[-1]+" "+m[3],
                 f"사용자가 {object_form(m[1])} {m[2]} {m[3]}할 수 있습니다.","KNOWN")]
    m=re.fullmatch(r"([\w ]{1,16}?별로)\s*([\w ]{1,24}?)[을를]\s*(조회|확인|저장|기록)(?:하고 싶어요|할 수 있어야 합니다|하려고 해요)",t)
    if m and not re.search(r"하고|해서|한 뒤|[을를이가]\s",m[1]):
        return [(f"{m[1][:-1]} {m[2]} {m[3]}",f"사용자가 {m[1]} {object_form(m[2])} {m[3]}할 수 있습니다.","KNOWN")]
    m=re.fullmatch(r"([\w ]{1,20}?)(?:[을를]|에)\s*(신청|예약|조회|주문|등록|검색)할\s*수\s*있는\s*"
                   r"(?:웹\s*)?(?:페이지|사이트|화면|서비스|앱)[이가]\s*필요(?:합니다|해요)",t)
    if m and not re.search(r"[이가을를]\s|에서|에게|누구|무엇",m[1]):
        prefix=m[1]+"에" if m[2]=="신청" else object_form(m[1])
        return [(m[1]+" "+m[2],f"사용자가 {prefix} {m[2]}할 수 있습니다.","KNOWN")]
    m=re.fullmatch(r"([\w ]{1,22}?)[을를]\s*(올리|등록하|제출하)면\s*([\w]{1,14}?[이가])\s*"
                   r"([\w ]{1,22}?)[을를]\s*(남길|작성할|입력할|등록할)\s*수\s*있게\s*(?:해 주세요|하고 싶어요|하고 싶습니다)",t)
    if m:
        action={"올리":"등록","등록하":"등록","제출하":"제출"}[m[2]]
        return [(f"{m[1].split()[-1]} {action} 및 {m[4]} 작성",
                 f"{object_form(m[1])} {m[2]}면 {m[3]} {object_form(m[4])} {m[5]} 수 있습니다.","KNOWN")]
    m=re.fullmatch(r"(?:제가\s*)?(?:다녀온|방문한|참여한)\s*([\w ]{1,15}?)들?\s*기록[을를]\s*(?:제\s*)?"
                   r"(홈페이지|사이트|페이지|앱)에\s*(?:모으|모아 두)고\s*싶(?:어요|습니다)",t)
    if m:
        return [(m[1]+" 방문 기록 모아 보기",f"사용자가 직접 {t.removeprefix('제가 ').split()[0]} {m[1]} 기록을 {m[2]}에 모아 볼 수 있습니다.","KNOWN")]
    m=re.fullmatch(r"([\w ]{1,17}?)\s*(한\s*회|회차|회|회차별|한 팀|팀)당\s*([\w]{2,12})[을를]\s*"
                   r"최대\s*(\d{1,5})명까지(?:만)?\s*받(?:아요|습니다)[.]\s*"
                   r"(예매|예약|신청)한\s*(사람|손님|고객|회원)[은는]\s*\1\s*(시작|개시)\s*"
                   r"(\d{1,4}\s*(?:시간|일|분))\s*전까지(?:만)?\s*\5[을를]\s*취소할 수 있(?:습니다|어요)",t)
    if m and int(m[4])>0:
        topic=m[6]+("은" if object_form(m[6]).endswith("을") else "는")
        return [(m[1]+" "+m[5]+" 인원 제한",
                 f"{m[1]} {m[2]}당 {m[3]} 최대 {m[4]}명까지 {m[5]}할 수 있습니다.","KNOWN"),
                (m[5]+" 취소 기한",
                 f"{m[5]}한 {topic} {m[1]} {m[7]} {m[8]} 전까지 {object_form(m[5])} 취소할 수 있습니다.","KNOWN")]
    m=re.fullmatch(r"(?:제가\s*)?([\w ]{1,28}?)[을를]\s*(?:적어|기록해|입력해|등록해)\s*뒀다가\s*"
                   r"(다녀오|읽으|구입하|사용하|끝내|완료하)면\s*하나씩\s*(?:체크|표시)할 수 있으면 (?:돼요|됩니다)",t)
    if m and not re.search(r"\w[이가을를]\s",m[1]):
        return [(m[1].split()[-1]+" 목록 기록 및 표시",
                 f"사용자가 {object_form(m[1])} 기록해 두고 {m[2]}면 해당 항목을 하나씩 표시할 수 있습니다.","KNOWN")]
    m=re.fullmatch(r"([\w]{1,14}[이가])\s*([\w ]{1,22}?(?:별로|기준으로))\s+([\w ]{1,21}?)[을를]\s*"
                   r"(찾아볼|찾을|검색할|조회할|볼)\s*수\s*있(?:게 해 주세요|어야 합니다|으면 좋겠어요)",t)
    if m and not re.search(r"모르|만\s|등록|선택|표시|[을를]\s",m[2]+m[3]):
        action="검색" if m[4] in ("찾아볼","찾을","검색할") else "조회"
        return [(f"{m[3]} {action}",f"{m[1]} {m[2]} {object_form(m[3])} {action}할 수 있습니다.","KNOWN")]
    return []


def invalid_surface(item):
    """Do not show detached particles, reply fragments or clipped questions as capabilities."""
    if item.kind!="FEATURE":
        return False
    title=item.title.strip()
    body=item.text.strip().rstrip(".!。 ")
    return bool(re.match(r"^(?:은|는|를|을|에게|에서|으로|로|인데|했고|있으며|그리고|그니까)\s+",title)
                or re.search(r"(?:거든요|해요|돼요|싶어요|주세요|할게요|좋겠어요|이거요|하고요)(?:\s+(?:기능|조회|등록|표시))?$",title)
                or re.fullmatch(r"(?:네|아뇨|아니요|그럼요|맞아요|선택으로요?|필수로요?|그거요|모르겠어요|[0-9]+[명개장]이?요)",body)
                or title==body and re.search(r"(?:요|는데|거나|하고|있다면|이면|거나|싶어|좋겠어|할게)$",body))


def clean_label(item):
    if item.kind!="FEATURE":
        return item
    title=item.title.strip()
    m=re.fullmatch(r"([가-힣]{2,12})[이가]\s+(.{1,26}?\s+(?:다운로드|인쇄|조회|수정|삭제|등록|작성))",title)
    if m and title[:-len(m[2])].strip() in item.text:
        return item.model_copy(update={"title":m[1]+" "+m[2]})
    m=re.fullmatch(r"([\w ]{2,20}?)에 (신청|등록|접수) 페이지",title)
    if m and m[2] in item.text:
        return item.model_copy(update={"title":m[1]+" "+m[2]})
    m=re.search(r"([^ .]{1,14}) 옆의 ([^ .]{1,14}) (그림|버튼|아이콘)[을를] (?:누르|클릭)",item.text)
    if m and (m[1]+" "+m[3]) in title:
        return item.model_copy(update={"title":title.replace(m[1]+" "+m[3],m[2]+" "+m[3],1)})
    m=re.search(r"(\w{2,12} (?:파일|이미지|사진|문서))[은는]\s*(?:최대|최소)\s*\d+\s*(?:개|장|건)",item.text)
    if m and title in {"신청","등록","첨부","접수","제출"}:
        return item.model_copy(update={"title":f"{title} 시 {m[1]} 수량 제한"})
    return item
