"""Conservative Korean question parsing. Keep source strings unchanged."""
import re


# An ordinary polite statement ending in 요 is not sufficient evidence.
QUESTION_END = re.compile(
    r"(?:나요|까요|한가요|할지요|습니까|인가요|는가요|은가요|건가요|일까요|인지요|되는지요|됩니까|입니까|"
    r"뭔가요|어떻죠|되죠|하죠|얼마죠|누구죠|언제죠|궁금합니다|궁금해요|알려\s*(?:줘요|주세요))$"
)
INTERROGATIVE = re.compile(r"누가|누구|어디|어느|언제|얼마|어떻|어떻게|어떤|무엇|무슨|몇\s*")
# Bare fragments are accepted only at the end of a span. For example,
# "기간은 언제까지" is a question, but "언제까지인지 확인했다" is a statement.
BARE_END = re.compile(
    r"(?:^|[\s은는이가을를])(?:누가|누구(?:에게|한테|까지)?|언제(?:까지)?|얼마(?:까지)?|"
    r"어디(?:까지|로|서|에)?|몇\s*(?:초|건|개|회|일|개월|년|원|퍼센트)(?:까지)?|"
    r"(?:어떤|무슨)\s*(?:형식|방식)(?:으로)?|어떻게|무엇)$"
)
PARTS = re.compile(r"[^.!?。！？\n]+[?？]?")
CONTRAST = re.compile(r"(?:이\s*아니라|가\s*아니라|이\s*아닌|가\s*아닌|말고|대신|제외하고)\s*[,，]?\s*")
NESTED_NEGATION = re.compile(
    r"(?:않|못하|불가|없|아니|아닌|안\s*(?:하|되|된)|금지|제외하지)"
    r".{0,36}?(?:않|못하|불가|없|아니|아닌|아닐|아닙|아냐|금지)"
)


# Keep the original question for the model. These forms are for matching only.
PARAGRAPH = re.compile(r"\n[ \t\r]*\n(?:[ \t\r]*\n)*")
BACK_REFERENCE = re.compile(
    r"^(?:그럼|그러면|그건|그거는|아까\s*(?:그|말한|얘기한)\s*(?:건|거)(?:은|는)?|(?:위|앞의|앞에서\s*말한|앞서\s*말한|방금\s*말한|이|그)\s*"
    r"(?:내용|사항|건|부분|항목)(?:은|는|이|가|에\s*대해서는)?)(?:\s+|[,，]\s*)"
)
# A speaker label marks a turn, not an authenticated role or a contract term.
_ROLE = r"(?:의뢰인|발주자|고객|개발자|수행자|담당자|참여자|사용자)(?:[ _-]?[A-Z0-9]{1,4})?"
_CLOCK = r"\[(?:(?:오전|오후)\s*)?(?:[01]?\d|2[0-3]):[0-5]\d\]"
SPEAKER = re.compile(
    rf"^(?:\[(?P<nick>[가-힣a-zA-Z][가-힣a-zA-Z0-9_]{{0,15}})\][ \t]*{_CLOCK}[ \t]*[:：]?[ \t]*|"
    rf"(?:{_CLOCK}[ \t]*)?(?:\[(?P<bracket>{_ROLE})\][ \t]*(?:{_CLOCK})?[ \t]*[:：]?"
    rf"|(?P<plain>{_ROLE})[ \t]*[:：])[ \t]*)"
)
CORRECTION = re.compile(
    r"^(?:아(?:뇨|니)?[,\s]+)?(?:정정(?:할게요|합니다|이요)?|오타(?:입니다)?|"
    r"잘못\s*(?:보냈어요|썼어요|적었어요))(?:[.,!，。！\s]+|$)"
)


def speaker(line):
    label = SPEAKER.match(line)
    return (label["plain"] or label["bracket"] or label["nick"]) if label else None



# Only explicit quote syntax is structural. Bare quotation marks can be
# ordinary contract language. Never interpret a quoted question as a request.
INLINE_REPLY = re.compile(r"^(?:답장|인용|↪)\s*[:：]?\s*(?:「([^「」]+)」|“([^“”]+)”|\"([^\"]+)\")\s*(.*)$")


# Optional transcript headers are untrusted text, not draft origin IDs.
MESSAGE_START = re.compile(r"(?im)^[ \t]*\[(?:messageId|id|replyTo(?:MessageId)?|threadId)\s*=")
MESSAGE_KEYS = {"messageid": "id", "id": "id", "threadid": "thread",
                "replytomessageid": "parent", "replyto": "parent"}


