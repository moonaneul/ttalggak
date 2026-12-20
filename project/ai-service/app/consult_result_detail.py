"""Clarify the result of a recommendation before asking about project terms.

The first answer can supply the entire task. Its original detail question is
already answered and must not be reused as the key for the result fields.
"""
import re
from dataclasses import dataclass
from contracts.v3.adapters.models import Question
from app.consult_intent import DANGER
from app.consult_language import _recommendation
from app.consult_surface_check import readable
from app.consult_brief import object_form
from app.consult_predicate import particle
from app.consult_recommendation_policy import ask_policies
from app.consult_sentences import scope_key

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


@dataclass(frozen=True)
class SavedRecommendation:
    base: str
    detail: str | None
    parent_keys: frozenset[str]
    verified: frozenset[str]


def saved_recommendation(wire, quotes, saved):
    """Bind the applied draft and the original answers in the same version.

    A saved item's source refers to the saved text. It is not proof of the
    original request or the reply that chose what to display.
    """
    if not saved:
        return
    candidates = [(text, sid) for ref, (text, sid) in quotes.items()
                  if ref in {"brief", "answer:q-detail"} and sid and focus(text)]
    if len(candidates) != 1:
        return
    original, base = candidates[0]
    if quotes["brief"][1] != f"draft-{wire.context.draft_id}-brief":
        return
    # The structured route uses a title-based key. The indexed route uses
    # the original clause. Protect both if a user applied an early proposal.
    title, body = focus(original)
    subject = title.removesuffix(" 추천 챗봇")
    parent_keys = frozenset(key for key, item in saved.items()
                            if key == scope_key(original.strip())
                            or item.kind == "FEATURE" and (
                                item.title == title or item.text == body or
                                "챗봇" in item.text and subject in item.text and _BOT.search(item.text)))
    if not parent_keys and KEY not in saved:
        return
    verified = set()
    for key in (parent_keys | {KEY}) & saved.keys():
        item = saved[key]
        sid = f"draft-{wire.context.draft_id}-item-{item.item_id}"
        rows = [s for s in wire.sources if s.source_id == sid]
        if item.source_ids != [sid] or len(rows) != 1 or item.state != "KNOWN":
            continue
        row = rows[0]
        if (row.kind == "DRAFT" and row.role == "CANDIDATE_UNCONFIRMED"
                and row.version == wire.context.draft_version
                and row.text in {f"[사용 대상: {audience}]\n{item.title}\n{item.text}"
                                 for audience in ("CUSTOMER", "OWNER", "COMMON")}):
            verified.add(key)
    return SavedRecommendation(base, quotes.get("answer:" + QID, ("", None))[1],
                               parent_keys, frozenset(verified))


