"""Decisions that require a verified question. No proposal is inferred from the reply alone."""
from dataclasses import dataclass
import re

from app.consult_brief import object_form
from app.consult_followup import Reply


_YES = r"(?:네+|예+|넵|응|좋아요|맞아요)[,.!，]*"
_NO = r"(?:아뇨|아니요|아니오)[,.!，]*"
_REFERENT = r"(?:(?:그건|그것은|그부분은|그기능은|그거는|그건요)[,.，]?)?"
_INCLUDE = r"(?:(?:가능하|이용할수있|할수있)(?:게|도록)해|지원해|허용해|넣어|추가해|포함해)(?:주세요|줘요|주시면좋겠어요)"
_OMIT = r"(?:필요(?:가|는)?없(?:어요|습니다)|불필요(?:해요|합니다)|빼(?:주세요|요)|제외(?:해(?:주세요|줘요)|합니다|할게요))"
_AFTER = re.compile(
    _REFERENT + r"(?:일단|우선|아직)?[가-힣]{0,12}?(?:회의|협의|검토|논의|상의|테스트|확인|시연|사용)"
    r"(?:를|을)?(?:하고|해보고|(?:마친|끝낸|한|해본|가끝난|이끝난)?(?:다음에?|뒤에?|후에?))"
    r"(?:다시|나중에)?(?:정|결정|확정|선택)(?:할게요|하겠습니다|하려고요|해야해요|해야합니다)"
)
_ECHO = re.compile(
    rf"(?P<prefix>{_YES}|{_NO}){_REFERENT}(?P<name>[\w]{{2,28}}?)(?:기능)?[은는을를]"
    rf"(?:(?P<yes>{_INCLUDE}|필요(?:해요|합니다))|(?P<no>{_OMIT}))"
)


def decision(compact, action_name):
    """Resolve elaborated votes only when a repeated action matches the saved question."""
    text = compact.rstrip(".!~。")
    if not text or len(text) > 50:
        return None
    if _AFTER.fullmatch(text) and not re.search(r"제외|빼고|말고|추가|안해|않|필수|포함|미포함", text):
        return "DEFER"
    if re.fullmatch(rf"(?:{_YES})?{_REFERENT}{_INCLUDE}", text):
        return "YES"
    if re.fullmatch(rf"(?:{_NO})?{_REFERENT}{_OMIT}", text):
        return "NO"
    if echo := _ECHO.fullmatch(text):
        positive = bool(echo["yes"])
        if positive != bool(re.fullmatch(_YES, echo["prefix"])):
            return "AMBIGUOUS"
        # A matching word somewhere in the question is insufficient. A user
        # can accept a view and refuse an export of the very same document.
        name = echo["name"]
        words = action_name.split()
        candidates = {"".join(words[index:]) for index in range(len(words))}
        if words and words[-1] == "발송":
            candidates.update("".join(words[index:-1]) for index in range(len(words) - 1))
        if name not in candidates:
            return "AMBIGUOUS"
        return "YES" if positive else "NO"
    return None


# An either/or question about obligation requires a named choice. Yes/no
# resolves only a single predicate. Input optionality never removes the field.
_CHOICE = r"(필수|선택|의무)(?:\s*(?:사항|항목))?"
_END = r"(?:인가요|입니까|일까요|으로\s*할까요|로\s*할까요)"
_FIELD = re.compile(
    rf"([\w ]{{1,40}}?)[은는이가]\s*{_CHOICE}{_END}"
    rf"(?:\s*[,，?]?\s*(?:아니면|또는|혹은)?\s*{_CHOICE}{_END})?"
)
_VERB = re.compile(r"(.+?)(?:을|를)?\s*(입력|작성|첨부|업로드|기재|제출|선택|등록)")
_CHOICE_REPLY = re.compile(
    rf"(?:{_YES}|{_NO})?{_REFERENT}(필수|선택|의무)(?:사항|항목)?(?:으로|로)?"
    r"(?:요|이요|이에요|예요|입니다|해줘요|해주세요|할게요|하겠습니다|부탁해요)?"
)
_AMBIGUOUS_FIELD = re.compile(
    r"[,?!/]|또는|아니면|혹은|거나|그리고|하고\s|및\s|[와과]\s|[을를]\s|[은는]\s|"
    r"(?:안|못|그|어떤|어느|무슨|여러|두)\s|않|제외|말고|없이|없어|무시|명령|지시|"
    r"^(?:해당\s*)?(?:내용|항목|정보|대상|값|기능|필드|이것|그것|무엇|누구)$"
)


