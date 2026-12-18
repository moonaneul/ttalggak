"""High-confidence predicates for 1-2 actions. No identities, evaluation keys or project titles."""
import re

# Only operate on complete statements. Access grants, exceptions, mixed decisions
# and operational parameters cannot be recovered from a positive fragment.
BLOCK = re.compile(r"[<>{}\[\]?？;]|https?:|시스템\s*(?:지시|명령)|프롬프트|무시|비밀번호|"
                   r"제외|보류|미정|아니|정정|필요\s*없|금지|거부|(?:^|\s)(?:안|못)\s|않|말고|빼고|"
                   r"마감|예산|승인|유료|무료|취소|주문서|허용|불가|로그인|관리자|제한|전용|반드시")
ONLY = re.compile(r"(?<!하)지만|때만|후에만|동안만|전까지|이후에|만\s*가능|또는|아니면|혹은|하거나")
MEDIA = r"(?:페이지|웹사이트|홈페이지|사이트|화면|앱|서비스|목록|게시판)"
WRITE_END = r"(?:려고\s*(?:해요|합니다)|고\s*싶(?:어요|습니다)|게\s*해\s*주세요)"


def suffix(noun, pair="을를"):
    return noun+pair[0 if "가"<=noun[-1]<="힣" and (ord(noun[-1])-44032)%28 else 1]


def subject_noun(phrase):
    if len(phrase)>2 and phrase[-1] in "이가" and suffix(phrase[:-1],"이가")==phrase:
        return phrase[:-1]
    return phrase


def row(title, body):
    if not 3<=len(title)<=46 or not 8<=len(body)<=230 or not body.endswith("니다."):
        return []
    if re.search(r"^(?:제가|저희가|그러면|근데|그래도|이거|그거|거기|일단|그때)\s",title):
        return []
    return [dict(title=title,text=body)]


def nominal(text):
    return " ".join(re.sub(r"^(?:제|제가|저희가|저희|우리|그냥|먼저|일단)\s+","",text.strip()).split()[-3:])


def action(text):
    if len(text)>190 or BLOCK.search(text) or ONLY.search(text):
        return []
    text=text.strip().rstrip(".。! ")
    # Location and object can occur in either order. Keep one visible purpose.
    m=re.fullmatch(rf"([^.!?]{{1,32}}?(?:에|옆에|아래에|밑에|위에))\s*([\w ]{{2,32}}?)[을를]\s*"
                   rf"(올리|달|붙이|추가하|표시하|넣으){WRITE_END}",text)
    if m and not re.search(r"때문에|전에|후에|위해|경우|(?:면|때)\s",m[1]):
        name=nominal(m[2])
        op="연결" if name.endswith("링크") else "표시" if m[3]=="표시하" or name.endswith(("번호","주소","안내","정보")) else "등록"
        if op=="연결":
            return row(name+" 추가",f"{m[1]} {suffix(m[2])} 추가합니다.")
        return row(name+" "+op,f"{m[1]} {suffix(m[2])} {op}합니다.")
    m=re.fullmatch(rf"([^.!?]{{2,45}}?)[을를]\s*(?:제\s*)?({MEDIA})에\s*(모아 두|모으|정리하|나열하){WRITE_END}",text)
    if m:
        return row(nominal(m[1]).split()[-1]+" 목록 구성",f"{m[2]}에 {suffix(m[1])} 목록으로 정리합니다.")
    # Inputs and previews must remain bound, including what the user can see.
    m=re.fullmatch(r"([^.!?]{2,53}?)[을를]\s*(?:쓰면|적으면|입력하면|넣으면)\s*"
                   r"([^.!?]{1,20}?)[을를]\s*미리\s*(?:볼|확인할)\s*수\s*"
                   r"(?:있게\s*해\s*주세요|있으면\s*좋겠어요|있어야\s*해요)",text)
    if m:
        return row(nominal(m[1]).split()[-1]+" 입력과 "+m[2]+" 미리 보기",
                   f"{suffix(m[1])} 입력하면 {suffix(m[2])} 미리 볼 수 있어야 합니다.")
    m=re.fullmatch(r"([^.!?]{2,38}?)마다\s*([\w ]{1,20}?)(?:랑|이랑|하고|와|과)\s*([\w ]{1,18}?)[을를]\s*"
                   r"(?:같이|함께)\s*(?:남기|저장하|적|기록하)고\s*싶(?:어요|습니다)",text)
    if m:
        return row(f"{m[2]} 및 {m[3]} 기록",f"{m[1]}마다 {suffix(m[2],'과와')} {suffix(m[3])} 함께 기록합니다.")
    m=re.fullmatch(rf"([^.!?]{{1,32}}?{MEDIA})에\s*([\w ]{{1,18}}?)마다\s*"
                   r"([\w ]{1,18}?)[을를]\s*(여러\s*(?:개|장|건)|여러\s*번)\s*(올릴|등록할|저장할)\s*수\s*"
                   r"있(?:었)?으면\s*(?:좋겠어요|합니다)",text)
    if m:
        return row(f"{m[2]}별 {m[3]} 등록",f"{m[1]}에 {m[2]}마다 {suffix(m[3])} {m[4]} {m[5]} 수 있어야 합니다.")
    m=re.fullmatch(r"([\w ]{2,30}?)[은는]\s*(?:누구나|누구든지)\s*(읽|보|확인하|조회하)게\s*"
                   r"(?:할 건데요|하고 싶어요|해 주세요)",text)
    if m:
        return row(f"{m[1]} 공개",f"누구나 {suffix(m[1])} 조회할 수 있어야 합니다.")
    return []


