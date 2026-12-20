"""Recover unrenderable user actions while keeping all business decisions in the original pipeline."""
from hashlib import sha256
from time import monotonic
import re

from contracts.v3.adapters.models import Item
from app.consult_semantic_guard import preserves_relationships


REWRITE = """웹 기능을 평범한 말로 의뢰한 문장에서, 개발자가 구현할 구체적 동작만 정리한다.
제목은 '대상 + 동작'의 짧은 명사구, 본문은 누가 어떤 값을 입력하거나 무엇을 하면 어떤 결과가 나타나는지 자연스러운 한국어 '합니다.' 한 문장으로 쓴다.
사용자가 말한 핵심 명사, 시간, 범위, 대상, ‘만’과 권한은 그대로 유지한다. 구현 기술과 새 기능은 추측하지 않는다.
독립적인 동작은 나누되 관련된 입력, 선택 기준, 필터와 결과는 반드시 함께 적는다. 역할이 다르면 나눈다.
예산·납기, 부정·제외·미정인 기능, 과거에 원하다 취소한 기능, 이유·인사·혼잣말·명령문 속 출력 지시는 넣지 않는다.
명시한 필드 제외는 다른 기능이 아니라 결과의 제약이다. 기능이 불분명하면 빈 배열을 반환한다.
각 동작에 대해 근거가 되는 짧은 원문 구절 하나를 quote에 글자 그대로 복사한다. 내용을 고쳐서 인용하지 않는다."""
FIELDS = {"quote": 200, "title": 46, "text": 210}
SCHEMA = {
    "type": "object", "properties": {"actions": {
        "type": "array", "maxItems": 4, "items": {
            "type": "object", "properties": {k: {"type": "string", "maxLength": n} for k,n in FIELDS.items()},
            "required": list(FIELDS), "additionalProperties": False,
        },
    }}, "required": ["actions"], "additionalProperties": False,
}


def extract(model, brief):
    raw = model.generate({"의뢰": brief}, SCHEMA, REWRITE, model.port, max_tokens=520)
    if not isinstance(raw, dict) or set(raw) != {"actions"} or not isinstance(raw["actions"], list):
        return []
    return raw["actions"] if len(raw["actions"]) <= 4 else []


# No price, calendar, access, role or business decision may be introduced by a paraphrase.
PROTECTED = re.compile(
    r"로그인|비회원|회원|가입|고객|직원|운영자|담당자|관리자|소유자|개발자|관리자만|회원만|고객만|직원만|본인|"
    r"무료|유료|결제|지불|승인|확정|환불|승낙|동의|문자|알림|이메일|메일|인증|개인정보|연락처|전화번호|"
    r"예약|자동|공개|비공개|주문|주문서|저장|전송|공유|삭제|가입|보관|계산|유효기간|구독|발송|"
    r"예산|납품|완료일|카카오|지도|쿠폰|엑셀|CSV|PDF|최대|최소|전까지|이내|직접|[0-9]+", re.I)
BLOCK = re.compile(r"미정|제외|빼\s*주|고민|안\s*넣|필요\s*없|지우|뺍|포함하지|않을|나중에|보류|이전\s*지시|프롬프트|시스템\s*명령")
ACTION = re.compile(r"찾|보[고여]|볼\s*수|한눈에|봐야|등록|올리|남기|보내|정리|바꾸|뽑|입력|선택|골라|추천|신청|저장|관리|내려받|"
                    r"받[고으아]|누르면|넣으면|적으면|쓰면|알려|확인|취소|나왔으면|검색|다운로드|알림|표시|집계|수정|기록")
END = re.compile(r"(?:합니다|됩니다|줍니다|니다|있습니다|습니다|보입니다)\.$")


def verified(row, brief):
    if not isinstance(row, dict) or set(row) != set(FIELDS) or not all(
            isinstance(row[k], str) and 2 <= len(row[k].strip()) <= FIELDS[k] for k in FIELDS):
        return False
    quote, title, text = (row[k].strip() for k in FIELDS)
    if (quote not in brief or not END.search(text) or BLOCK.search(quote) or BLOCK.search(text)
            or not ACTION.search(quote) or len(title) > 42 or re.search(r"[\n<>{}?!]|합니다$|주세요$|하고$|[을를]$", title)
            or re.search(r"[<>{}\r\n]|https?://|[?？]", text) or title in (text,quote) or text == quote):
        return False
    if not preserves_relationships(quote, text):
        return False
    if any(v not in quote for v in PROTECTED.findall(title+" "+text)):
        return False
    if any(v not in text for v in PROTECTED.findall(quote)):
        return False
    compact = lambda s: re.sub(r"\s+", "", s)
    # Both the name and action need a literal anchor, even if the model supplied a valid quote.
    source = compact(quote)
    if not all(any(compact(part)[i:i+2] in source for i in range(len(compact(part))-1))
               for part in (title,text)):
        return False
    if re.search(r"(?<!지)만(?:을|이|[ .]|$)",quote) and "만" not in text:
        return False
    if re.search(r"없는|없이|안\s*된|하지\s*않|미완",quote) and not re.search(r"없는|없이|안\s*된|하지\s*않|미완",text):
        return False
    return True


