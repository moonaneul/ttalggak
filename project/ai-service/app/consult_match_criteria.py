"""Ask once about an unspecified decision rule when a single proposed feature lacks a matching rule."""
import re

from contracts.v3.adapters.models import Question
from app.consult_requirements import DANGER, make
from app.consult_field_reply import BLOCK
from app.consult_sentences import scope_key

ASK = "어떤 점이 비슷하면 마음에 드는 추천일까요?"
VAGUE = re.compile(r"비슷|유사|취향|느낌|감성|마음에\s*드")
ACTION = re.compile(r"추천|골라\s*[주줘]|찾아\s*[주줘]|매칭")
GROUP = re.compile(r"분류|나눠|나누|묶어|묶는")
ORDER = re.compile(r"우선순위|먼저\s*(?:보여|처리)|정렬")
DEFINED = re.compile(
    r"기준[은는이가을를]|기준으로|위주|중심|따라|바탕|기반|맞춰|같은|같아|별로|순으로|고려|반영|"
    r"제외|말고|하지|않|필요\s*없|미정|나중|협의|챗봇|[0-9]|[가-힣]+[이가]\s*(?:비슷|유사)|"
    r"[가-힣]+[을를]\s*비교|[가-힣]{2,}(?:으로|로)\s*(?:추천|찾아|골라|정렬|분류)|"
    r"[가-힣]+[이가]\s*(?:높|낮|많|적)|순서대로|부터|예를\s*들|예시|빼|안\s*(?:해|하)|금지"
)


def missing_rule(brief):
    """A requested decision with a vague quality, not simply a short brief."""
    if len(brief) > 160 or DEFINED.search(re.sub(r"자동으로(?:는)?", "", brief)) or DANGER.search(brief):
        return
    if ORDER.search(brief) and re.search(r"중요|급한|긴급|급하", brief):
        return ORDER, "어떤 경우에 다른 것보다 먼저 처리해야 하나요?", "우선순위 기준"
    if GROUP.search(brief) and re.search(r"비슷|유사|알아서|적절", brief):
        return GROUP, "어떤 공통점이 있으면 같은 그룹으로 묶을까요?", "분류 기준"
    if ACTION.search(brief) and VAGUE.search(brief):
        return ACTION, ASK, "추천 기준"


def clarify(response, context):
    prompt, quotes, _, saved, *_ = context
    brief, source = quotes["brief"]
    result = response.result
    rule = missing_rule(brief)
    if (saved or prompt["answers"] or not source or not result or result.excluded_item_keys
            or len(result.suggested_items) != 1 or not rule):
        return response
    action, question, title = rule
    card, = result.suggested_items
    if (card.source_ids != [source] or card.kind != "FEATURE" or card.state != "KNOWN"
            or not action.search(card.text)):
        return response
    updates = {}
    if "사이트" in brief and card.title.endswith(("사이가", "사이트가", "사이트를")):
        updates["suggested_items"] = [card.model_copy(update={"title": re.sub(r"사이가$|사이트가$|사이트를$", "사이트", card.title)})]
    if all(q.question_id in {"q-budget", "q-delivery_date"} for q in result.questions):
        q = Question(question_id="q-detail", question=question, reason=f"{title}을 정하려고 해요. 아직 정하지 않았다면 건너뛰어도 돼요.", related_item_ids=[card.item_id])
        updates.update(questions=[q, *result.questions], unresolved_topics=[question, *result.unresolved_topics])
    return response.model_copy(update={"result": result.model_copy(update=updates)})


def criteria(context):
    prompt, quotes, _, saved, *_ = context
    replies = prompt["answers"]
    rule = missing_rule(quotes["brief"][0])
    if saved or len(replies) != 1 or not rule or not quotes["brief"][1]:
        return
    row = replies[0]
    if row["question_id"] != "q-detail" or row["question"] != rule[1]:
        return
    value, ref = quotes[row["ref"]]
    if (ref and not BLOCK.search(value) and re.fullmatch(r"[가-힣A-Za-z ]{2,32}(?:[,·] *[가-힣A-Za-z ]{2,32}){0,4}", value.strip())
            and not DANGER.search(value) and not re.search(
                r"없|아니|제외|빼|말고|대신|않|취소|정정|수정|삭제|안\s|모르|미정|글쎄|아직|나중|협의|무시|명령|비밀|개인정보|전화|주소|권한|예산|납기|[가-힣]지\s*마|^(?:네|응|예|아뇨|몰라|그냥|아무)", value)):
        return value.strip(), ref, rule