def _explain_match(response, card, answers, sources, saved, snapshot):
    """Explain a requested reason against its verified selection criterion."""
    result = response.result
    choices = [i for i in [*saved.values(), *result.suggested_items] if i.item_key == KEY]
    replies = [a for a in answers if a["question_id"] == QID]
    applied = {KEY, card.item_key} & saved.keys()
    if ((applied and (not snapshot or not applied <= snapshot.verified))
            or len(choices) != 1 or len(replies) != 1
            or len(card.source_ids) != 1 or any(q.question_id == QID for q in result.questions)):
        return response
    option, reply = choices[0], replies[0]
    if option.state != "KNOWN" or option.kind != "CONDITION" or len(option.source_ids) != 1:
        return response
    base = snapshot.base if card.item_key in saved else card.source_ids[0]
    detail = snapshot.detail if KEY in saved else option.source_ids[0]
    if applied and (not detail or (base, detail) != (snapshot.base, snapshot.detail)):
        return response
    original, value = sources.get(base, ""), sources.get(detail, "")
    description = fields(reply["question"], value)
    if (base == detail or (not applied and not {base, detail} <= set(response.used_source_ids))
            or not value or value != reply["text"] or not description
            or (KEY not in saved and description != option.text)
            or not (request := focus(original))):
        return response
    # Never treat a negated field, an unselected example or a manually
    # edited requirement as a request for an explanation.
    if card.item_key not in saved and request != (card.title, card.text):
        return response
    parsed = re.fullmatch(
        r"사용자가 ([가-힣 ]{1,26})[을를] 입력하면 챗봇이 그에 맞는 ([가-힣 ]{1,14})[을를] 추천합니다\.", request[1])
    if not parsed:
        return response
    criterion, subject = parsed.groups()
    if (criterion not in original or subject not in original or
            re.search(r"(?:이름|명칭|제목|이유)$", subject) or
            re.search(r"(?:대신|나중|후에|하나|개씩|모두|누구|아무|그냥)", criterion)):
        return response
    def policies(current):
        original_card = card.model_copy(update={"source_ids": [base]})
        updated = ask_policies(current, original_card, answers, sources, saved, criterion, subject)
        if base not in updated.used_source_ids and any(base in i.source_ids for i in updated.result.suggested_items):
            return updated.model_copy(update={"used_source_ids": [*updated.used_source_ids, base]})
        return updated

    description = description.removeprefix("챗봇이 추천 결과에 ").removesuffix(" 표시합니다.")
    if not re.fullmatch(r"(?:(?:" + re.escape(subject) + r" )?(?:이름과|제목과|명칭과) )?추천 이유(?:를|만)", description):
        if (request != (card.title, card.text)
                or (option.title, option.text) != ("추천 결과 표시 항목", fields(reply["question"], value))):
            return response
        return policies(response)
    # Preserve any 'only' and keep separate citations for the original
    # request, and for the decision to display a reason in that context.
    label = description if description.startswith(subject+" ") else subject+" "+description
    name = label.removesuffix("를") + " 표시"
    details = ("챗봇은 추천 결과마다 " + label
               + " 표시합니다. 추천 이유에는 " + subject + "의 어떤 특징이 사용자가 입력한 "
               + criterion + particle(criterion, "과와") + " 맞는지 구체적으로 설명합니다.")
    title = criterion + "에 맞는 " + subject + " 추천"
    action = ("사용자가 채팅창에 " + object_form(criterion) + " 입력해 보내면 챗봇은 그 표현을 추천 조건으로 사용합니다. "
              + "조건에 맞는 " + object_form(subject) + " 골라 같은 채팅창에 답변합니다.")
    if (max(len(name),len(title)) > 40 or max(len(details),len(action)) > 220
            or any(i not in (card, option) and i.title in (name, title) for i in result.suggested_items)
            or not readable(title, action, original) or not readable(name, details, original+" "+value)):
        return response
    items = list(result.suggested_items)
    if card.item_key in saved:
        if (card.title, card.text) not in (request, (title, action)):
            return response
    else:
        items[items.index(card)] = card.model_copy(update={"title":title, "text":action})
    if KEY in saved:
        if (option.title, option.text) != (name, details):
            return response
    else:
        items[items.index(option)] = option.model_copy(update={
            "title":name, "text":details, "source_ids":[detail, base]})
    enriched = response.model_copy(update={"result":result.model_copy(update={"suggested_items":items})})
    return policies(enriched)


def clarify_result(response, answers, sources, saved, snapshot=None):
    result=response.result
    asks=result.questions
    card = result_target([*saved.values(), *result.suggested_items])
    if card and any(a["question_id"] == QID for a in answers):
        return _explain_match(response, card, answers, sources, saved, snapshot)
    if (card and snapshot and card.item_key in snapshot.verified and KEY not in saved
            and focus(sources.get(snapshot.base, "")) == (card.title, card.text)
            and not any(q.question_id == QID for q in asks)):
        asks = [result_question(card), *(q for q in asks if not same_result_question(q))]
        return response.model_copy(update={"result": result.model_copy(update={
            "questions": asks, "unresolved_topics": [q.question for q in asks]})})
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