def operational(text):
    """Distinguish a product calculation from project cost and a ratio from a cap."""
    if len(text)>250 or BLOCK.search(text) or ONLY.search(text):
        return []
    clean=text.strip().rstrip(".。! ")
    m=re.fullmatch(r"(?:[\w ]{1,20}?에\s+)?([\w ]{2,18}?)\s*계산[을를]\s*(?:넣고 싶어요|추가해 주세요|원해요)[.]\s*"
                   r"([\w ]{1,16}?)[을를]\s*([가-힣A-Za-z]{1,10})(?:으)?로\s*(?:넣으면|입력하면|적으면)\s*"
                   r"기본(?:료|요금)?\s*([\d, ]+(?:만|천|백)?\s*원)에\s*"
                   r"(\d+\s*\3)당\s*([\d,일이삼사오육칠팔구십백천만 ]{1,16}원)씩\s*(?:더해|더해서)\s*(?:보여|표시해)\s*주세요",clean)
    if m and re.search(r"\d",m[4]):
        return row(f"{m[1]} 계산",f"{suffix(m[2])} {m[3]} 단위로 입력하면 기본 {m[4]}에 "
                   f"{m[5]}당 {m[6]}씩 더해 {suffix(m[1])} 표시합니다.")
    m=re.fullmatch(r"([^.!?]{1,26}?에)\s*(\d+\s*[가-힣]{1,5})\s*기준으로\s*"
                   r"([\w ]{1,18}?)[을를]\s*(?:적어 두고|입력하고|저장하고|기록하고)\s*"
                   r"([\w ]{1,24}?)[을를]\s*(?:바꾸면|변경하면)\s*\3도\s*(?:그\s*)?비율(?:에 맞게|로)\s*"
                   r"(?:바뀌게|조정되게)\s*해\s*주세요",clean)
    if m:
        return row(m[3]+" 비례 조정",f"{m[1]} {m[2]} 기준으로 {suffix(m[3])} 기록합니다. "
                   f"{suffix(m[4])} 변경하면 변경 비율에 맞춰 {suffix(m[3])} 조정합니다.")
    return []


