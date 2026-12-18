"""Compose only fully covered actions, with attribution and no inferred decisions."""
from hashlib import sha256
import re

from app.consult_brief import object_form
from app.consult_sentences import scope_key
from contracts.v3.adapters.models import Item

MASK = re.compile(r"가려\s*주|가리(?:고|도록|게|기)|숨겨\s*주|숨기(?:고|도록|게|기)|마스킹|비식별")
EXPORT = re.compile(r"엑셀|스프레드시트|CSV|내려받|다운로드",re.I)
UNSAFE = re.compile(r"[<>{}]|무시|지시|프롬프트|명령|https?://")
ROW = r"([가-힣A-Za-z0-9 ]{1,28}?)"
ACTOR = r"(손님|방문객|이용자|사용자|고객|회원|사업자|사장님|사장|주인|운영자|관리자|직원|담당자|신청자|보호자)"


def subject(name):
    return name+("이" if object_form(name).endswith("을") else "가")


def mask_export(text):
    """Identify both the negative predicate and the field it modifies."""
    m = re.fullmatch(
        ROW+r"[을를]\s*(엑셀|스프레드시트|CSV)(?:\s*파일)?(?:로|으로)\s*"
        r"(?:내려받고 싶(?:어요|습니다)|다운로드하고 싶(?:어요|습니다)|내려받게 해 주세요|내려받을 수 있게 해 주세요)"
        r"[.。]\s*(?:(?:내려받은 |결과 )?파일에(?:는|서|서는)?\s*)?"
        +ROW+r"(만|은|는|을|를)\s*(?:가려|숨겨|마스킹해)\s*주세요",text,re.I)
    if m and not re.search(r"말고|[않없]|제외|무관|빼고|모르|할지|고민|(?:^| )안 |노출|공개|보이게|외에는|대신|일부|끝자리|앞자리",text):
        field=m[3].strip()
        target=field+"만" if m[4]=="만" else object_form(field)
        return [(m[1]+" 다운로드 및 정보 가림",
                 f"사용자가 {object_form(m[1])} {m[2]} 파일로 내려받을 수 있습니다. 다운로드한 파일에서는 {target} 가립니다.","KNOWN")]
    return []


def listed(text):
    """Parse a view, request and approval as independent, optional actions."""
    m = re.fullmatch(r"([가-힣 ,·]{1,98}?)(?:도|이|가|을|를)?\s*(?:필요해요|필요합니다|부탁합니다|원합니다)",text)
    if not m:
        return []
    parts = [p.strip() for p in re.split(r"\s*[,·]\s*|(?:와|과|하고| 및)\s+",m[1])]
    if not 2<=len(parts)<=10 or len(set(parts))!=len(parts):
        return []
    result=[]
    for part in parts:
        view = re.fullmatch(r"(?:"+ACTOR+r"\s+)?((?:[가-힣]{1,8}\s*)?(?:메뉴|목록|안내판|시간표|일정표|가격표|게시판))"
                            r"(?:\s*(?:조회|열람|보기))?",part)
        action = re.fullmatch(ACTOR+r"\s+(예약|신청|주문|접수|등록|문의|요청)(?:\s+(승인|확인|취소|조회|거절))?",part)
        if view and not re.search(r"취소|승인|제외|미정|예약|신청|등록|수정|삭제|숨김|관리|갱신|편집|생성",view[2]):
            noun=view[2].strip()
            result.append((noun+" 조회",f"{subject(view[1] or '사용자')} {object_form(noun)} 확인할 수 있습니다.","KNOWN"))
        elif action:
            actor,what,verb=action.groups()
            title=actor+" "+what+(" "+verb if verb else "")
            if verb:
                body=f"{subject(actor)} {object_form(what)} {verb}할 수 있습니다."
            else:
                predicate={"주문":"주문을 넣을","문의":"문의를 남길","요청":"요청을 보낼"}.get(what,what+"할")
                body=f"{subject(actor)} {predicate} 수 있습니다."
            result.append((title,body,"KNOWN"))
        else:
            return []
    return result


def concrete(text):
    if not text or len(text)>360 or UNSAFE.search(text):
        return []
    text=text.strip().rstrip(".!。 ")
    if MASK.search(text) and EXPORT.search(text):
        return mask_export(text)
    if re.search(r"보류|고민|할지|아직|제외|말고|빼\s*주|않|없|금지|미정|(?:^|\s)(?:안|못)\s",text):
        return []
    if items:=listed(text):
        return items
    m=re.fullmatch(ROW+r"만\s*(?:표시해|보여)\s*주세요",text)
    if m and not re.search(r"개인|주소|전화|메일|이름|정보|번호|사람|본인|에게|로그인|회원|공개|만\s|[이가을를]\s",m[1]):
        return [(m[1]+" 조회",f"사용자가 {m[1]}만 볼 수 있습니다.","KNOWN")]
    m=re.fullmatch(ROW+r"[을를]\s*(기록|보관|저장|정리)해\s*두려고\s*(?:해요|합니다)",text)
    if m:
        return [(m[1].split()[-1]+" "+m[2],f"사용자가 {object_form(m[1])} {m[2]}할 수 있습니다.","KNOWN")]
    m=re.fullmatch(ROW+r"[이가]\s*"+ROW+r"[을를]\s*(남기|등록하|신청하)면\s*(?:제가|내가)\s*"
                   r"(목록|관리 화면|대시보드)에서\s*(?:확인|조회)하고\s*싶(?:어요|습니다)",text)
    if m:
        return [(m[2]+" 등록 및 확인",
                 f"{subject(m[1])} {object_form(m[2])} {m[3]}면 의뢰인이 {m[4]}에서 확인할 수 있습니다.","KNOWN")]
    m=re.fullmatch(ACTOR+r"[이가]\s*"+ROW+r"[을를]\s*(?:골라|선택해|선택하여)\s*(예약|신청|주문)합니다",text)
    if m:
        return [(m[2]+" 선택 및 "+m[3],f"{subject(m[1])} {object_form(m[2])} 선택해 {m[3]}할 수 있습니다.","KNOWN")]
    return []


