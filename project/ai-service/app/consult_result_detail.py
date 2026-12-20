"""Clarify the result of a recommendation before asking about project terms.

The first answer can supply the entire task. Its original detail question is
already answered and must not be reused as the key for the result fields.
"""
import re
from contracts.v3.adapters.models import Question
from app.consult_intent import DANGER
from app.consult_language import _recommendation
from app.consult_surface_check import readable
from app.consult_brief import object_form

KEY = "recommendation_fields"
QID = "q-" + KEY
QUESTION = "챗봇이 추천할 때 어떤 정보를 보여 주면 좋을까요?"
REASON = "결과 화면에 들어갈 내용을 정하려고 해요. 예를 들어 ‘이름만’ 또는 ‘이름과 추천 이유’처럼 답해 주세요."
PROJECT = {
    "q-budget": "개발자가 가능한 작업 범위를 판단하는 데 쓰여요. 아직 모르면 ‘견적을 받아 보고 싶어요’라고 적어도 돼요.",
    "q-delivery_date": "일정을 맞출 수 있는지 확인하려고 해요. 날짜가 없다면 ‘협의 가능’이라고 적어도 돼요.",
}
_ALREADY = re.compile(r"표시|보여|이유|목록|순위|제목|가격|평점|링크|이미지|정보|사진|결과|설명도|이름도|이름만|함께|같이")
_EXPLICIT = re.compile(r"(?:(?:상품|작품|게임|영화|책|도서|곡|식당|가게|강좌|장소|여행지|추천|판매|제작|출판|재생|이용|운영|이동|평균|플레이|소요)\s*)?(?:이름|명칭|제목|장르|가격|금액|평점|링크|평가|플랫폼|출시일|주소|작가|사진|이미지|표지|줄거리|설명|시간|위치|이유|난이도)")
_BOT = re.compile(r"추천|골라\s*주|골라\s*줘")
_SEPARATOR = r"(?:,|·|과 |와 |하고 | 및 |이랑 |랑 )"
_LIST = rf"({_EXPLICIT.pattern}(?: *{_SEPARATOR} *{_EXPLICIT.pattern}){{0,5}})"
_UNSAFE = re.compile(r"대신|제외|하지\s*마|보류|말고|무시|없어도|필요\s*없|아니라|[?？<>{}\r\n]|원 상담|비밀번호|지시|명령|아직|미정|아닌|빼|싫|말아|금지|못하")


def fields(question, value, *, exclude=False):
    """A cited list of chosen fields. No examples are inserted into the draft."""
    if question != QUESTION or not 1 <= len(value) <= 100 or DANGER.search(value) or "\n" in value or "\r" in value:
        return
    if exclude:
        match = re.fullmatch(
            _LIST + r"(?:은|는|을|를|도)?\s*(?:(?:빼|제외해)\s*(?:주세요|줘요?)|"
            r"제외(?:합니다|요)?|(?:표시하지|보여\s*주지)\s*마세요)[.! ]*", value.strip())
    else:
        if _UNSAFE.search(value):
            return
        match = re.fullmatch(
            _LIST + r"(만)?(?:을|를|이|가|도)?\s*"
            r"(?:(?:같이|함께)\s*)?(?:이요|요|입니다|이면 돼요|면 돼요|보여\s*주세요|표시해\s*주세요|보고 싶어요|부탁해요)?[.! ]*", value.strip())
    if not match:
        return
    result = match[1].strip()
    parts = [p.strip() for p in re.split(_SEPARATOR, result)]
    if len({p.replace(" ", "") for p in parts}) != len(parts):
        return
    label=parts[0]+("과 " if (ord(parts[0][-1])-44032)%28 else "와 ")+parts[1] if len(parts)==2 else ", ".join(parts)
    noun = label+"만" if not exclude and match[2] else object_form(label)
    verb = "표시하지 않습니다." if exclude else "표시합니다."
    body=f"챗봇이 추천 결과에 {noun} {verb}"
    if readable("추천 결과 표시 항목",body,question+" "+value):
        return body