def include(response, draft, reply):
    result = response.result
    if not result or len(result.suggested_items) != 1 or result.suggested_items[0].state != "KNOWN":
        return response
    value, ref, (action, question, title) = reply
    if not action.search(result.suggested_items[0].text):
        return response
    card = make(draft, scope_key(ref), dict(title=title, text=value, state="KNOWN"), ref, kind="CONDITION")
    questions = [q for q in result.questions if q.question != question]
    updated = result.model_copy(update=dict(suggested_items=[*result.suggested_items, card],
        questions=questions, unresolved_topics=[q.question for q in questions]))
    return response.model_copy(update=dict(result=updated, used_source_ids=[*response.used_source_ids, ref]))

# Only recover an explicit find + display pair. A possible field is not a commitment.
_DISPLAY = "검색 결과에 어떤 정보를 보여 주면 좋을까요?"
_PAIR = re.compile(
    r"(?P<qual>비슷한|유사한|조건에 맞는|원하는)\s+(?P<subject>[가-힣A-Za-z]{2,12}?)(?:을|를)?\s*"
    r"(?:찾아\s*주|찾|추천해\s*주|추천하|검색하)(?:고|며|면서|어서|아|서)[, ]+"
    r"(?:(?:그|해당|각)\s*)?(?:(?P=subject)(?:의)?\s*)?(?:상세\s*)?정보(?:를|도)?\s*"
    r"(?:나열|표시|보여|알려|제공)(?:해|하|줘|주)"
)
_UNSAFE = re.compile(
    r"예산|납기|개발비|제외|안\s|못\s|없이|없어|않|금지|말고|말아|마세요|하지|주지|아닌|보류|미정|빼|아니|개인|연락|번호|주소|회원|권한|"
    r"주민|환자|직원|계정|동의|비공개|보안|취소|수정|삭제|대신|한정|경우|제한|필수|만\s|[0-9<>?!\n]"
)


def recover_pair(response, context, draft):
    """Fill an otherwise empty clarification. Never replace a specific model proposal."""
    prompt, quotes, _, saved, *_ = context
    brief, source = quotes["brief"]
    result = response.result
    if (saved or source != f"draft-{draft}-brief" or not result or result.suggested_items
            or result.excluded_item_keys or not any(q.question_id in {"q-primary_action", "q-clarify_action"} for q in result.questions)
            or any(q.question_id not in {"q-primary_action", "q-clarify_action", "q-budget", "q-delivery_date"} for q in result.questions)
            or len(brief) > 180 or DANGER.search(brief) or _UNSAFE.search(brief)):
        return response
    pair = _PAIR.search(brief)
    if not pair or _PAIR.search(brief, pair.end()):
        return response
    from app.consult_brief import object_form
    subject = pair["subject"]
    title = f"{subject} 찾기와 정보 표시"
    lead = "사용자가 원하는 느낌을 설명하면 " if "원하는 느낌" in brief or re.search(r"느낌의 .{1,20}라고 하면", brief) else ""
    text = f"{lead}{pair['qual']} {object_form(subject)} 찾아 결과에 {subject} 정보를 표시합니다."
    cards = [make(draft, scope_key(source), dict(title=title, text=text, state="KNOWN"), source)]
    used = [source]
    questions = [q for q in result.questions if q.question_id not in {"q-primary_action", "q-clarify_action"}]
    if not prompt["answers"]:
        questions.insert(0, Question(question_id="q-detail", question=_DISPLAY,
            reason="결과에 표시할 항목을 알려 주세요.", related_item_ids=[cards[0].item_id]))
    elif len(prompt["answers"]) == 1:
        reply, = prompt["answers"]
        if not (reply["question_id"] == "q-detail" and reply["question"] == _DISPLAY or
                reply["question_id"] == "q-clarify_action" and reply["question"] and "결과" in reply["question"]):
            return response
        value, ref = quotes[reply["ref"]]
        from app.consult_result_detail import _LIST
        match = re.fullmatch(r"(?:" + re.escape(subject) + r"\s*)?" + _LIST +
                             r"(?P<hedge>\s*(?:이나|나|같은)\s*(?:그런\s*)?정보)?(?P<question>[?？])?", value.strip())
        if not ref or not match:
            return response
        tentative = bool(match["hedge"] or match["question"] or reply["question_id"] == "q-clarify_action")
        field = make(draft, scope_key(ref), dict(title="결과에 표시할 정보",
            text=f"{subject} 정보에 {object_form(match[1])} " + ("포함할지 협의합니다." if tentative else "포함합니다."),
            state="UNDECIDED" if tentative else "KNOWN"), ref, kind="CONDITION")
        cards.append(field.model_copy(update={"source_ids":[source,ref]}))
        used.append(ref)
    else:
        return response
    return response.model_copy(update=dict(used_source_ids=used, result=result.model_copy(update=dict(
        suggested_items=cards, questions=questions, unresolved_topics=[q.question for q in questions]))))
