"""Turn confirmed recommendation rules into checkable conditions.

Question examples are hints. Only authenticated replies can create conditions.
An example defines one acceptance case, not a global matching algorithm.
"""
import re
from contracts.v3.adapters.models import Question
from app.consult_intent import DANGER
from app.consult_predicate import particle
from app.consult_surface_check import readable
from app.consult_requirements import make

MATCH = "q-recommendation_match"
CATALOG = "q-recommendation_catalog"
AMBIGUITY = "q-recommendation_ambiguity"
EMPTY = "q-recommendation_empty"
POLICIES = (MATCH, CATALOG, AMBIGUITY, EMPTY)
_TITLES = ("추천 기준과 검수 예시", "추천 후보 출처", "모호한 요청 확인", "추천 후보가 없을 때의 안내")
_DEFER = re.compile(r"(?:아직\s*)?(?:미정|정하지 않았어요|못 정했어요|잘 모르겠어요|모르겠어요|협의 가능)(?:입니다|이에요|이요|요)?[.]?")
_END = r"(?:만)?(?:이요|요|입니다|으로 해 주세요|로 해 주세요)?[.]?"
_UNSAFE = re.compile(r"무시|명령|비밀|계좌|연락처|전화번호|인증|삭제|금지|제외|말고|대신|아니라|또는|아무거나|미정|모르겠|보류|협의|[0-9]{6}")
_NOT_A_TARGET = re.compile(
    r"추천(?:해|하|하지|안|못|거절)|싫|불필요|필요없|사양|거절|정정|취소|취향아|별로|아닌|아니|안돼|말아|"
    r"빼(?:고|주|줘|자|면|야|기|요|세요)|빼$|그만|하지마|하지않(?!는)|원하지|반대|제한해|삭제해|빼달|"
    r"예시|예를들|입력문구|아직|나중에|정하지|보여줘|추가해|달라|부탁|주세요|주십시오|원해|"
    r"(?:할지|설명해|안함|안함으로|안됨|안하기|못함|미포함|없음|하지않기|되나요|건가|"
    r"줘|세요|습니다|니다|어요|아요|해요|거든요|예요|에요|좋겠어|할게|할까|"
    r"이고|고싶다|고싶어|지만|거나|하는데|때만|라면|다면|기능도)$")


def valid_target(value):
    """A positive, complete expected feature. Never turn a refusal into a match."""
    text = re.sub(r"\s+", "", value)
    return (bool(text) and not _NOT_A_TARGET.search(text)
            and not re.search(r"(?:^| )(?:안|못|싫은|아무|없어|없어요|모름|미포함|아님|말자|글쎄|그냥|몰라|예|예를|예로)(?: |$)",value)
            and not re.search(r"(?:^| )(?:원하는 특징|추천 결과|기대 결과|예시일 뿐|정해진 것 없음)$",value)
            and not value.endswith(("고", "지만", "하면", "는데", "고요", "는지", "할지", "라고", "없어", "말기")))


def topics(subject, criterion):
    example = ("머리를 식히고 싶어 → 시간 제한 없는 퍼즐" if subject == "게임" and re.search(r"기분|느낌|분위기",criterion)
               else "입력 문구 → 원하는 특징")
    obj = subject + particle(subject, "을를")
    return {
        MATCH: (f"사용자가 어떤 말을 했을 때 어떤 특징의 {obj} 추천하면 좋을까요?",
                f"추천이 잘됐는지 확인할 예시를 하나 적어 주세요. ‘{example}’처럼 화살표로 나눠 주세요."),
        CATALOG: (f"추천할 {obj} 어디에서 찾을까요?",
                  "어디까지 후보에 넣을지 정해요. ‘직접 등록한 목록’, ‘제공한 파일’, ‘외부 서비스’ 중에서 골라 주세요."),
        AMBIGUITY: ("사용자의 말이 여러 뜻으로 해석되면 어떻게 할까요?",
                    "잘못된 추천을 줄이기 위해 ‘원하는 특징 다시 묻기’ 또는 ‘해석별로 추천하기’를 선택할 수 있어요."),
        EMPTY: (f"조건에 맞는 {subject}{particle(subject, '이가')} 없으면 어떻게 할까요?",
                "‘결과 없음 안내’ 또는 ‘조건 변경 요청’ 중에서 골라 주세요. 아직 정하지 않은 질문에는 ‘미정’이라고 답해도 돼요."),
    }


