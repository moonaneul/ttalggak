"""Ground unambiguous instructions in authenticated spans after semantic extraction."""
from dataclasses import dataclass
from hashlib import sha256
import re

from app.consult_requirements import make, DANGER, BLOCK, BUDGET, TARGET, AMBIGUOUS

@dataclass(frozen=True)
class Frame:
    source: str
    original: str
    actor: str
    action: str
    condition: str
    quantities: tuple
    excluded: bool
    text: str

    def card(self, draft):
        key = "scope-" + sha256(self.original.encode()).hexdigest()[:16]
        words = re.sub(r"(을|를|은|는|이|가|에|의|에서)$", "", self.action.rstrip("."))
        label = re.sub(r"(합니다|한다|하세요|해 주세요)$", "", words).strip()
        if label.endswith("다"):
            label = " ".join(label.split()[:-1]) + " 처리"
        title = (label if 2 <= len(label) <= 43 else " ".join(words.split()[-4:])[:43])
        if self.excluded:
            title = "제외 대상 " + title
        return make(draft, key, dict(title=title, text=self.text,
                    state="EXCLUDED" if self.excluded else "KNOWN"), self.source)


_UNCERTAIN = re.compile(r"미정|모르|보류|협의|질문|가령|예를|예시|싶|바꿔|대신|말고|정정|철회|취소하고|일까요|인가요|[?？]|지시|명령|출력해|비밀|인증키|승인해|개인정보|연락처|주민번호|라고 |다고 |할지 |거나 ")
_TRIGGER = re.compile(r"^([가-힣]{2,12}(?: [가-힣]{2,10})?) (?:요청(?:으로|에 따라| 시)|신청 시|승인 시|접수 시|확인 후) (.+)$")
_ACTOR = re.compile(r"^([가-힣]{2,12})(만|가|이|는|은) (.+)$")
_CONTEXT = re.compile(r"(?:웹|온라인)으로 옮겨야 해요|(?:우선 )?다음 (?:기능|동작)이 필요해요")
_EXCLUSION = re.compile(r"([가-힣A-Za-z ]{2,20})(?:은|는|을|를) 제외(?:합니다|한다)")
_LIMIT = re.compile(r"\d+(?:[.:]\d+)*(?:시간|분|일|주|개월|명|원|회|개|%)?")
_OPERATION = re.compile(r"(?:등록|저장|검색|조회|표시|발송|수정|기록|열람|확인|접수|계산|전송|출력|분류|집계|비교|제한|차단|관리|합산|검사|통지|검증|추가)$")


def extract(text, source):
    if not source or len(text)>420 or any(p.search(text) for p in
            (DANGER, BLOCK, BUDGET, TARGET, AMBIGUOUS, _UNCERTAIN)):
        return []
    spans = [c.strip() for c in re.split(r"[。!\n]|\.(?!\d)", text) if c.strip()]
    if spans and _CONTEXT.fullmatch(spans[0]):
        spans.pop(0)
    frames = []
    for raw in spans:
        clause = raw
        if len(raw)>130 or len(frames)>=5 or any(f.original==raw for f in frames):
            return []
        actor = condition = ""
        excluded = _EXCLUSION.fullmatch(raw)
        event = _TRIGGER.fullmatch(raw)
        subject = _ACTOR.fullmatch(raw)
        if excluded and frames:
            action = excluded[1]
            if any(action in f.text for f in frames):
                return []
        else:
            if event:
                actor, action = event.groups()
                condition = raw[:-len(action)].strip()
            elif subject and (subject[2]=="만" and " " in subject[3] and not subject[3].endswith("해 주세요") or frames or re.search(r"하면 |할 때 |한 뒤 |할 경우 ",raw)):
                actor, action = subject[1], subject[3]
            elif frames and re.search(r"하면 |이상 |이하 |이내 |미만 |할 때 |초과 |(?:한|된) .+도 ",raw):
                action = raw
            else:
                return []
            if raw.endswith("해 주세요") and _OPERATION.search(raw[:-5]):
                clause = raw[:-5]+"합니다"
            if len(action)<4 or not re.search(r"(?:[가-힣]다|[가-힣]니다)$",clause):
                return []
            if not condition:
                condition = re.split(r"(?<=하면) |(?<=할 때) |(?<=경우) ",action)[0]
                if condition==action:
                    condition = ""
        frames.append(Frame(source,raw,actor,action,condition,tuple(_LIMIT.findall(raw)),
                            bool(excluded),clause+"."))
    return frames


def append_scope(wire,proof):
    """A separate explicit addition may not revive an excluded or duplicate feature."""
    from app.consult_intent import grams
    request = wire.payload.brief.strip()
    addition = re.fullmatch(r"(?:새 기능|추가 기능|요구사항 추가|추가 요청)\s*[:：]\s*(.+)",request)
    if not addition:
        return None
    frames = extract(addition[1],proof)
    if not frames or any(f.excluded for f in frames):
        return []
    for item in wire.payload.known_items:
        if any(item.title in f.action or item.text in f.text or
               len(grams(item.text)&grams(f.action)) >= .6*max(1,len(grams(f.action))) for f in frames):
            return []
    return [f.card(wire.context.draft_id) for f in frames]