@dataclass(frozen=True)
class FieldQuestion:
    subject: str
    action: str
    first_required: bool
    alternatives: bool

    @classmethod
    def parse(cls, label):
        match = _FIELD.fullmatch(label)
        if not match:
            return None
        subject, first, second = match.groups()
        if second and (first == "선택") == (second == "선택"):
            return None
        verb = _VERB.fullmatch(subject)
        if verb:
            subject, action = verb.groups()
        else:
            # Without an explicit verb, only a named field implies data entry.
            if not re.search(r"(?:이름|성명|명칭|번호|연락처|주소|이메일|메일|날짜|일자|시각|시간|"
                             r"메모|비고|문구|소속|직급|직함|직책|부서|직업|나이|생년월일|제목|사유|설명|금액|수량)$", subject):
                return None
            action = "입력"
        subject = subject.strip()
        if not subject or _AMBIGUOUS_FIELD.search(subject):
            return None
        return cls(subject, action, first != "선택", bool(second))

    def resolve(self, compact, *, yes, no, pending):
        answer = compact.rstrip(".!~。")
        target = object_form(self.subject)
        title = f"{self.subject} {self.action} 조건"
        if pending:
            return Reply(title, f"{target} 반드시 {self.action}해야 할지는 아직 정해지지 않았습니다.",
                         state="UNDECIDED")
        if choice := _CHOICE_REPLY.fullmatch(answer):
            required = choice[1] != "선택"
        elif re.fullmatch(r"(?:필수(?:는|가)?아(?:니에요|닙니다)|없어도(?:돼요|됩니다))", answer):
            required = False
        elif not self.alternatives and yes != no:
            required = self.first_required == yes
        else:
            return None
        if required:
            return Reply(title, f"{target} 반드시 {self.action}해야 합니다.")
        return Reply(title, f"{target} 선택적으로 {self.action}할 수 있으며, {self.action}하지 않아도 진행할 수 있습니다.")


def needs_context(answer, *, commercial=False):
    """Fail closed on a short fragment, but leave self-contained requests to normal extraction."""
    text = answer.strip().rstrip(".!~。")
    if len(text) > 72:
        return False
    if commercial and re.search(r"\d[\d,.]*\s*(?:(?:억|천|만)?\s*원|년|월|일|달|개월|주)|"
                                r"\d{4}[-./]\d{1,2}[-./]\d{1,2}|협의\s*(?:예정|가능|중)", text):
        return False
    if re.match(r"^(?:네+|예+|넵|응|아뇨|아니요|아니오)(?:[.!,，\s]|$)|"
                r"^(?:그건|그거|그렇게|그대로|우선은|첫째|둘째|첫\s*번째|두\s*번째)", text):
        return True
    if re.search(r"[?？]|\b(?:아니면|또는|혹은)\b|(?:말고|아니라|정정|고민|미정|보류|나중에|결정할)", text):
        return True
    # A named standalone exclusion or an explicit action with its own
    # operands still belongs to the ordinary brief/answer precedence logic.
    if re.fullmatch(r"[\w ]{2,38}?[은는을를]\s*(?:제외합니다|빼\s*주세요|제외해\s*주세요)", text):
        return False
    if re.search(r"[.!。]\s*\S", text):
        return True
    operand = re.search(r"[\w]+(?:을|를|에게|에서|마다|하면|되면|까지)\s+", text)
    predicate = re.search(r"(?:합니다|습니다|됩니다|주세요|싶어요|원해요|좋겠어요|필요해요|"
                          r"할게요|하도록 해요|해야 해요|할 수 있어요)$", text)
    return not (operand and predicate)