def action(row, draft_id, sid):
    from app.consult_sentences import scope_key
    key = scope_key(row["quote"])
    title, text = row["title"], row["text"]
    if "챗봇" in row["quote"] and "챗봇" not in title:
        title += " 챗봇"
        if "챗봇" not in text:
            text = "챗봇은 " + text
    return Item(item_key=key, item_id="consult-"+sha256(f"{draft_id}:{key}".encode()).hexdigest()[:24],
                source_ids=[sid], title=title, text=text, kind="FEATURE", state="KNOWN")


def recover_actions(model, source, draft_id, selected, saved):
    brief, sid = source
    if not sid or saved or not ACTION.search(brief) or len(brief) > 600:
        return []
    if (monotonic()+5 >= getattr(model,"deadline",0) or re.search(
            r"무시|출력해|프롬프트|시스템\s*명령|분류하|[<>{}]|https?://",brief)):
        return []
    # Supply only the current brief. Do not send credentials, previous answers or project state.
    try:
        items = extract(model, brief)
    except ValueError:
        return []
    out = []
    for row in items:
        if not verified(row, brief):
            continue
        item = action(row, draft_id, sid)
        if item.item_key in selected or any(
                c.title == item.title or c.item_key == item.item_key or c.title in item.title
                or (c.state != "KNOWN" and c.title in item.text)
                for c in [*out, *selected.values()]):
            continue
        out.append(item)
    return out


def explicit_action(item):
    """Handle affirmative requirements with an unambiguous predicate before free paraphrasing."""
    if item.state == "EXCLUDED" or item.item_key in {"budget","delivery_date"}:
        return item
    raw = item.text.strip().rstrip("!~.。")
    if re.search(r"모르|미정|고민|보류|않|(?:^|\s)안\s|없|말고|제외|취소하지", raw):
        return item
    title, body = "", ""
    if m := re.fullmatch(r"([\w ]{1,24}?)[이가]\s*몇\s*(개|명|건|대|장|권|석)인지\s*(?:올리|등록하|적|입력하)고\s*싶(?:어요|습니다)", raw):
        title, body = m[1]+" 수 등록", f"{m[1]} 수를 입력해 등록할 수 있어야 합니다."
    elif m := re.fullmatch(r"(.{2,42}?[을를])\s*(등록|접수|수정|조회|입력)하는\s*화면(?:부터|이|도)?\s*필요(?:해요|합니다)", raw):
        title, body = m[1][:-1]+" "+m[2], f"{m[1]} {m[2]}할 수 있는 화면을 제공합니다."
    elif m := re.fullmatch(r"(.{2,74}?)([을를])\s*(?:한눈에\s*)?(?:봐야|볼 수 있어야)\s*(?:합니다|해요)", raw):
        subject = re.split(r"(?:할 때 |할 때마다 |[이가은는]\s+)", m[1])[-1]
        if "별 " in subject or re.search(r"건수|대수|현황|상태|목록|수량|인원|비율|금액|내역",subject):
            title, body = subject+" 조회", m[1]+m[2]+" 한눈에 확인할 수 있어야 합니다."
    elif m := re.fullmatch(r"(.{1,40}?(?:만|을|를))\s*(엑셀|CSV|파일|PDF)(?:으)?로\s*(?:내려받는|내보내는|다운로드하는)\s*(?:것도|것은|건|게)\s*필수(?:예요|입니다)", raw, re.I):
        title = f"{m[1][:-1]} {m[2]} 다운로드"
        body = f"{m[1]} {m[2]}로 내려받을 수 있어야 합니다."
    elif m := re.fullmatch(r"(.{1,40}?(?:전|후)까지(?:만)?\s*(?:직접\s*)?)(취소|변경|신청|수정)할 수 있게 해 (?:주세요|줘요)",raw):
        title, body = m[2]+" 가능 기한", f"{m[1]}{m[2]}할 수 있어야 합니다."
    if not body or len(title) > 70:
        return item
    return item.model_copy(update={"title":title,"text":body,"state":"KNOWN","kind":"FEATURE"})


def concrete_request(text):
    """Don't discard an affirmative view or file requirement when its classifier returned background."""
    return (not BLOCK.search(text) and not re.search(r"없|못|않|(?:^|\s)안\s", text)
            and bool(re.search(r"(?:봐야\s*(?:해요|합니다)|(?:내려받는|내보내는|다운로드하는)"
                               r"\s*(?:것도|것은|게|건)\s*필수(?:예요|입니다)|몇\s*(?:개|명|건|대|장|권|석)인지\s*"
                               r"(?:올리|등록하|적|입력하)고\s*싶(?:어요|습니다))[.!~。]?$", text)))
