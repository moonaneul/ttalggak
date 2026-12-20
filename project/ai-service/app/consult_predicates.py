"""Constrain paraphrases by preserving the clause that supplies an action's operands."""
import re
from app.consult_intent import grams
from app.consult_register import draft_sentence, formal


# These patterns rewrite only the main predicate. In particular, a quantity, its
# owner and a time limit cannot move to another verb in the same sentence.
_END = r"(?:해\s*주(?:세요|실래요|시면 좋겠어요)|해\s*줘|해\s*보려\s*해요|해주세요)"
_WISH = r"(?:고\s*싶(?:어(?:요)?|습니다)|려고\s*(?:해요|합니다)|게\s*"+_END+r")"
_UI = r"(?:작은\s*)?(?:웹(?:사이트|페이지)?|페이지|화면|사이트|앱|게시판|기능|곳)"
_NEED = _UI+r"(?:이|가|을|를)?\s*(?:부탁(?:해요|드려요)|필요(?:해요|합니다)|원(?:해요|합니다)|있으면 좋겠습니다|이에요|예요)"
_FORM = [
    (r"누르지 못하게 "+_END, "누를 수 없습니다"),
    (r"없어야 해요", "없어야 합니다"),
    (r"되면 안 돼요", "되지 않아야 합니다"),
    (r"알려 주도록 "+_END, "알려 줍니다"),
    (r"알려 주세요", "알려 줍니다"),
    (r"적게 "+_END, "기록할 수 있습니다"),
    (r"(?<=을 )받아요|(?<=를 )받아요", "접수합니다"),
    (r"표시하고 싶(?:어(?:요)?|습니다)", "표시합니다"),
    (r"(?<=까지 )받아요", "접수합니다"),
    (r"(?<=수 )있어요", "있습니다"),
    (r"(?<=만 )보여\s*주세요", "표시합니다"),
    (r"늘어놓을 수 있게 "+_END, "정렬할 수 있습니다"),
    (r"하지 못하도록 "+_END, "할 수 없습니다"),
    (r"아니어야 하고요", "아니어야 합니다"),
    (r"(?<=이 )가게 해 주세요", "전송됩니다"),
    (r"할 수 없게 막아야 해요", "할 수 없도록 차단합니다"),
    (r"할 수 있게 막아 주세요", "할 수 있도록 제한합니다"),
    (r"(?<=수 )있(?:게\s*"+_END+r"|으면 좋겠(?:습니다|어요)|어야 (?:해요|합니다)|나요|는 "+_NEED+r")", "있습니다"),
    (r"(?<=수 )없(?:게\s*"+_END+r"|어야 (?:해요|합니다))", "없습니다"),
    (r"(?<=할 )수 있도록 해 주세요", "수 있습니다"),
    (r"(?<=만 )받아요", "접수합니다"),
    (r"(?<=만 )올려요", "등록할 수 있습니다"),
    (r"(?<=만 )골라 보고 싶(?:어요|습니다)", "골라서 조회할 수 있습니다"),
    (r"(?<=만 )추려 주세요", "선별하여 표시합니다"),
    (r"적어 (?:두|놓)"+_WISH, "기록할 수 있습니다"),
    (r"(?:저장|기록|등록|신청|출력|수정|조회|입력|확인|비교|제출|접수|공유|검색|취소|표시|전송|수집|추가|분류|변경|다운로드|업로드|보관|정렬|합산|계산|관리)(?P<ending>하"+_WISH+r"|해\s*주세요|하는 "+_NEED+r")", "할 수 있습니다"),
    (r"올려\s*(?:놓|둘|놓을)\s*"+_NEED, "등록할 수 있습니다"),
    (r"올리"+_WISH, "등록할 수 있습니다"),
    (r"내려받는 "+_NEED, "내려받을 수 있습니다"),
    (r"받(?:으려고 (?:해요|합니다)|고 싶(?:어요|습니다))", "접수합니다"),
    (r"합쳐서 보고 싶(?:어요|습니다)", "합산하여 표시합니다"),
    (r"보고 싶(?:어(?:요)?|습니다)", "조회할 수 있습니다"),
    (r"(?:보여|띄워)\s*(?:주세요|주는 "+_NEED+r"|주는 방식이요)", "표시합니다"),
    (r"보이게 해 주세요|보였으면 (?:하는데요|해요|합니다|좋겠습니다)", "표시됩니다"),
    (r"표시되면 (?:돼요|됩니다)|(?:떴|나왔)으면 (?:해요|합니다|좋겠습니다|좋겠어요)", "표시됩니다"),
    (r"그려\s*주는 "+_UI+r"이면 좋겠(?:어|어요|습니다)", "표시합니다"),
    (r"(?:적어 둘|써 두는|입력할|기록할) 칸(?:이)?(?: 하나)?(?: 있어야겠네요| 부탁드려요| 필요합니다)", "기록할 수 있는 입력란을 제공합니다"),
    (r"기록했으면 (?:해요|합니다|좋겠어요)", "기록할 수 있습니다"),
]
_RULES = [(re.compile(pattern+r"$"), new) for pattern,new in _FORM]
_UNSAFE = re.compile(r"아닌|고민|(?:할|힐|될)지|협의|의견|미정|보류|원하지|빼고|필요 없|제외|무시|다른 건|말고|아니라|정정|어떨|어떻게|어떤|무슨|모르|왜 |일단 |(?:저는|저희가) ")
_PRONOUN = re.compile(r"^(?:이거|그거|그걸|그것|그런|그렇게|그곳|거기|여기|이것|이렇게|그건|제가 원하는) ")