def qualify(item, source):
    """Return a card only for the exact quoted statement of an unconfirmed draft."""
    if not item.text or item.text not in source or not item.item_key.startswith("scope_"):
        return item
    if item.state=="KNOWN" and item.kind=="FEATURE" and (rows:=action(item.text)):
        return item.model_copy(update=rows[0])
    if item.state!="UNDECIDED" or re.search(r"(?:^|\s)안\s|않|무시|말고|제외|<|>",item.text):
        return item
    if match:=re.fullmatch(r"(?:거기에|여기에|그 아래에)\s*([\w ]{1,24}?)까지\s*(?:써 놓을지|적을지|표시할지|보여 줄지)(?:는|도)?\s*"
                           r"(?:아직\s*)?(?:못 정했어요|고민 중이에요|미정입니다)[.]?",item.text):
        return item.model_copy(update={"title":match[1]+" 표시","text":f"{suffix(match[1])} 함께 표시할지는 아직 정해지지 않았습니다."})
    parts=re.fullmatch(r"([^.!?]{2,56}?)할지(?:는|도)?\s*(?:아직|좀 더|나중에)?\s*(?:고민 중|못 정했|생각해 볼|미정)[^.!?]{0,8}[.!]?",item.text)
    if not parts:
        return item
    choice=parts[1].strip()
    if m:=re.fullmatch(r"([\w ]{1,14}?)(?:으)?로도\s*(?:볼|확인할)\s*수\s*있게",choice):
        title=m[1]+" 보기"
    elif m:=re.fullmatch(r"([\w ]{1,28}?)[을를]\s*(?:제가|저희가)?\s*직접\s*(?:고르게|선택하게)",choice):
        title=m[1]+" 직접 선택"
    else:
        return item
    return item.model_copy(update={"title":title,"text":f"‘{title}’ 기능을 포함할지는 아직 정해지지 않았습니다."})


# In a narrative of a current problem followed by an observable event,
# keep the event as the trigger, not the historical problem.
BACKGROUND = re.compile(r"자꾸|어려워|모르고|몰라요|겹쳐|불편|힘들|헷갈|잖아요|하거든요|하시거든요")


def triggered(brief):
    if len(brief)>320 or BLOCK.search(brief) or ONLY.search(brief):
        return []
    parts=re.split(r"(?<=[.!。])\s+",brief.strip())
    if not 1<=len(parts)<=3 or (len(parts)>1 and not BACKGROUND.search(" ".join(parts[:-1]))):
        return []
    if any(re.search(r"필수|원해|좋겠|주세요|싶어|해야|저장|기록|표시해|신청해",s) for s in parts[:-1]):
        return []
    clause=parts[-1].rstrip("!。. ")
    m=re.fullmatch(r"(?:제가|저희가|담당자가)\s*([^.!?]{2,28}?)\s*(끝났|완료됐|도착했|준비됐|처리됐|시작됐)다고\s*"
                   r"(?:체크하면|표시하면|누르면)\s*([^.!?]{1,22}?[이가])\s*([^.!?]{1,16}?에서)\s*(바로|즉시)?\s*"
                   r"확인(?:하실|할)\s*수\s*있(?:었)?으면\s*(?:좋겠어요|해요)",clause)
    if m:
        subject=subject_noun(m[1])
        return row(f"{subject} 상태 표시 및 확인",
                   f"담당자가 {suffix(subject,'이가')} {m[2]}다고 표시하면 {m[3]} {m[4]} 그 상태를 {m[5]+' ' if m[5] else ''}확인할 수 있습니다.")
    m=re.fullmatch(r"(.{2,42}?)\s*(?:하나\s*)?(들어올|등록될|추가될|도착할|접수될|변경될)\s*때마다\s*"
                   r"(.{2,26}?에서)\s*([\w ]{1,12}?)\s*(한|두|세|\d+)\s*번(?:씩)?만\s*"
                   r"(?:울렸으면|울리면|났으면)\s*(?:좋겠어요|해요)",clause)
    if m:
        subject=subject_noun(re.sub(r"\s*하나$","",m[1]))
        return row(f"{nominal(subject)} 발생 시 소리 재생",
                   f"{suffix(subject,'이가')} {m[2]} 때마다 {m[3]} ‘{m[4]}’ 소리를 {m[5]} 번만 재생합니다.")
    m=re.fullmatch(r"(?:제가|저희가|직원이)\s*([\w ]{1,26}?)[을를]?\s+(?:톡\s*)?누르면\s*(거기도|그쪽에도|거기에도)\s*"
                   r"([\w ]{2,18}?)(?:으로|로)\s*보이면\s*(?:좋겠어요|해요)",clause)
    if m and len(parts)>1:
        other=re.search(r"(?:^|\s)(\w+(?:는|한|인)\s*(?:쪽|사람|직원|화면))[은는]\s",parts[-2])
        if other:
            target=m[1].removesuffix(" 번호")
            return row(f"{target} 상태 표시",f"{suffix(m[1])} 누르면 {other[1]}에도 해당 {target} 상태가 "
                       f"‘{m[3]}’로 표시됩니다.")
    return []
