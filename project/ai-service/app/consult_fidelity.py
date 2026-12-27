"""Source-preserving alternatives to a paraphrase for a single clear action.

Only grammatical changes at a sentence boundary, or unambiguous UI verbs,
are candidates. Neither side of a comparison, a ban, a correction, or a
separate decision may be silently lost.
"""
import re

from app.consult_intent import grams


_UNCERTAIN = re.compile(r"하지\s*않|없(?:죠|나요|어요)|못하|미정|보류|제외|금지|아직|아니라|다만|고민|대신|모르|말고|정정|[;?]")
_DIALECT = re.compile(r"^(?:(?:그래서|이젠|이번에는|그럼) )+")
_FILE = re.compile(r"(?<![A-Za-z])(?:pdf|csv|xlsx?|zip|png|jpeg|jpg|docx?|hwp|txt|pptx?)(?![A-Za-z])|엑셀|파일|문서|양식|서식",re.I)
# A gerund or a request by itself is not a Korean feature name.
_INVALID = re.compile(r"싶|할게|주세|[.!?,]|[가-힣](?:요|죠|게|니|때문|한다|한다는|니까|입니다|하도록|으로|을|를|은|는|한테|하고)$|"
                      r"(?:할 수|할수|있게|려는|받아보|해야|주세요|하게 해)|\S+(?:하면|라면).{13,}$")


def unusable_title(value):
    return len(value)>34 or bool(_INVALID.search(value))


def main_clause(value, context=""):
    """Resolve only a previously named actor. Never infer a role from an industry."""
    value=_DIALECT.sub("",value)
    value=re.sub(r"^(?:저희가|제가|우리가) 원하는 (?=화면|페이지|웹|앱|서비스)", "", value)
    if "제가" in value:
        actor=re.search(r"(?:제가|저는) ([가-힣]{2,10})[을를] (?:맡|담당)",context)
        if actor:
            value=value.replace("제가",actor[1]+" 담당자가",1)
    return value


# Exact stem and final predicate are retained when the requested action is
# encoded in the ending. No automatic operation is inferred from a batch size.
_VERBS = {
    "담":("담을","추가"), "넣":("넣을","입력"), "찾":("찾을","검색"),
    "보":("볼","조회"), "쓰":("쓸","작성"), "적":("기록할","기록"),
    "받":("받을","수신"), "읽":("읽을","읽기"), "찍":("찍을","촬영"),
    "달":("달","추가"), "옮기":("옮길","이동"), "고르":("고를","선택"),
    "바꾸":("바꿀","변경"), "고치":("고칠","수정"), "보내":("보낼","발송"),
    "꺼내":("꺼낼","조회"), "붙이":("붙일","추가"), "올리":("올릴","등록"),
    "만들":("만들","생성"), "남기":("남길","기록"), "비교하":("비교할","비교"),
    "선택하":("선택할","선택"),"변경하":("변경할","변경"),"수정하":("수정할","수정"),
    "등록하":("등록할","등록"),"저장하":("저장할","저장"),"입력하":("입력할","입력"),
}
_END=re.compile(r"(.+? )("+"|".join(_VERBS)+r")(?:게 (?:해\s*주세요|해줘|하려 해요|하고 싶어요)|"
                r"는 (?:걸|것을|작업을)(?: 먼저)? (?:원해요|맡길게요|부탁해요)|"
                r"는 (?:기능|화면|페이지|웹)(?:을|이|가)? (?:필요해요|만들죠|부탁드립니다|만들어 주세요)|"
                r"고 싶(?:습니다|어요|네요))$")


