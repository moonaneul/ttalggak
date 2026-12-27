"""Resolve one missing value on the indexed path using a single local vote.

The author of the question supplies the operation and object. Only an
authenticated answer can supply its recipient, exclusive actor, file type or
time-scoped upper bound. Unsupported forms stay on the existing path.
"""
import re
from time import monotonic

from app.consult_brief import object_form
from app.consult_explicit_decision import UNSAFE_REPLY
from app.consult_followup import AMBIGUOUS
from app.consult_intent import DANGER
from app.consult_operands import UNSAFE
from app.consult_question_frame import _PROMPT, _evidence_schema
from app.consult_surface_check import readable

_OBJECT = r"([가-힣]{1,12}(?: [가-힣]{1,12}){0,2})"
_ROLE = (r"((?:[가-힣]{1,8} )?[가-힣]{0,8}?"
         r"(?:선생님|교사|직원|회원|학생|관리자|담당자|작성자|등록자|신청자|예약자|검수자|책임자|"
         r"구매자|판매자|참가자|운영자|보호자|대표|팀장|점장|반장|고객|본인|기사|강사))")
_ACTION = r"(수정|변경|삭제|승인|등록|조회|열람|취소|확인|다운로드)"
_REJECT = re.compile(
    r"아니|아뇨|대신|다른|않|(?<!\w)안\s|못\s|없이|없어|확정 전|조건|제외|금지|불가|나중|말고|"
    r"보류|아직|다만|정정|아닌|아무|모든|전체|정하|미정|모르|이후|부터|혹시|그거|거기|"
    r"언제|어느|얼마|예외|각각|한데|(?<!결)[과와]\s|(?:이며|이면|거나|하고|이랑|랑|이나)\s")
_PRIOR_RULE = re.compile(
    r"권한|제외|금지|마세요|말아|않|안\s*돼|최대|최소|까지만|보류|빼\s*주|없어야|필요\s*없|"
    r"누구나|누구든|모두|[가-힣]만\s|[0-9]+\s*(?:건|명|회|장|개|팀|대|권)")
_RECIPIENT = r"누구(?:에게|한테)만"
_ADDRESS = re.compile(
    _OBJECT + r"[은는을를] 누구(?:에게|한테)(?:만)? (?:보낼|전송할|발송할)까요")
_TARGET = re.compile(
    r"(?:(그|해당) )?(?:([가-힣]{1,12}?)((?:을|를)?) "
    r"(맡긴|제출한|요청한|등록한|신청한|예약한|구매한|접수한|작성한|주문한) )?"
    r"((?:[가-힣]{1,8} )?(?:손님|고객|직원|담당자|회원|작성자|신청자|구매자|판매자|"
    r"기사|보호자|강사|학생|수강생|참가자|예약자|대표|교사|선생님|관리자))"
    r"(?:에게|한테)만(?:요|이요|입니다| 보내 주세요| 보내면 돼요| 발송해 주세요)?")
_DURATION = re.compile(
    r"(하루에|일주일에|한 달에|한 번에|한 사람당|한 명당|회원당|주문당|건당) "
    r"(?:최대 )?([1-9]\d{0,4})\s*(건|명|회|장|개|팀|대|권)까지(?:만)?(?:요|입니다|예요|이요)?")
_FORMAT = re.compile(r"(PDF|CSV|XLSX?|TXT|엑셀|HWPX?)(?: 파일)?(?:으로|로) "
                     r"((?:저장하|내보내)면 (?:돼요|됩니다)|(?:저장해|내보내)(?: 주세요|요))", re.I)


def _phrase(value):
    return not re.search(r"누구|누가|어디|어떤|몇|무엇|^그 |^이 |^저 |^그런 |^이런 |"
                         r"(?:[은는을를이가]|에게|으로|한테|까지|만|도|및|당|에|마다) ", value)


def _addressed(q, a, brief):
    """Preserve the entire relative clause. Never infer a new delivery channel."""
    request, target = _ADDRESS.fullmatch(q), _TARGET.fullmatch(a)
    if not request or not target or not _phrase(request[1]):
        return
    name = request[1]
    marker, obj, case, verb, role = target.groups()
    if (not brief or name not in brief or re.search(r"에게|한테|수신자|수신 대상|발송 대상|께만", brief)
            or not _phrase(role) or (marker and not obj)
            or re.search(r"(?:나|및|도|만|그|저|한|받은|인|된|하는|했던|새로운) ", role)
            or obj and (not _phrase(obj) or obj in {"그", "이", "저", "다른"}
                        or case and object_form(obj) != obj + case)):
        return
    person = role
    if obj:
        person = ("해당 " if marker else "") + f"{object_form(obj)} {verb} {role}"
    return name + " 발송 대상", f"{object_form(name)} {person}에게만 보냅니다."