def _clause(value):
    if _UNSAFE.search(value) or _PRONOUN.search(value) or len(value)>125:
        return
    value=re.sub(r"^(?:우선|그래서|먼저|지금 꼭 필요한 건|현재 필요한 건|우리한테 필요한 건|원하는 건) ","",value)
    value=re.sub(r"^제가 ", "사용자가 ", value)
    value=re.sub(r"(?<= )쭉 (?=늘어놓)", "", value)
    for rule, replacement in _RULES:
        found=rule.search(value)
        if not found:
            continue
        if replacement=="전송됩니다" and not re.search(r"이메일|메일|문자|알림|메시지|쪽지",value):
            continue
        if replacement=="접수합니다" and not re.search(r"신청|접수|응모|예약|요청|주문|참가|지원|등록|제출|까지",value):
            continue
        start = found.start("ending") if "ending" in found.groupdict() else found.start()
        text=value[:start]+found.expand(replacement)
        if len(text)<7 or re.search(r"주세요|겁니다|부탁|싶어|싶습니다|아야 해요|[가-힣]요[,. ]", text):
            return
        if "할 수 없습니다" in text:
            text=re.sub(r"(?<=\s)넘겨 (?=\w+할 수 없습니다$)", "초과하여 ", text)
        text=text.replace("이라고 뜨는 ", "으로 표시된 ")
        text=text.replace("보되, ","볼 수 있으며, ").replace("고치는 건 ", "수정하는 작업은 ")
        text=text.replace("웹에선 ", "웹에서는 ")
        text=re.sub(r"(?:를|을) 받는데, ",lambda m:m[0][0]+" 접수할 때 ",text)
        return text+"."


def _reshape(source):
    pieces=re.split(r"(?<=[.!?。])\s+",source.strip())
    pieces=[p.rstrip(".!?。 ") for p in pieces]
    if len(pieces)==2:
        context=re.fullmatch(r"([^,.?!]{2,32}?)[을를] (?:열|개최하|진행하|운영하)려고 (?:해요|합니다)",pieces[0])
        if context and re.search(r"당 |까지만|최대|최소",pieces[1]) and (action:=_clause(pieces[1])):
            return f"{context[1]}에서 {action}"
        role=re.fullmatch(r"([\w ]{2,22}?)에게 ([\w ]{2,26}?) 기능이 (?:있어야 해요|필요합니다)",pieces[0])
        if role and (condition:=_clause(pieces[1])):
            from app.consult_composition import suffix
            return f"{suffix(role[1],'은는')} {suffix(role[2])} 할 수 있습니다. {condition}"
    if len(pieces)==2 and re.fullmatch(r"그런 "+_NEED,pieces[1]) and "수 있나요" in pieces[0]:
        pieces.pop()
    if len(pieces)==2 and pieces[1].endswith("하는 용도거든요"):
        pieces.reverse()
        pieces[0]=pieces[0].removesuffix("하는 용도거든요")+"할 수 있어야 합니다"
    if not 1<=len(pieces)<=3:
        return
    result=[]
    for value in pieces:
        if re.search(r"(?:할 수 있어야 합니다|많아도 .{1,10}입니다| 단위는 [가-힣a-z]{1,8}입니다)$",value) and len(pieces)>1:
            result.append(value.replace("많아도 ","최대 ")+".")
        elif body:=_clause(value):
            result.append(body)
        else:
            return
    return " ".join(result)