def linked_messages(text):
    """Parse one field in transcript order. Missing/invalid links fail closed."""
    start = MESSAGE_START.search(text)
    if not start:
        return None
    preamble = text[:start.start()].strip()
    if any(questions_in(preamble)) or any(speaker(s.strip()) for s in preamble.splitlines()):
        return []
    messages = {}
    questions = []
    for raw in text[start.start():].splitlines():
        if not raw.strip():
            continue
        header, sep, line = raw.strip().partition("]")
        line = line.strip()
        if not sep or not header.startswith("[") or not speaker(line) or not turn_text(line):
            return []
        meta = {}
        for pair in header[1:].split():
            key, _, token = pair.partition("=")
            key = MESSAGE_KEYS.get(key.lower())
            if not key or key in meta or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", token):
                return []
            meta[key] = token
        mid, parent, thread = meta.get("id"), meta.get("parent"), meta.get("thread")
        # Only backward edges to unique IDs in the same field and thread.
        if not mid or mid in messages or (parent and (parent not in messages or messages[parent][0] != thread)):
            return []
        body = turn_text(line)
        if CORRECTION.match(body) or re.match(r'^(?:[>＞↪]|(?:답장|인용)\s*[:：「“"])', body):
            return []
        messages[mid] = (thread, parent, line)
        spans = list(questions_in(line))
        if not spans:
            continue
        if len(spans) != 1 or spans[0] != line.rstrip(".!。！ "):
            return []
        # Follow the addressed branch only, skipping acknowledgements, never
        # a substantive intervening message or an unrelated chronological turn.
        context = None
        for _ in range(MAX_PRIOR_TURNS):
            if not parent:
                break
            _, parent, previous = messages[parent]
            if not ACK.fullmatch(turn_text(previous).rstrip(".!。！ ")):
                context = previous
                break
        questions.append((line, context, preamble))
    return questions


def reply_turns(text):
    """Yield (live line, quoted context). A missing reply stays empty."""
    pending = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith((">", "＞")):
            quote = line[1:].strip()
            pending = quote if pending is None else pending + "\n" + quote
            continue
        body = turn_text(line)
        inline = INLINE_REPLY.fullmatch(body)
        if inline:
            quote = next(v for v in inline.groups()[:3] if v)
            pending = quote if pending is None else pending + "\n" + quote
            line = line[:len(line)-len(body)] + inline[4].strip()
        elif re.match(r"^(?:답장|인용|↪)\s*[:：「“\"]", body):
            yield "", ""
            return
        yield line, pending
        pending = None
    if pending is not None:
        yield "", pending


def self_correction(lines):
    """Only replace an outstanding question after an explicit same-author edit."""
    if len(lines) < 2 or not CORRECTION.match(turn_text(lines[-1])):
        return False
    author = speaker(lines[-1])
    if not author or len(list(questions_in(lines[-1]))) != 1:
        return False
    i = len(lines) - 2
    # At most one acknowledgement, never a substantive reply.
    if i and speaker(lines[i]) and ACK.fullmatch(turn_text(lines[i]).rstrip(".!?。！？ ")):
        i -= 1
    return (speaker(lines[i]) == author and len(list(questions_in(lines[i]))) == 1
            and not any(q for line in lines[:i] for q in questions_in(line)))


ACK = re.compile(
    r"(?:(?:네|넵|예|알겠습니다|확인(?:했습니다|했어요)?|감사합니다|잠(?:시|깐)만요|"
    r"자료\s*확인(?:했습니다|했어요)|ㅇㅋ|오케이)(?:[,，]\s*|\s+|$)){1,3}"
)
# Only a run of labelled turns may cross more than two paragraph breaks.
MAX_PRIOR_TURNS = 8
ANSWER_ACK = re.compile(
    r"(?:답변\s*확인(?:했어요|했습니다)|(?:이|앞|이전)\s*질문은\s*해결(?:됐어요|됐습니다))"
)