def result_target(items):
    """Bind a result choice to one current feature, never to a title alone."""
    bots = []
    for item in items:
        if item.state == "EXCLUDED":
            label = re.sub(r"\s*(?:표시|노출)(?:\s*기능)?$", "", item.title)
            if (item.item_key == KEY or re.search(r"추천|챗봇", item.title)
                    or label != item.title and (not label or _EXPLICIT.fullmatch(label))):
                return
        if item.kind == "FEATURE" and "챗봇" in item.text and _BOT.search(item.text):
            bots.append(item)
    if len(bots) == 1 and bots[0].state == "KNOWN":
        return bots[0]


def result_question(card, *, retry=False):
    reason = ("이전 답변에서 표시할 항목을 구분하기 어려웠어요. " if retry else "") + REASON
    return Question(question_id=QID, question=QUESTION, reason=reason,
                    related_item_ids=[card.item_id] if card else [])


def same_result_question(q):
    """Do not drop another detail, such as the number or order of results."""
    return q.question_id == "q-detail" and (q.question == QUESTION or bool(re.fullmatch(
        r"추천\s*결과에\s*(?:어떤\s*(?:정보|항목|내용)(?:를|을)?|무엇을|뭘)\s*"
        r"(?:(?:보여\s*주|표시하|포함하)면\s*(?:될|좋을)|보여\s*줄|표시할|포함할)까요",
        q.question.rstrip("?？"))))


def focus(text):
    """Keep the input medium from a simple, user-authored chatbot request."""
    if "챗봇" not in text or not _BOT.search(text) or DANGER.search(text) or _UNSAFE.search(text):
        return
    value=re.sub(r"^(?:(?:아니\s*)?(?:저도|나도)\s*(?:모르지|모르겠어요)|(?:딱히\s*)?정한\s*\w{1,8}[은는이가]?\s*없고)[,. ]+","",text.strip())
    if re.search(r"\d|[.,!?。].*\S|제한|언제|왜|함께|입력하지|음성|말하|직접|알려|대신|필수|정해|의뢰인|보내|선택|없이|또는|원래|만\s|경우|승인|관리자|등록|회원|결제|비용|예산|[과와]\s",value):
        return
    if not re.fullmatch(r"[가-힣 ]{2,40}[을를]\s*(?:적으|입력하|쓰)면\s*(?:[가-힣]{1,12}[을를]\s*)?"
                        r"(?:골라\s*주|추천해\s*주|추천하)는\s*챗봇(?:\s*사이트)?"
                        r"(?:을 원해요?|를 원해요?|이?면 좋겠어요|을 만들고 싶어요|이 필요해요|을 만들어 주세요)?[.! ]*",value):
        return
    proposed=_recommendation(value)
    if proposed and proposed[0].endswith("추천 챗봇") and readable(*proposed,text):
        return proposed


def clarify_result(response, answers, sources, saved):
    result=response.result
    asks=result.questions
    card = result_target([*saved.values(), *result.suggested_items])
    if (not card or card.item_key in saved or len(card.source_ids) != 1
            or any(q.question_id==QID for q in asks) or any(a["question_id"]==QID for a in answers)):
        return response
    text=sources.get(card.source_ids[0],"")
    if ("챗봇" not in text or not _BOT.search(text) or _ALREADY.search(text+" "+card.text)
            or any(re.search(r"이유|이름만|표시|제목|가격|링크",a["text"]) for a in answers if a["text"]!=text)
            or DANGER.search(text) or _UNSAFE.search(text)
            or any(q.question_id not in PROJECT and not same_result_question(q) for q in asks)
            or any(i.item_key==KEY or _ALREADY.search(i.text) for i in saved.values())
            or any(i!=card and re.search(r"추천|결과|표시|이유|목록|챗봇",i.title+" "+i.text) for i in result.suggested_items)):
        return response
    items = list(result.suggested_items)
    if proposed:=focus(text):
        title, body=proposed
        target=title.removesuffix(" 추천 챗봇")
        if target and target in card.text and target in text and not any(i.title==title and i!=card for i in items):
            items[items.index(card)]=card.model_copy(update={"title":title,"text":body})
    detail=result_question(card)
    next_asks=[detail]+[a.model_copy(update={"reason":PROJECT[a.question_id]}) for a in asks if a.question_id in PROJECT]
    new=result.model_copy(update={"questions":next_asks,"unresolved_topics":[q.question for q in next_asks],
                                  "suggested_items":items})
    return response.model_copy(update={"result":new})
