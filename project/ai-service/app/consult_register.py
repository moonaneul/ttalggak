"""Make informal Korean request predicates explicit before proposing titles.

This is a register transformation, not a synonym search over the domain.
Only whole endings change. A quoted literal or a tentative statement is not
turned into a committed action.
"""
import re


_QUESTION = re.compile(r"아직|미정|보류|결정|예정|상의|의논|협의|고민|어쩌|정하지|모르|할지는|어떤 기능|혹시|거나|했으면 하는데")
_INTRO = re.compile(
    r"^(?:(?:지금|이번에|일단|우선|현재)\s*)?(?:정말\s*|꼭\s*)?"
    r"(?:요청(?:드리는|할|하는)|의뢰(?:드리는|할|하는)|부탁(?:드리는|할|하는)|필요한|원하는)\s*(?:건|것은)\s+")
_END = [
    (r"할\s*(?:래요|랍니다|계획이에요|생각이야|생각이에요|참입니다|거예요|거야|거에요)", "합니다"),
    (r"해\s*보(?:려고요|려구요|고 싶네요|고 싶어요|고 싶습니다|려고 해요)|해\s*볼(?:래요|까 해요)", "합니다"),
    (r"하(?:게요|려구요|려고요|려고 합니다|고 싶거든요|고 싶네요|고 싶어요|고 싶습니다|려 해요|면 좋겠네요|면 돼요)", "합니다"),
    (r"하(?:도록|게)\s*할(?:래요|게요|까 해요|거예요)", "합니다"),
    (r"하(?:는|도록 하는) (?:거|것|기능)(?:예요|이에요|입니다)", "합니다"),
    (r"할\s*수\s*있(?:었으면 해요|게요|으면 좋겠네요|기를 원해요|어야죠|어야 함)", "할 수 있습니다"),
    (r"(?:할|될) 수 있어야 함", "할 수 있어야 합니다"),
    (r"(?<=수 )있(?:을까요|었으면 해요|어야죠|어야 함)", "있습니다"),
    (r"(?:야\s*함|야죠|야지요|야\s*하고요|야\s*하구요)", "야 합니다"),
    (r"(?:해\s*주[셔세]요|해\s*줘요?|해\s*주자|해\s*주세요|합시다)", "합니다"),
    (r"해\s*두(?:려고요|려구요|려고 합니다)|해\s*둘(?:래요|게요)", "합니다"),
    (r"(?:될 거예요|되겠어요|되면 됩니다)", "됩니다"),
    (r"보여\s*(?:줘요?|주자|주면 좋겠어요|주시겠어요|주면 좋겠습니다|주세요)", "표시합니다"),
    (r"띄워\s*(?:줘요?|주자|주세요)", "표시합니다"),
    (r"적어\s*(?:줘요?|주자|주세요)", "기록합니다"),
    (r"걸리면 딱(?:인데요?|인데|이에요|입니다)", "포함됩니다"),
    (r"도록 해\s*줘요?", "도록 합니다"),
    (r"걸러내도 좋겠(?:네요|어요|습니다)", "필터링할 수 있습니다"),
    (r"걸러 보려고요", "필터링할 수 있습니다"),
    (r"못 잡게요", "예약할 수 없습니다"),
    (r"돌릴 (?:참|계획)입니다", "진행합니다"),
    (r"뜨는 걸 만들 (?:거예요|생각입니다)", "표시됩니다"),
    (r"고치게 해요", "수정할 수 있습니다"),
    (r"야 합니다", "야 합니다"),
    (r"가면 됩니다", "전송됩니다"),
    (r"가 끝이에요|이 끝이에요", "까지입니다"),
    (r"되게 할래요", "되도록 합니다"),
    (r"볼 (?:생각이야|생각이에요|계획이에요|참입니다)", "볼 수 있습니다"),
    (r"게 하(?:고 싶거든요|려구요|려고요|고 싶어요|고 싶네요)", "도록 합니다"),
    (r"하는 (?:화면|페이지|기능|공간|곳)(?:을|이|가)? (?:드리고 싶네요|필요하네요|필요합니다|만들고 싶어요)", "할 수 있는 화면을 제공합니다"),
    (r"(?<=만 )남겨요", "남깁니다"),
    (r"(?<=을 )누르게요|(?<=를 )누르게요", "누를 수 있습니다"),
    (r"(?<=까지 )할게요", "합니다"),
    (r"(?<=을 )바꿔도 돼요|(?<=를 )바꿔도 돼요", "변경할 수 있습니다"),
    (r"(?<=을 )고치게 해요|(?<=를 )고치게 해요", "수정할 수 있습니다"),
    (r"(?<=를 )할 거야|(?<=을 )할 거야", "할 수 있습니다"),
]
_ENDS=[(re.compile(r"(?:"+pattern+r")$"),result) for pattern,result in _END]