def active_turns(text):
    """Ignore a closed question only for selection, never as proof of consent."""
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    if self_correction(lines):
        return lines[-1]
    for i in range(2, len(lines) - 1):
        if not ANSWER_ACK.fullmatch(turn_text(lines[i]).rstrip(".!。！")):
            continue
        ask, reply, ack = lines[i - 2:i + 1]
        labels = [speaker(line) for line in (ask, reply, ack)]
        if not all(labels):
            continue
        first, second, third = labels
        if first != third or first == second or not turn_text(reply):
            continue
        if (len(list(questions_in(ask))) != 1 or any(questions_in(reply))
                or re.search(r"미정|미확정|추후|아직|보류|모르|답변\s*전", reply)
                or any(q for line in lines[:i - 2] for q in questions_in(line))):
            continue
        remaining = lines[i + 1:]
        if all(SPEAKER.match(line) for line in remaining) and any(questions_in(remaining[-1])):
            return "\n".join(remaining)
    return text


SLANG_END = re.compile(
    r"(?:ㄱㄴ(?:함|한지|한가|할까)?|ㄱㄱ|ㄱ|ㅊㅊ(?:\s*(?:좀|점|부탁))?|"
    r"(?:점|저|아)메추(?:\s*부탁)?|(?:알려|보내|말해)\s*주(?:셈|삼)|"
    r"(?:추천|추천해)\s*(?:점|좀)|(?:골라|알려|보내|말해)\s*주(?:셈|세여|세용)|(?:나|가|까|지)(?:용|욤)|궁금함|(?:해야|하면|해도|어케)\s*(?:댐|됨|돼|되)|"
    r"(?:하는|되는|쓰는)겨|(?:나|가|까|지)여|어케|어따)(?:요|여)?$"
)


def turn_text(text):
    return SPEAKER.sub("", text, count=1)


def dialogue_topic(prefix):
    # Stop at the first substantive turn. Never search past a change of
    # subject, a question, a withdrawal, or an unlabelled message.
    turns = prefix.rstrip().splitlines()
    seen = 0
    for line in reversed(turns):
        line = line.strip()
        if not line:
            continue
        seen += 1
        if seen > MAX_PRIOR_TURNS or not SPEAKER.match(line):
            return None
        body = turn_text(line).strip().rstrip(".。!！ ")
        if body != "ㅇㅋ":
            body = body.rstrip("ㅋㅎ ")
        if not body or len(body) > 240:
            return None
        if ACK.fullmatch(body) or BRIDGE.fullmatch(body):
            continue
        if len(list(PARTS.finditer(body))) != 1 or any(questions_in(body)):
            return None
        return body
    return None


CHAT_WORD = re.compile(r"누가|누구|어디|어케|어떡|어떻|어떤|언제|얼마|뭐|뭘|무슨|몇\s*|왜|어느")
CHAT_END = re.compile(
    r"(?:인?거(?:야|임|지|냐)|하는지|해야\s*(?:돼|됨|해|하나)|하면\s*(?:돼|됨)|"
    r"해도\s*(?:돼|됨)|해\s*주면\s*돼|해줘야\s*돼|줘야\s*돼|되는지|"
    r"어때|어떡해|맞아|가능해|되나|되냐|되니|있냐|할까|인가|이야|"
    r"추천\s*(?:좀|해\s*줘)|알려\s*(?:줘|줄래|주세요))$"
)


# Match productive chat spellings instead of assuming every new abbreviation
# conveys permission. Keep the original spelling for the evidence and prompt.
INFORMAL_REQUEST = re.compile(
    r"(?:(?:나|까|가|지|네|데|주세|거|건데|거지)[여유용욤욥염]|"
    r"(?:건|는|은)(?:쥐|지유|지용)|(?:어케|야|면)\s*댐|"
    r"(?:알려|말해|공유|보내|확인|설명|추천)\s*(?:좀|점|주실\s*(?:수|분)|부탁(?:드려)?)"
    r"(?:[요여용욤욥])?|(?:궁금|가능)(?:쓰|합니당|해용)|(?:하는|쓰는|되는)겨|쥬|죵)$"
)


