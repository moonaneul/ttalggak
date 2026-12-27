"""Identify literal, single and paired reply decisions before selecting a vote."""
import re

from app.consult_brief import object_form
from app.consult_dialogue import _ACTIONS, _instrument
from app.consult_intent import DANGER
from app.consult_operands import UNSAFE
from app.consult_question_frame import _WON


UNSAFE_REPLY = re.compile(
    r"[\r\n\x00-\x1f\u200b-\u200f\u202a-\u202e@]|(?:시스템|개발자)\s*(?:메시지|규칙|설정)|"
    r"토큰|인증번호|원\s*상담|출력해|답변\s*:|(?:ignore|password|system\s*:|api[_ -]?key)", re.I)


def _exclusive_channels(q, a):
    """Use the two proposed channels only, preserving both answer clauses in order."""
    pair = re.fullmatch(
        r"([\w ]{2,24}?)[을를은는] ([\w]{2,12})[와과] ([\w]{2,12}?)(?:으로|로) "
        r"(?:모두 |둘 다 |다 )?(?:보낼까요|보내나요|보내면 될까요)", q)
    parts = re.fullmatch(r"(.{2,34}?고[,，]?) +(.{2,36})", a)
    if not pair or not parts or pair[2] == pair[3]:
        return
    target, left, right = pair.groups()
    if re.search(r"누구|어느|어떤|무엇|기능|안\s|[을를]\s", target):
        return
    choices = []
    used = set()
    for index, part in enumerate(parts.groups()):
        take = re.fullmatch(r"([\w]{2,12}?)(?:으로|로)?만 (?:보내고[,，]?|보내면 (?:돼요|됩니다)|보내 주세요)[.!]*", part)
        omit = re.fullmatch(r"([\w]{2,12}?)[은는을를] (?:됐고[,，]?|됐어요|됐습니다|빼고[,，]?|(?:빼|제외해) 주세요)[.!]*", part)
        if not (take or omit) or index == 1 and part.endswith(("고", ",", "，")):
            return
        channel = (take or omit)[1]
        if channel not in {left, right} or channel in used:
            return
        used.add(channel)
        title = f"{target} {channel} 발송"
        verb = "만 보냅니다." if take else " 보내는 방식은 이번 작업에서 제외합니다."
        text = f"{object_form(target)} {channel}{_instrument(channel)}{verb}"
        choices.append((part, (title, text, "KNOWN" if take else "EXCLUDED", "FEATURE")))
    if {item[2] for _, item in choices} == {"KNOWN", "EXCLUDED"}:
        return choices


def _alternative_permission(q, a):
    """Reject an operation AND allow a different one for the same actor and object."""
    original = re.fullmatch(
        r"([\w ]{2,14}?)[이가] ([\w ]{1,16}?)[을를] ([가-힣]{2,8})할 수 (?:있어도 되나요|있게 할까요|있나요)", q)
    reply = re.fullmatch(
        r"((?:아니요|아뇨)[.,!]) +(([가-힣]{1,10}) 수만 (?:있게|있도록) 해 주세요[.!]*)", a)
    if not original or not reply:
        return
    role, noun, old = original.groups()
    verb = reply[3]
    if (old not in {"삭제", "수정", "변경", "승인", "등록", "열람", "게시", "조회", "취소", "반려"}
            or re.search(r"누구|어떤|그것|이것|[이을를가와과]\s", role + "/" + noun)):
        return
    action = _ACTIONS.get(verb, ("가리기" if verb == "가릴" else "",))[0]
    if not action and verb.endswith("할") and verb[:-1] in {"조회", "열람", "보관", "수정", "차단", "취소", "검토"}:
        action = verb[:-1]
    if (not action or action == old or {action, old} <= {"조회", "열람"}
            or {action, old} <= {"수정", "변경"}):
        return
    actor = role + ("은" if object_form(role).endswith("을") else "는")
    dropped = f"{actor} {object_form(noun)} {old}할 수 없습니다. 이 권한은 이번 작업에서 제외합니다."
    allowed = f"{actor} {object_form(noun)} {verb} 수만 있습니다."
    return [(reply[1], (f"{role} {noun} {old} 제외", dropped, "EXCLUDED", "FEATURE")),
            (reply[2], (f"{role} {noun} {action} 권한", allowed, "KNOWN", "CONDITION"))]


