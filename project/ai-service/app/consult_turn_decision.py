"""Resolve an authenticated turn without making the brief's wording a precondition.

None is an unsupported indexed turn (leave existing handling alone). An empty
list is a final refusal. Only a parser that did not vote can delegate.
"""
import re
from time import monotonic

from app.consult_bound_turn import candidate
from app.consult_explicit_decision import UNSAFE_REPLY, has_explicit_decision
from app.consult_intent import DANGER
from app.consult_linked_proposal import read_decision
from app.consult_operands import UNSAFE
from app.consult_reply_binding import bind
from app.consult_response_link import linked_decision
from app.consult_single_slot import resolve_slot
from app.consult_surface_check import readable


# A prompt for an entire new request has no earlier proposition to bind.
_OPEN = re.compile(
    r"(?:어떤|무슨|원하는|필요한) (?:기능|동작|일|서비스|작업|내용|상황|부분)|"
    r"누가 어떤|어떤 점|불편|어려운 점|무엇을 (?:원|도와|만들)|어떻게 사용|"
    r"(?:이|그|저|해당|그런|이런) (?:부분|동작|기능|항목|작업|내용|것)(?:[은는을를이가]|에|도|만|\s)")
_UNRESOLVED = re.compile(
    r"잘 모르|아니면|또는|혹은|다른 (?:건|것)|지금은 몰라|아무거나|그쪽|그거|그걸|"
    r"둘 다|두 가지 다|정확하지|(?:아니요|네)[,. ]+(?:아니요|네)")
_CHOICE = re.compile(r"아니면|또는|혹은|어느 쪽|어느 것|중에서|둘 중")
_OPERAND = re.compile(r"(?:^|\s)[가-힣A-Za-z0-9]{2,18}?(?:은|는|을|를|도|이|가|에|에서|에게|한테|마다|만)\s")
_SCOPE = re.compile(r"동시에|한 번에|한 사람당|각각|본인|직접|(?<!\w)서로|(?<!\w)[가-힣]{2,10}(?:마다|당)(?!\w)")
_RECIPIENT = re.compile(r"^([가-힣]{2,12}(?: [가-힣]{2,12}){0,2}?)(?:에게|한테)(만|도)?(?=\s|요|[.!。]|$)")
_THEN = re.compile(r"(?<!\w)([가-힣]{2,12}?)(?:하고|하며|한 뒤|한 후|한 다음|하면서)(?=\s|,)")
_FINAL = re.compile(r"(?<!\w)([가-힣]{2,12}?)(?:합니다|됩니다|할 수 있습니다)(?=[.]|$)")


def _indexed_detail(q, a):
    """Additional recovery is only for a single concrete question.

    Keep new requests, ambiguous references and corrections with the dedicated
    intake and conflict handlers, even if the model could write fluent prose.
    """
    return (5 <= len(q) <= 160 and 2 <= len(a) <= 140
            and not _OPEN.search(q) and not _UNRESOLVED.search(a)
            and _OPERAND.search(q) and q.endswith(("요", "죠", "까"))
            and not re.search(r"[?？\r\n]|어느 쪽인지|다른 조건", q))


def _validated(rows, question, answer):
    """Keep a compound decision atomic. A verbatim answer is not a requirement."""
    if not rows:
        return []
    source = question + " " + answer
    for title, text, state, kind in rows:
        if (state not in {"KNOWN", "UNDECIDED", "EXCLUDED"} or kind not in {"FEATURE", "CONDITION"}
                or not readable(title, text, source)
                or any(v.strip(".?!？ 。") == answer.strip(".?!？ 。") for v in (title, text))):
            return []
    return rows


def _generated(rows, question, answer):
    """Check the combined text, so separate choices can share a subject."""
    if not _validated(rows, question, answer):
        return []
    source = question + " " + answer
    body = " ".join(text for _, text, _, _ in rows)
    steps = _THEN.findall(body)
    if steps and (not _THEN.search(source)
                  or any(step not in source for step in steps + _FINAL.findall(body))):
        return []
    if any(term not in body for term in _SCOPE.findall(source)):
        return []
    recipient = _RECIPIENT.match(answer)
    if recipient:
        who, restriction = recipient.groups()
        # A role may be qualified by several words. Its last noun alone
        # can inadvertently grant access to a larger group.
        if who + "에게" + (restriction or "") not in body.replace("한테", "에게"):
            return []
    return rows