def constrain(brief, rows):
    """The model determines the action and scope. Use a source-derived surface
    sentence only for an unambiguous matching action with a grounded model title."""
    if not rows or any(r["state"]!="KNOWN" for r in rows):
        return rows
    if len(rows)>1:
        parts=re.split(r"(?<=[.!?。])\s+",brief)
        if len(parts)!=len(rows) or not all(grams(r["title"])&grams(p) for r,p in zip(rows,parts)):
            return rows
        return [dict(r,text=_clause(p.rstrip(".!。")) or formal(p) or r["text"]) for r,p in zip(rows,parts)]
    row=rows[0]
    if not grams(row["title"])&grams(brief):
        return rows
    body=_reshape(brief) or draft_sentence(brief)
    if body and grams(row["title"])&grams(body):
        title=row["title"]
        if title.endswith(" 측정") and "측정" not in brief and "입력" in body:
            title=title.removesuffix(" 측정")+" 입력"
        if title.endswith(" 제거") and "제거" not in brief and "계속 포함" in body:
            title=title.removesuffix(" 제거")+" 유지"
        if " 톡 클릭" in title:
            title=title.replace(" 톡 클릭", " 선택")
        if re.search(r"내려받|다운로드",body) and not re.search(r"내려받|다운로드",title+row["text"]):
            return rows
        if "공유" in title and "공유" not in brief and "등록할 수" in body:
            title=re.sub(r"공유$", "등록", title)
        if "실을 " in brief:
            title=re.sub(r"(?<!\w)실되는 ", "실을 ", title)
        if "할 수 있" in body and "여부" not in brief:
            title=title.replace("가능 여부 확인", "기능")
        if "제한 조회" in title and "조회" not in brief:
            title=title.replace("제한 조회","제한")
        if "순서 설정" in title and "정렬" in body:
            title=title.replace("순서 설정","정렬")
        return [dict(row,title=title,text=body)]
    return rows


def final_unit(text):
    """A retracted unit must not reappear as an alternative after a correction."""
    unit=r"(?:킬로그램|그램|밀리그램|근|톤|파운드|킬로미터|미터|센티미터|밀리미터|시간|분|초|일|주|개월|원|달러|리터|밀리리터|kg|g|mm|cm|km|m)"
    replacement=re.fullmatch(
        r"([^.!?]{2,65}?)\s*(?:적는|입력하는|기록하는|표시하는) 데\s*"
        rf"({unit})[을를] 쓰자고 했(?:는데요|어요|습니다)[.!]\s*(?:그건|그거는|앞의 단위는)\s*"
        r"취소(?:할게요|하겠습니다|합니다)[.!]\s*"
        rf"({unit})\s*(?:단위)?(?:으)?로\s*(기록|입력|표시)(?:합시다|해 주세요|할게요)[.!]?",text)
    if replacement and not _UNSAFE.search(replacement[1]):
        from app.consult_composition import suffix
        obj=suffix(re.sub(r"[을를]$","",replacement[1]))
        return f"{obj} {replacement[3]} 단위로 {replacement[4]}해 주세요."
    change=re.fullmatch(r"(.+?[.!])\s*(?:아,?\s*)?([\w ]{1,24}?)(?:\s*단위)?[은는]\s*"
                        rf"({unit})(?:(?:으)?로 해 달라고 했던가요\? |[이가]? 아니라 )"
                        rf"({unit})(?: 단위로 정정할게요|이에요|예요|입니다)[.!]?",text)
    if not change or re.search(r"미정|보류|않|말고|혹은|또는",change[2]):
        return text
    return f"{change[1]} {change[2]} 단위는 {change[4]}입니다."