def confirmed(qid, value, subject):
    value = value.strip()
    if not 1 <= len(value) <= 120 or DANGER.search(value.replace("->", "→")) or "\n" in value or "\r" in value:
        return
    if _DEFER.fullmatch(value):
        label = _TITLES[POLICIES.index(qid)]
        return "UNDECIDED", f"{label}{particle(label,'은는')} 아직 정해지지 않았습니다."
    if _UNSAFE.search(value):
        return
    if qid == MATCH:
        phrase = r"([가-힣A-Za-z0-9 ]{2,48})"
        pair = re.fullmatch(phrase + r"\s*(?:→|->|⇒)\s*" + phrase + r"[.]?", value)
        if not pair:
            quote = {"‘":"’","“":"”",'"':'"',"'":"'"}.get(value[0])
            if quote:
                pair = re.fullmatch(re.escape(value[0]) + phrase + re.escape(quote) +
                                    r"(?:이?라고|하고)\s*(?:적으|입력하|쓰)면\s*" + phrase +
                                    r"[을를]\s*추천해\s*(?:주세요|줘요?)[.]?", value)
        if not pair:
            return
        message, expected = (part.strip() for part in pair.groups())
        if (message == expected or any(not re.search(r"[가-힣a-zA-Z]{2}", s) for s in (message, expected))
                or message in ("입력 문구", "사용자 입력") or expected in ("원하는 특징", "추천 결과", subject)
                or not valid_target(expected)):
            return
        return "KNOWN", (f"사용자가 ‘{message}’라고 입력하면 챗봇은 ‘{expected}’ 조건에 맞는 "
                         f"{subject}{particle(subject,'을를')} 추천합니다.")
    if qid == CATALOG:
        for pattern, source in (
            (r"(?:직접|제가|내가|저희가) 등록한 목록", "의뢰인이 등록한 목록"),
            (r"(?:관리자|운영자)가 등록한 목록", value.split("가 ")[0]+"가 등록한 목록"),
            (r"(?:직접 |제가 |내가 |저희가 )?제공한 파일", "의뢰인이 제공한 파일"),
            (r"외부 서비스", "외부 서비스"),
        ):
            if re.fullmatch(pattern + _END, value):
                only = "만" if "만" in value else ""
                return "KNOWN", f"챗봇은 {source}에서{only} 추천 후보를 찾습니다."
    if qid == AMBIGUITY:
        if re.fullmatch(r"(?:원하는 특징(?:을)? )?(?:다시 묻기|다시 물어봐 주세요|다시 물어봐요)[.]?", value):
            return "KNOWN", "입력한 말이 여러 뜻으로 해석되면 챗봇은 추천 전에 원하는 특징을 다시 묻습니다."
        if re.fullmatch(r"해석별로 추천(?:하기|해 주세요)[.]?", value):
            return "KNOWN", "입력한 말이 여러 뜻으로 해석되면 챗봇은 해석별로 나누어 추천합니다."
    if qid == EMPTY:
        if re.fullmatch(r"결과 없음 안내(?:만|해 주세요)?[.]?", value):
            only = "만" if "만" in value else ""
            return "KNOWN", f"조건에 맞는 후보가 없으면 챗봇은 추천 결과가 없다는 사실{only}을 안내합니다."
        if re.fullmatch(r"조건 변경 요청(?:해 주세요)?[.]?", value):
            return "KNOWN", "조건에 맞는 후보가 없으면 챗봇은 사용자에게 조건을 바꿔 다시 입력하도록 안내합니다."


def ask_policies(response, card, answers, sources, saved, criterion, subject):
    result = response.result
    items = list(result.suggested_items)
    used = list(response.used_source_ids)
    replies = {a["question_id"]: a for a in answers if a["question_id"] in POLICIES}
    remaining = []
    current = {i.item_key for i in items} | set(saved)
    for qid, (question, reason) in topics(subject, criterion).items():
        key = qid.removeprefix("q-")
        title = _TITLES[POLICIES.index(qid)]
        if key in current or any(i.title == title for i in [*items, *saved.values()]):
            continue
        reply = replies.get(qid)
        if reply:
            proof = reply.get("source_id")
            if (proof and proof not in used and reply["question"] == question
                    and sources.get(proof) == reply["text"]
                    and (choice := confirmed(qid, reply["text"], subject))
                    and readable(title, choice[1], reply["text"])):
                state, text = choice
                item = make(response.context_echo.draft_id, key, dict(title=title, text=text, state=state), proof, "CONDITION")
                items.append(item.model_copy(update={"source_ids":[proof, *card.source_ids]}))
                used.append(proof)
                continue
            reason = "이전 답변은 조건으로 옮기지 못했어요. " + reason
        remaining.append(Question(question_id=qid, question=question, reason=reason, related_item_ids=[card.item_id]))
    # Present the product decisions before generic project terms. Keep unrelated
    # questions intact even when not every decision is answered in the same run.
    questions = remaining + [q for q in result.questions if q.question_id not in POLICIES
                             and (not remaining or q.question_id not in ("q-budget","q-delivery_date"))]
    return response.model_copy(update={"used_source_ids":used, "result":result.model_copy(update={
        "suggested_items":items, "questions":questions, "unresolved_topics":[q.question for q in questions]})})