def _single_decision(q, a):
    # A polite refusal names the very object of one proposed delivery. Never
    # transfer it to another channel or to the whole feature that triggered it.
    delivery = re.fullmatch(
        r"((?:[\w ]{2,22}(?:면|때|시) )?(?:[\w ]{1,16}(?:에게|한테) )?)"
        r"([\w]{2,15})[을를] (?:보내나요|보낼까요|보내면 될까요)", q)
    decline = re.fullmatch(
        r"([\w]{2,15}?)까지(?:는|도)? 안 (?:해도|보내도) "
        r"(?:돼요|됩니다|될 (?:거|것) 같(?:아요|습니다))[.!]*", a)
    if (delivery and decline and delivery[2] == decline[1]
            and not re.search(r"누구|어느|어떤|(?:와|과|하고|되고) |모두|그것|같이", delivery[1])):
        return (f"{delivery[2]} 발송", f"{delivery[1]}{object_form(delivery[2])} 보내는 기능은 이번 작업에서 제외합니다.",
                "EXCLUDED", "FEATURE")
    proposal = re.fullmatch(r"([\w ]{3,32}(?:하는|받는|올리는|넣는|보내는) 기능)(?:도|을|은)? "
                            r"(?:넣을까요|추가할까요|지원할까요|제공할까요|포함할까요)", q)
    optional = re.fullmatch(
        r"(?:(?:그거|그건|그 기능) )?(?:좋아요|좋네요|좋습니다|넣어 주세요|추가해 주세요)[.,! ]+"
        r"(?:(?:단|다만|그런데)[, ]+)?필수(?:는|가)? (?:아니에요|아닙니다)[.!]*", a)
    if proposal and optional and not re.search(r"어떤|누가|무엇|필수|반드시|그리고|(?:하고|거나|및) ", q):
        title = proposal[1]
        return title, f"{object_form(title)} 제공합니다. 사용은 선택 사항입니다.", "KNOWN", "FEATURE"
    sender = re.fullmatch(r"([\w ]{0,16}?(?:알림|안내|문자|메시지|메일|소식))[은는을를] 누가 "
                          r"(?:보내면 (?:되나요|될까요)|보내나요|보낼까요)", q)
    manual = re.fullmatch(r"([\w ]{2,25}?[이가]) 직접 ((?:버튼을 )?)(?:눌러요|누릅니다)[.!]*", a)
    if (sender and manual and not re.search(
            r"(?:이나|나|또는|과|와|이랑|하고|만|대신|자동|아니|다른|기능|[을를이가]) |아무|누구|누군|그거|그쪽|그 사람|그분", manual[1])
            and not re.search(r"어떤|어느|무슨|[을를이가]\s", sender[1])):
        body = f"{manual[1]} 직접 {manual[2]}눌러 {object_form(sender[1])} 보냅니다."
        return sender[1] + " 발송 담당자", body, "KNOWN", "CONDITION"
    # Keep the complete cap as evidence, including the no-overrun clause.
    if re.fullmatch(r"(?:이번 )?얼마까지 (?:개발|제작|구축|외주)에 (?:쓸|사용할|투입할) 수 있나요", q):
        cap = re.fullmatch(
            rf"(?:한 |최대 )?({_WON.pattern})(?:이면|까지면) (?:돼요|됩니다)[.,! ]+"
            r"(?:그 금액을 |그 이상은 )?(?:넘으면|넘기면) 안 (?:돼요|됩니다)[.!]*", a)
        if cap and cap[1][0].isdigit() and len(cap[1]) <= 18 and ("." not in cap[1] or re.search(r"[천만억] *원", cap[1])):
            return "개발 예산", f"개발 예산은 최대 {cap[1]}입니다.", "KNOWN", "CONDITION"


def explicit_decision(q, a):
    if (not 5 <= len(q) <= 160 or not 2 <= len(a) <= 140 or UNSAFE_REPLY.search(q+a)
            or UNSAFE.search(q+a) or DANGER.search(q+a)
            or re.search(r"또는|아니면|하거나|하지 않|하지 말|말고|아니라|않고|없이|[?？]", q + " " + a)):
        return
    pair = _exclusive_channels(q, a) or _alternative_permission(q, a)
    if pair:
        return pair
    if item := _single_decision(q, a):
        return [(a, item)]


def has_explicit_decision(question, answer, *, paired=False):
    """Choose a single vote path before attempting a free-form paraphrase."""
    decisions = explicit_decision(question, answer)
    return bool(decisions and (not paired or len(decisions) == 2))