def polish(row, source):
    """Drop unsupported adverbs, never introduce permissions or automation."""
    if row["state"]!="KNOWN":
        return row
    title, text=row["title"],row["text"]
    if "자동" not in source:
        title=re.sub(r"(?<!\w)자동(?:으로)? ", "", title)
        text=re.sub(r"(?<!\w)자동으로 ", "", text)
    text=re.sub(r"([이가]) 업데이트합니다\.",r"\1 업데이트됩니다.",text)
    text=re.sub(r"(?<!\w)달습니다[.]$","답니다.",text).replace("눌릅니다.","누릅니다.")
    text=re.sub(r"^그래서 (?:이번에는 )?", "", text)
    # The entity being grouped is not necessarily the user performing the grouping.
    group=re.search(r"(?<!\w)([가-힣]{2,15})별로\b",source)
    if group and re.match(r"[가-힣]{2,15}별 ",title) and not re.search(
            r"(?:다시|동시에|및|둘 다|두 가지)",source):
        title=re.sub(r"^[가-힣]{2,15}별 ",group[1]+"별 ",title)
    return dict(row,title=title,text=text)


def alternative(source, row):
    if row["state"]!="KNOWN" or _UNCERTAIN.search(source) or len(source)>155:
        return None
    clause=source.rstrip(".。! ")
    if re.search(r"[.。!]",clause):
        return None
    if not grams(row["title"]) & grams(source):
        # Short Korean nouns such as "책 수" have no adjacent syllables.
        nouns=re.findall(r"(?<!\w)([가-힣])(?=\s)",row["title"])
        if len(set(nouns))<2 or any(not re.search(r"(?<!\w)"+n+r"(?:[의은는을를이가]|(?=\s|$))",source) for n in nouns):
            return None
    title=row["title"]
    clause=re.sub(r"(?<=[가-힣])에다 ", "에 ",clause)
    clause=clause.replace("그때그때 ","그때마다 ")
    body=None
    if _FILE.search(clause) and (download:=re.fullmatch(
        r"(.+?)\s*(?:받아보는 작업이요|받아 보고 싶어요|받고 싶어요|받게 해요|받게 해 주세요)",clause)):
        base=download[1].replace("체크해서", "선택하여").replace("자기네 ", "자사 ")
        body=base+" 내려받을 수 있습니다"
        title=re.sub(r" (?:조회|수신|출력|받기|확인|제공)$","",title)
        if not re.search("다운로드|내려받기",title):
            title+=" 다운로드"
    elif (show:=re.fullmatch(r"(.+?)(?:보고 싶(?:어요|습니다)|볼래요|보려고요|보고 싶네요)",clause)):
        if not re.search(r"(?:묶어|모아|나눠|골라|검색해|걸러|정렬해|합쳐서|따로|비교해|확인해) $",show[1]):
            return None
        body=show[1].rstrip()+" 볼 수 있습니다"
        if not re.search("조회|확인|보기",title):
            title+=" 결과 조회"
    elif m:=_END.fullmatch(clause):
        start, stem=m.groups()
        verb, action=_VERBS[stem]
        if stem=="받" or "제가 " in start or re.search(r"지 않|다시 한 번만|먼저.*다음에는",start):
            return None
        body=start+verb+" 수 있습니다"
        if "채워 넣" in clause:
            action="채우기"
        if re.search(r"(?:담|넣|쓰|적|올리|등록하|저장하|입력하)$",stem) and title.endswith(" 조회"):
            title=title.removesuffix(" 조회")+" "+action
    elif m:=re.fullmatch(r"(.+?)(?:하고요|하려고요|해 달라네요|해 주면 좋겠어요)",clause):
        if not re.search(r"합산|계산|검색|제공|분류|비교|정렬|발송|입력|기록|표시|조회|추가|작성|확인|출력|등록|설정|선택|전송|변경|저장|수정|접수$",m[1][-2:]):
            return None
        body=m[1]+"합니다"
        if title.endswith(" 조회") and m[1].endswith(("합산","계산")):
            title=title.removesuffix(" 조회")+" "+m[1][-2:]
    if not body or not grams(body) & grams(title):
        return None
    return dict(state="KNOWN",text=body+".",title=title)
