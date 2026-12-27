"""Access edits are proposals. Only the Java owner may accept a versioned change."""
from dataclasses import dataclass
from enum import Enum
import re

from app.consult_requirements import BLOCK, DANGER


class Action(str, Enum):
    ADD = "ADD"
    UPDATE = "UPDATE"
    REMOVE = "REMOVE"
    EXCLUDE = "EXCLUDE"
    CLARIFY = "CLARIFY"
    NO_CHANGE = "NO_CHANGE"


@dataclass(frozen=True)
class Proposal:
    operation: Action
    target: str
    version: int
    before: str
    after: str
    evidence: tuple[str, ...]
    approved: bool = False


_PUBLIC = re.compile(r"(?P<object>[가-힣A-Za-z0-9 ]{2,42})[은는을를] (?:(?:모두|전 직원|모든 사용자|누구)에게 공개|전체 공개)합니다[.]?")
_RESTRICT = re.compile(
    r"(?:(?:앞서 말한 |기존 )?(?:전체 )?(?:공개|공유)(?: (?:대상|범위))?[은는을를] "
    r"(?:(?:취소|철회)하고 |(?:정정|변경|취소|철회)합니다[.] |바꿉니다[.] ))?"
    r"([가-힣]{2,10}(?: [가-힣]{2,10})?)만 (열람|조회)"
    r"(?:하도록 제한합니다|할 수 있습니다|할 수 있게 해 주세요|하게 해 주세요|하도록 해 주세요)[.]?(?: (.+))?")


def restrict(before, instruction):
    old = _PUBLIC.fullmatch(before.strip())
    # The request must explicitly narrow read access. Never infer write access.
    narrow = re.fullmatch(
        r"(?:전체 공개(?:를|는| 대신| 말고)? )?"
        r"([가-힣]{2,10}(?: [가-힣]{2,10})?)만 (?:볼 수 있게|보도록) "
        r"(?:변경해|바꿔|해)\s*주세요[.]?", instruction.strip())
    if narrow and not re.search(r"대신|말고|취소|철회|제외|이나|거나|하고|까지|빼고|전체|모든|전 직원|전 사용자", narrow[1]):
        instruction = narrow[1] + "만 열람할 수 있게 해 주세요"
    change = _RESTRICT.fullmatch(instruction.strip())
    if not old or not change or any(p.search(before + ' ' + instruction) for p in (DANGER, BLOCK)):
        return None
    if re.search(r"누구|그들|모두|본인들|아무|아니|제외|또는|다만|말고|미정|협의|인가|가능한|하자는|[?？]", instruction):
        return None
    if re.search(r"그리고|하고 |대신|말고|아니|제외|미정|예시|본다면|경우|라면", old[1]):
        return None
    return old[1], f"{change[1]}만 {old[1]} {change[2]} 권한을 갖습니다.", change[3]


def withdrawal(text):
    return bool(re.search(r"(?:공개|열람|조회|권한|공유).{0,16}(?:취소|철회|정정|제한|중단|금지|바꿔|변경)|"
                          r"만 (?:열람|조회|공개)|공개하지", text))


def answer_edit(wire, answers, quotes, extract):

    from app.consult_requirements import make

    previous = wire.payload.brief.strip()
    corrections = [a for a in answers if withdrawal(a["text"])]
    if not corrections or not re.search("공개|열람|조회|권한|공유", previous + ' '.join(
            i.text for i in wire.payload.known_items)):
        return None
    if wire.payload.known_items or len(answers) != 1:
        return []
    reply = corrections[0]
    proof = quotes[reply["ref"]][1]
    if not proof or not re.search(r"공개|열람|공유|권한", reply.get("question") or ""):
        return []
    result = restrict(previous, reply["text"])
    if not result:
        return []
    subject, text, rest = result
    extra = extract(rest, proof) if rest else []
    if rest and (not extra or re.search(r"공개|열람|조회|권한|공유", rest)):
        return []
    edit = Proposal(Action.UPDATE, "scope-access", wire.context.draft_version, previous,
                    text, (quotes["brief"][1], proof))
    item = make(wire.context.draft_id, edit.target, dict(title=subject+" 열람 권한",
                text=edit.after, state="KNOWN"), proof)
    return [item.model_copy(update={"source_ids": list(edit.evidence)}),
            *(e.card(wire.context.draft_id) for e in extra)]