def access_revision(wire, answers, quotes):
    from app.scope_revision import answer_edit
    return answer_edit(wire, answers, quotes, extract)


def ground(wire, source, result):
    shown = _ground(wire, source, result)
    items = [polish_initial_item(i, wire.payload.brief, source)
             for i in shown.result.suggested_items]
    updates = {"suggested_items": items}
    questions = concise_initial_questions(items, shown.result.questions, source)
    if len(questions) != len(shown.result.questions):
        updates.update(questions=questions, unresolved_topics=[q.question for q in questions])
    return shown.model_copy(update={"result": shown.result.model_copy(update=updates)})


# Only remove unscoped invitations for more detail. A number, role, exception
# or specific subject takes the question outside this grammar.
_OPTIONAL_DETAIL = re.compile(
    r"(?:그밖에|그외에|혹시|이외에)?(?:더|추가로|추가적인|추가)?"
    r"(?:원하는|원하시는|필요한|필요하신|넣고싶은|알려주실|요청하실|말씀하실)?"
    r"(?:기능|작업|내용|조건|사항|요구사항|요청사항|것|점)(?:이|가|은|는)?"
    r"(?:더|따로|추가로)?(?:있나요|있으신가요|있을까요|있으실까요|무엇인가요|뭔가요)[?？.]?"
)


def concise_initial_questions(items, questions, source):
    if not items or any(i.state != "KNOWN" or i.source_ids != [source] for i in items):
        return questions
    kept = []
    for q in questions:
        compact = re.sub(r"\s+", "", q.question)
        if (not q.related_item_ids and _OPTIONAL_DETAIL.fullmatch(compact)
                and re.search(r"추가|더|그밖에|그외에|이외에", compact)):
            continue
        kept.append(q)
    return kept


def _ground(wire, source, result):
    frames = extract(wire.payload.brief.strip(),source)
    if not frames:
        return result
    cards = [f.card(wire.context.draft_id) for f in frames]
    if all(any(a.text==b.text and a.state==b.state and a.source_ids==b.source_ids
               for a in result.result.suggested_items) for b in cards) and len(cards)==len(result.result.suggested_items):
        return result
    # Unrelated generated questions refer to discarded proposal IDs. Keep commercial questions.
    questions = [q for q in result.result.questions if not q.related_item_ids
                 and re.search(r"예산|납기|희망 완료",q.question)]
    body = result.result.model_copy(update=dict(suggested_items=cards,
           excluded_item_keys=[c.item_key for c in cards if c.state=="EXCLUDED"],
           questions=questions,unresolved_topics=[q.question for q in questions]))
    return result.model_copy(update=dict(result=body,used_source_ids=[source]))


def polish_initial_item(item, brief, source):
    """Limit copy edits to initial suggestions backed by one brief."""
    if item.state != "KNOWN" or item.source_ids != [source]:
        return item
    title = item.title.replace("남은량", "남은 수량")
    text = item.text.replace("기록이 기록됩니다", "기록을 남깁니다")
    clause = re.split(r"[.!?\n]", brief.strip().rstrip(".!"))[-1].strip()
    # Do not carry a problematic current channel into the requested self-service action.
    goal = re.fullmatch(r"([가-힣 ]{1,24}?(?:이|가))\s+직접\s+([가-힣]{2,12})하게 하고 싶어요", clause)
    if (goal and "전화로" in text and "전화로" in brief[:-len(clause)]
            and re.fullmatch(r"[^.!?]{1,85}전화로[^.!?]{1,60}(?:겹쳐요|어려워요|불편해요)\.\s*" + re.escape(clause) + r"\.?", brief.strip())
            and goal[2] in text and goal[1] in text and "직접" in text
            and not re.search(r"\d|제외|금지|만\s|않|안\s|대신|유지|필수|말고", brief)):
        title = f"{goal[1]} 직접 {goal[2]}"
        text = f"{goal[1]} 직접 {goal[2]}할 수 있습니다."
    direct = re.fullmatch(r"([가-힣A-Za-z0-9 ]{1,28}?로)\s+([가-힣]{2,10})하면\s*(?:바로바로|바로|즉시)\s*([가-힣]{2,14}화)\s*되는\s*(?:거|것을)\s*원해(?:요)?", clause)
    if direct and text.rstrip(".!") == clause and not re.search(r"금지|제외|않|안\s|말고|취소", clause):
        channel, action, effect = direct.groups()
        title = f"{channel} {action} 시 즉시 {effect}"
        text = f"{channel} {action}하면 즉시 {effect}됩니다."
    return item.model_copy(update={"title": title, "text": text})