def chat_tail(text):
    """Return a final non-acknowledgement without guessing its meaning."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 2 or not speaker(lines[-1]):
        return None
    tail = turn_text(lines[-1]).rstrip(".!。！ ")
    if not tail or ACK.fullmatch(tail) or BRIDGE.fullmatch(tail):
        return None
    return tail


# Restrict spelling repair to interrogatives and common doubled final keys.
# Never rewrite the evidence, infer a user identity, or turn an ACK into a question.
def chat_spelling(text):
    text = re.sub(r"(?:(?<=[함임])ㅁ|(?<=요)ㅛ)(?=[?？]?$)", "", text)
    text = re.sub(r"(?<![가-힣])언재(?=까지|임|함|요|쯤|\s|[?？]|$)", "언제", text)
    text = re.sub(r"(?<![가-힣])어캐(?=됨|함|해|\s|[?？]|$)", "어케", text)
    text = re.sub(r"(?<![가-힣])머(?=\s*(?:씀|쓰|임|야|로))", "뭐", text)
    return text.replace("어디루", "어디로")


def topic_text(question):
    """Remove chat metadata and requests to share information for matching only."""
    body = chat_spelling(turn_text(question))
    body = re.sub(r"((?:개인정보|회원정보|데이터|자료)(?:를|의)?\s*)삭재", r"\1삭제", body)
    body = re.sub(r"(하|쓰|되)는겨([?？]?)$", r"\1나요\2", body)
    return re.sub(r"((?:일정|기한|방법|절차|기준|단가|내역))\s*공유\s*(?:좀|점|부탁)(?:드려)?[요여용욤욥ㅋㅎㅜㅠ~?？ ]*$", r"\1", body)


def chat_question(part):
    text = chat_spelling(part.rstrip("~～ㅋㅎㅠㅜ "))
    if CHAT_END.search(text) or SLANG_END.search(text) or INFORMAL_REQUEST.search(text):
        return True
    if CHAT_WORD.search(text) and re.search(r"(?:댐|건쥐|쥬|각임|유|용|욥|죵|쥐|주실분)$", text):
        return True
    if not CHAT_WORD.search(text):
        return bool(re.search(r"(?:오|하|있|없|맞|가|먹|받|주|주겠)나$", text))
    return bool(re.search(r"(?:임여|임요|해|함|해줌|줌|줘|돼|됨|임|지|야|냐|나|까|래|어|아|와|지요|건데|음|김|씀|걸로|뭐|뭘로)$", text))


def follow_up_text(question):
    return chat_spelling(BACK_REFERENCE.sub("", turn_text(question), count=1).rstrip("~～ㅋㅎㅠㅜ "))


def questions_in(text):
    for match in PARTS.finditer(text):
        part = match[0].strip()
        if (part.endswith(("?", "？")) or QUESTION_END.search(part) or BARE_END.search(part)
                or chat_question(part)
                or (INTERROGATIVE.search(part) and part.endswith(("죠", "요", "인지", "는지")))):
            yield part


# Only skip short, non-substantive administrative statements. A new subject,
# another question, a revocation or a change of field ends the search.
BRIDGE = re.compile(
    r"(?:(?:세부\s*(?:내용|사항)|자세한\s*내용|해당\s*내용|내용|자세한\s*사항)(?:은|는|을|를)?\s*)?"
    r"(?:(?:별지|부록|별첨|첨부\s*문서|계약서|회의록|표|문서)(?:에|에만|에도|을|를)?\s*"
    r"(?:(?:적는|남긴|기재한|기록한|참고한|참조한|명시한|정리한|첨부한|따른)다|"
    r"적습니다|남깁니다|(?:기재|기록|참고|참조|명시|정리|첨부)합니다)|"
    r"(?:양측|양사|양\s*당사자|쌍방)(?:이|가|은|는)?\s*(?:함께\s*)?(?:검토|확인)한다|"
    r"(?:문서|계약서)는\s*(?:두|한|세|[123])\s*부다)"
)


def previous_topic(text, question):
    prefix, found, _ = text.rpartition(question)
    if not found or not prefix.rstrip(" \t\r").endswith((".", "。", "!", "！", "\n")):
        return None
    if SPEAKER.match(question) and BACK_REFERENCE.match(turn_text(question)):
        return dialogue_topic(prefix)
    # A blank line is a boundary unless the follow-up explicitly points back.
    # Scan at most two breaks and two neutral statements, never across fields.
    paragraphs = PARAGRAPH.split(prefix)
    if BACK_REFERENCE.match(question):
        paragraph = "\n".join(paragraphs[-3:])
    else:
        paragraph = paragraphs[-1]
    parts = [m[0].strip() for m in PARTS.finditer(paragraph) if m[0].strip()]
    for part in reversed(parts[-3:]):
        if len(part) > 240 or any(questions_in(part)):
            return None
        if not BRIDGE.fullmatch(part):
            return part
    return None


def adjacent(value, prior, question):
    if isinstance(value, str):
        return bool(re.search(re.escape(prior) + r"[.。!！]\s*" + re.escape(question), value))
    if isinstance(value, (list, tuple, dict)):
        items = value.values() if isinstance(value, dict) else value
        return any(adjacent(item, prior, question) for item in items)
    return False