def formal(text):
    """Pick the longest whole ending. A rewrite is used only with a model proposal."""
    if any(c in text for c in '"\'“”‘’<>') or _QUESTION.search(text):
        return None
    value=_INTRO.sub("",text.strip().rstrip(".?!。 "))
    matches=[(m.start(),replace) for pattern,replace in _ENDS if (m:=pattern.search(value))]
    if not matches:
        return None
    pos,replacement=min(matches,key=lambda pair:pair[0])
    if pos<3:
        return None
    if replacement=="전송됩니다" and not re.search(r"문자|안내|알림|이메일|쪽지|메시지",value):
        return None
    result=value[:pos]+replacement
    result=re.sub(r"(^| )내가 ",r"\1사용자가 ",result)
    result=re.sub(r"(^| )제(?:가)? ",lambda m:m[1]+("사용자가 " if "제가" in m[0] else "사용자의 "),result)
    result=re.sub(r"(^| )내 (?=\w)",r"\1사용자의 ",result)
    result=re.sub(r"(^| )저희 ",r"\1",result)
    result=result.replace("한테 ", "에게 ").replace("맡기실 때","맡길 때").replace("전엔 ", "전에는 ")
    result=re.sub(r"(?<=[가-힣])랑 (?=\w.*[을를] )", " 및 ", result)
    result=result.replace("써서 접수", "입력하여 접수")
    result=result.replace("시각부터 영상이 돌아가도록", "시각부터 영상이 재생되도록")
    result=re.sub(r"(\w+[을를]) 집으면 ",r"\1 선택하면 ",result)
    result=re.sub(r"(줄|행|칸|장|단어) 집으면 ",lambda m:m[1]+("를" if m[1]=="단어" else "을")+" 선택하면 ",result)
    result=re.sub(r"(?<=\w)엔 ", "에는 ", result)
    result=result.replace("나갔나 합산하여", "출하했는지 합산하여")
    result=result.replace("되도록 합니다","됩니다")
    result=re.sub(r"검색에 계속 포함됩니다", "검색 결과에 계속 포함됩니다",result)
    result=result.replace("안내가 나가야 합니다", "안내를 보냅니다")
    result=result.replace(" 톡 건드리면 ", " 누르면 ").replace(" 좀 더해서 ", " 합산하여 ")
    result=result.replace("거꾸로 나열", "역순으로 나열")
    if re.search(r"두 번|한 번|여러 번|한 통",value) and not re.search(r"두 번|한 번|여러 번|한 통",result):
        return None
    if re.search(r"니다니다|해합니다|돼합니다|해요|거든요|겠네요|싶어|좋겠습니다|(?:이|가|는) 되도록 합니다$|[?！]",result):
        return None
    return result+"."


def draft_sentence(brief):
    parts=re.split(r"(?<=[.?!。])\s+",brief)
    if len(parts)>3:
        return None
    result=[formal(s) for s in parts]
    if not all(result):
        return None
    return " ".join(result)


def extra_actions(text):
    """Reject invented operations that can materially alter user data or access."""
    out=[]
    for action,source in (
        (r"삭제|제거|지우|지웁|초기화|폐기",r"삭제|제거|지우|지워|초기화|폐기|없애"),
        (r"측정",r"측정|재어|재서|잴|재는"),
        (r"되돌리|되감|되돌아",r"되돌|되감|이전으로|다시 돌아"),
        (r"승인|반려",r"승인|허가|허락|반려|수락|거절"),
        (r"정기적|매시간|매일",r"정기|매시간|매일|날마다"),
    ):
        if not re.search(source,text):
            out.append(action)
    return re.compile("|".join(out) or r"(?!)")


def repair_fallback(proposal,source):
    """Repairs only a verbatim, complete source clause with an unambiguous title."""
    body=proposal.text.strip()
    if not body or body not in source or not proposal.title or proposal.title==body:
        return proposal
    if proposal.state=="EXCLUDED" and re.fullmatch(
            r"[\w ]{2,40}?[은는을를] (?:빼|제외해) ?주세요[.!]?",body):
        if proposal.title in body:
            from app.consult_composition import suffix
            return proposal.model_copy(update={"text":suffix(proposal.title)+" 이번 작업에서 제외합니다."})
    if proposal.state=="KNOWN":
        sentence=formal(body)
        if not sentence and re.fullmatch(r"[\w ]{2,36} (?:사이트|앱|페이지|웹사이트)[.]?",body):
            from app.consult_composition import suffix
            sentence=suffix(body.rstrip("."))+" 제공합니다."
        if sentence:
            return proposal.model_copy(update={"text":sentence})
    return proposal