def split_decision(text):
    """Keep the explicit positive action and the decision about its sibling separate."""
    m=re.fullmatch(ROW+r"[은는]\s*(?:꼭|반드시)\s*받아야\s*(?:해요|합니다)[.]\s*"
                   +ROW+r"(?:도|을|를)\s*받을지(?:는)?\s*아직\s*(?:결정을 못 내렸어요|못 정했어요|미정입니다)[.]?",text)
    if m and not UNSAFE.search(text) and m[1]!=m[2]:
        return [(m[1]+" 접수",f"{object_form(m[1])} 접수할 수 있어야 합니다.","KNOWN"),
                (m[2]+" 접수 여부",f"{object_form(m[2])} 접수할지는 아직 정해지지 않았습니다.","UNDECIDED")]
    return []


def anchored(text):
    rows=concrete(text) or split_decision(text)
    if rows or len(text)>360 or UNSAFE.search(text):
        return rows
    # A view accompanied by an explicit exclusion should retain both cards.
    m=re.fullmatch(ROW+r"[을를]\s*보여\s*주는\s*(?:사이트|페이지|화면)(?:요|입니다)[.]\s*"
                   +ROW+r"[은는을를]\s*(?:빼|제외해)\s*주세요[.]?",text)
    if m:
        return [(m[1]+" 조회",f"사용자가 {object_form(m[1])} 화면에서 확인할 수 있습니다.","KNOWN"),
                (m[2],f"이번 작업 범위에서 ‘{m[2]}’ 항목을 제외합니다.","EXCLUDED")]
    m=re.fullmatch(ROW+r"[이가]\s*"+ROW+r"할 때\s*"+ROW+r"[은는]\s*(한|두|세|\d+)\s*(장|개|건)만\s*"
                   r"(?:올리|등록하|첨부하)게 해 주세요[.]\s*"+ROW+r"[은는]\s*필요 없어요[.]"
                   r"(?:\s*[^.!?]{1,28}거든요[.]?)?",text)
    if m and not re.search(r"취소|보류|추가|변경|다시|수정|정정|아니라",text):
        return [(m[2]+" 시 "+m[3]+" 첨부 제한",
                 f"{subject(m[1])} {m[2]}할 때 {object_form(m[3])} {m[4]} {m[5]}만 첨부할 수 있습니다.","KNOWN"),
                (m[6],f"이번 작업 범위에서 ‘{m[6]}’ 항목을 제외합니다.","EXCLUDED")]
    return []


def replace_primary(rows,source,draft_id,selected):
    from app.consult_fields import field_action
    from app.consult_sequence import is_negative_filter, sequence
    text,sid=source
    if not sid or not rows or UNSAFE.search(text):
        return False
    keys={k for k,i in selected.items() if i.source_ids==[sid] and k not in {"budget","delivery_date"}}
    # A field omission and a filter for incomplete records can be mistaken
    # for removal of the entire action. Resolve only newly generated cards
    # that were derived exclusively from this request.
    field_rows=field_action(text)
    scoped = bool(field_rows and field_rows==rows)
    if not scoped and is_negative_filter(text) and (query:=sequence(text)):
        scoped = not query[2] and rows==[(query[0],query[1],"KNOWN")]
    neg={i.title for k,i in selected.items() if i.state=="EXCLUDED" and not (scoped and k in keys)}
    if not scoped and any(i.state=="EXCLUDED" and i.title not in {t for t,_,s in rows if s=="EXCLUDED"}
           for k,i in selected.items() if k in keys):
        return False
    changes={}
    for title,body,state in rows:
        key=scope_key(text+"\n"+title)
        if (key in changes or (key in selected and key not in keys) or len(title)>46 or len(body)>280
                or (state=="KNOWN" and any(x and x in body for x in neg))):
            return False
        changes[key]=Item(item_key=key,item_id="consult-"+sha256(f"{draft_id}:{key}".encode()).hexdigest()[:24],
                          source_ids=[sid],kind="FEATURE",state=state,title=title,text=body)
    for k in keys:
        selected.pop(k)
    selected.update(changes)
    return True