def recorded_fields(question, answer):
    """Only record a positive list of field names, not inferred mandatory fields."""
    if not re.search(r"어떤 항목을 기록|적는 항목 중 .*남겨야|어떤 정보를 입력", question):
        return []
    match = re.fullmatch(
        r"([가-힣A-Za-z ]{1,20}(?:\s*[,·]\s*[가-힣A-Za-z ]{1,20}){1,5}?)"
        r"(만|을|를)\s*(?:남겨|기록해|저장해|입력하게 해)\s*주세요[.]?", answer)
    if not match or re.search(r"제외|대신|빼|말고|보류|미정|아니|안 돼|하지|않|삭제|취소해|정정|무시|이전|혹은|또는|비밀번호|주민번호", answer):
        return []
    fields = [v.strip() for v in re.split("[,·]", match[1])]
    if not all(fields) or len(set(fields)) != len(fields):
        return []
    body = "기록할 항목은 " + ", ".join(fields) + ("만으로 한정합니다." if match[2] == "만" else "입니다.")
    return _validated([("기록 항목", body, "KNOWN", "CONDITION")], question, answer)


def decide_turn(model, question, answer, brief, *, indexed=False):
    """Select one interpreter for the question and consume at most one vote."""
    if not isinstance(question, str) or not isinstance(answer, str):
        return None
    dialogue = getattr(model, "open_dialogue", False)
    if not dialogue:
        linked = linked_decision(model, question, answer)
        return [linked] if linked else []
    q, a = question.strip().rstrip("?？"), answer.strip()
    if (not q or not a or len(q) > 180 or len(a) > 175
            or any(pattern.search(q + " " + a) for pattern in (UNSAFE_REPLY, DANGER, UNSAFE))):
        return None
    if fields := recorded_fields(q, a):
        return fields
    # Typed propositions and compound decisions already have a source-bound
    # renderer. Use it on both paths, without asking for a paraphrase first.
    typed = has_explicit_decision(q, a) or candidate(q, a)
    # Parse only positive, complete intervals. Never infer inclusion from "to".
    if not re.search(r"제외|않|금지|말고|취소|삭제|이전|이후", q+a):
        if (re.search(r"검색|조회|기간",q) and re.search(r"검색|조회",brief or "")
                and re.fullmatch(r"(?:(?:시작일(?:부터|과) 종료일(?:까지| 사이)(?:의 기록만)?(?: 조회합니다| 검색하고| 보여 주세요)?[.,]?\s*)?)(?:시작일과 종료일을|양쪽 날짜(?:도|를)?)\s*(?:모두\s*)?포함(?:해 주세요|해요|합니다)[.]?",a)):
            return _validated([("조회 기간의 범위","시작일부터 종료일까지의 기록을 조회합니다. 시작일과 종료일에 해당하는 기록도 포함합니다.","KNOWN","CONDITION")],question,answer)
        if (re.search(r"정렬|순서",q) and re.search(r"조회|목록|검색",brief or "")
                and re.fullmatch(r"등록 (?:시각|시간)이 (?:늦은|최근인) (?:순|순서)으로 보여 주세요[.]?",a)):
            return _validated([("등록 시각순 정렬","목록은 등록 시각이 늦은 항목부터 표시합니다.","KNOWN","CONDITION")],question,answer)
    if indexed and not typed and not _indexed_detail(q, a):
        return None
    if monotonic() + 3 >= getattr(model, "deadline", 0):
        return []
    # A closed, one-sided threshold with a matching explicit boundary.
    # Reject ambiguous comparators, additional actions and inconsistent equality.
    if re.search(r"경고|알림", q) and not re.search(r"않|제외|금지|취소|말아", q):
        bound = re.fullmatch(
            r"([0-9]{1,9})(?:을|를)?\s*(초과|미만)(?:일)? 때만 화면에 (경고|알림)(?:해요|[을를] 표시해 주세요)\.\s*"
            r"같은 값(?:은 제외합니다|일 때는 띄우지 마세요)[.]?", a)
        if bound:
            number, op, event = bound.groups()
            particle = "를" if event == "경고" else "을"
            body = f"입력값이 {number} {op}일 때만 화면에 {event}{particle} 표시합니다. 경계값은 제외합니다."
            return _validated([(event + " 표시 조건", body, "KNOWN", "CONDITION")], question, answer)
    if not typed:
        slot = resolve_slot(model, question, answer, brief)
        if slot is not None:
            return _validated(slot, question, answer)
    linked = linked_decision(model, question, answer, defer_open=True)
    if linked is not NotImplemented:
        return _validated([linked] if linked else [], question, answer)
    # A choice must cite the selected alternative and omit the other one.
    # The generic binder handles exact conditions, compound answers and
    # deferrals with a constrained quote for each part, in source order.
    if not typed and _CHOICE.search(q) and not re.search(r"[?？]", a):
        row = read_decision(model, question, answer)
        return _generated([row] if row else [], question, answer)
    rows = bind(model, question, answer)
    return _validated(rows, question, answer) if typed else _generated(rows, question, answer)