def _proposal(q, a):
    request = (re.fullmatch(_RECIPIENT + " " + _OBJECT + r"[을를] 보낼까요", q)
               or re.fullmatch(_OBJECT + r"[을를] " + _RECIPIENT + " 보낼까요", q))
    if request:
        role = re.fullmatch(_ROLE + r"(?:에게|한테)만(?:요|이요|입니다| 보내 주세요| 보내면 돼요)?", a)
        if role and _phrase(request[1]) and _phrase(role[1]):
            return (request[1] + " 발송 대상", f"{object_form(request[1])} {role[1]}에게만 보냅니다.")
    suffix = r" 권한[은을] 누구(?:에게|한테) (?:줄까요|있나요|부여할까요)"
    permission = (re.fullmatch(_OBJECT + " " + _ACTION + suffix, q)
                  or re.fullmatch(_OBJECT + "[을를] " + _ACTION + "할" + suffix, q))
    if permission and _phrase(permission[1]):
        name, action = permission.groups()
        actor = re.fullmatch(_ROLE + "만 " + action + r"할 수 (?:있어요|있습니다|있게 해 주세요)", a)
        if actor and _phrase(actor[1]):
            return (f"{name} {action} 권한", f"{actor[1]}만 {object_form(name)} {action}할 수 있습니다.")
    export = re.fullmatch(_OBJECT + r"[을를] (?:어디로|어떤 형식으로|무슨 파일로) 내보낼까요", q)
    fmt = _FORMAT.fullmatch(a)
    if export and fmt and _phrase(export[1]):
        verb = "저장" if fmt[2].startswith("저장") else "내보내기"
        return (f"{export[1]} {verb}", f"{object_form(export[1])} {fmt[1]} 파일로 "
                + ("저장합니다." if verb == "저장" else "내보냅니다."))
    count = re.fullmatch(_OBJECT + r"[을를] (?:최대 )?몇\s*(건|명|회|장|개|팀|대|권)까지 "
                         r"(조회|등록|신청|예약|선택|첨부|저장|제출|주문|대여)할 수 (?:있나요|있을까요)", q)
    limit = _DURATION.fullmatch(a)
    if count and limit and _phrase(count[1]) and count[2] == limit[3]:
        scope, n, unit = limit.groups()
        return (f"{count[1]} {count[3]} 한도",
                f"{object_form(count[1])} {scope} 최대 {n}{unit}까지 {count[3]}할 수 있습니다.")


def _asset_readers(q, a, brief):
    """An explicit audience of a related asset leaves the shared list intact."""
    if not brief or not re.search(r"(?:목록|명단|리스트)[을를] ", brief):
        return
    ask = re.fullmatch(r"(?:각 [가-힣]{1,10}의 )?([가-힣]{2,12}(?: [가-힣]{2,12})?)"
                       r"[은는] 누가 (볼|들을|읽을|열람할) 수 있어야 하나요", q)
    if (not ask or ask[1]+"도 있어요" not in brief or not _phrase(ask[1])
            or _PRIOR_RULE.search(brief) or re.search(r"제한|비공개|열람|권한|에게|노출|공개", brief)):
        return
    role = r"([가-힣]{1,10}(?:자|팀|직원|회원|교사|단원|선생님|강사|학생|기사|감독|작가|코치))"
    reply = re.fullmatch(
        r"(?:그건 )?((?:녹음한|작성한|등록한|촬영한|녹화한|제출한|올린) [가-힣]{1,10} 본인)"
        r"(?:(?:이랑|와|과) "+role+r")?만(?:요|입니다)"
        r"(?:\. "+role+r"도 못 (들어요|봐요|읽어요))?"
        r"(?:\. (?:목록|명단|리스트)은 다른 [가-힣]{1,10}들도 그대로 봐요)?", a)
    if not reply:
        return
    owner, peer, refused, denial = reply.groups()
    if (peer and refused or refused == owner.split()[1] or re.search(r"전부|모든|전체|아무|외부|추가|또는|대신", a)
            or (denial and {"들어요":"들을", "봐요":"볼", "읽어요":"읽을"}[denial]!=ask[2])):
        return
    audience = owner + (" 및 "+peer if peer else "")
    text = f"{object_form(ask[1])} {audience}만 {ask[2]} 수 있습니다."
    if refused:
        from app.consult_predicate import particle
        text += f" {refused}{particle(refused,'은는')} {ask[2]} 수 없습니다."
    return ask[1]+" 이용 대상", text


def resolve_slot(model, question, answer, brief=""):
    """None is unsupported. An empty list is a final abstention after matching."""
    q, a = question.strip().removesuffix("?").removesuffix("？"), answer.strip()
    if not (5 <= len(q) <= 100 and 2 <= len(a) <= 80):
        return
    source = q + " " + a
    if any(pattern.search(source) for pattern in (DANGER, UNSAFE, UNSAFE_REPLY, AMBIGUOUS)):
        return
    asset = _asset_readers(q, a.removesuffix("."), brief)
    if not asset and _REJECT.search(source):
        return
    if re.search(r"누구(?:에게|한테)", q) and re.search(
            r"에게|한테|수신자|수신 대상|발송 대상|께만", brief):
        return
    proposal = asset or _proposal(q, a.removesuffix(".")) or _addressed(q, a.removesuffix("."), brief)
    if not proposal:
        return
    title, text = proposal
    # A prior access restriction or limit must be reconciled separately.
    if (_PRIOR_RULE.search(brief) or not readable(title, text, source)
            or monotonic() + 3 >= getattr(model, "deadline", 0)):
        return []
    try:
        vote = model.generate({"question": question, "answer": a}, _evidence_schema(a), _PROMPT,
                              model.port, max_tokens=142)
    except ValueError:
        return []
    if vote != {"state": "KNOWN", "quote": a}:
        return []
    return [(title, text, "KNOWN", "CONDITION")]
