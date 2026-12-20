"""Read dependencies from the request before drafting, without posing new facts.

Every hint is an exact span. Hints are only instructions for the local editor;
the usual source, scope, readability and numeric checks still apply.
"""
import re

# Capture relations using case markers rather than an allow-list of occupations.
_RELATION = re.compile(
    r"(?<!\w)(?:[가-힣A-Za-z]{2,15}(?:에게만|한테만|에게는|한테는|에게|한테|께만|께서|부터만|에서만|에만|으로만|로만|만이|만의|마다|별로|당)|"
    r"(?:[가-힣]{2,13}[이가]|제가|내가|우리가|저희가|각자|본인만|누구나|직접|서로|함께|각각|동시에))(?=[ ,.]|$)")
_GUARD = re.compile(
    r"제외|미정|보류|빼|안\s*(?:되|돼|하|받|보여|보이|쓰|넣|보내)|않|금지|없|못|말아|대신|말고|아니|정정|"
    r"남겨|그대로|전까지|후에만|나중에|이내|이상|미만|이하|초과|부터|최[대소]|마감|까지|만큼|할지|될지|"
    r"한 번|한 사람|(?:\d+|하나|두|세|네|한|다섯|여섯|일곱|여덟|아홉|열)\s*(?:개|명|사람|팀|장|건|번|회|시간|분|일|주|개월)")
_STEPS = re.compile(r"(?<=\S)(?:하면|되면|나면|거나|하되|지만|고 나서|한 뒤|한 후|할 때|기 전에|하고|받고|보내고|골라서|고서)(?=[, ]|$)")
_DIRECT = re.compile(r"(?:^|[ ,])(?:부탁|원하|필요|희망)|주세요|[주줬]면|고 싶|수 있게|하면 좋|해야(?!\s*할지)|지 마|꼭|만들|하게 해|가능하게")
_UNCERTAIN = re.compile(
    r"무엇부터|뭐부터|뭐가 (?:도움|필요)|방법이 (?:있|없)|어떨지 모르|답이 안|떠오르지 않|"
    r"어떻게 (?:해야|하면|할지|하는 게|풀어|시작)|잘 모르|감이 (?:안|없)|좋을지|막막|불편한데|고민인데|방법을 모르")
_INVENTED = re.compile(
    r"관리자|운영자|고객|회원|담당자|직원|신청자|의뢰인|개발자|고용주|업체|신청|예약|관리|선택|접수|취소|승인|"
    r"주문|결제|목록|파일|조회|검색|열람|전송|등록|공유|저장|표시|공지|통계|입력|도입|제공|연동|"
    r"자동|발송|알림|분석|정리|추천|첨부|문자|메일|연락처|계정|로그인|비밀번호|양식|대시보드|채팅|달력")


def needs_discovery(source):
    if not _UNCERTAIN.search(source) or _DIRECT.search(source):
        return False
    if re.search(r"추가|포함|구현|하겠|하자|확정|빼|삭제|제외|한도|필수|최대|최소|금지|해야 합니다|사용자는|고객은|정해|예산|납기|[0-9]",source):
        return False
    return True


def presupposes_solution(source, question):
    """A question about a problem should not introduce an actor, channel or workflow."""
    return any(m[0] not in source for m in _INVENTED.finditer(question))


def spans(source):
    """Build a bounded evidence index, including the conclusion after a condition."""
    clauses = [part.strip() for part in re.split(r"(?<=[.!?。])\s+|[\r\n]+",source) if part.strip()]
    if not clauses or any(len(clause) > 320 for clause in clauses):
        return {}
    relations = list(dict.fromkeys(m[0] for m in _RELATION.finditer(source)
                  if not re.search(r"(?:많이|같이|없이|사이|미리|시작하기|갑자기|일찍이|이야기|확인하기)$",m[0])))
    guards = [part for part in clauses if _GUARD.search(part)]
    steps = [part for part in clauses if _STEPS.search(part)]
    if len(relations) < 2 and not guards and not steps:
        return {}
    fields = {}
    if relations:
        fields["주체와 대상 확인"] = relations[:10]
    if guards:
        fields["조건과 범위 확인"] = guards[:4]
    if steps:
        fields["순서 확인"] = [p for p in steps if p not in guards][:3]
    return {k:v for k,v in fields.items() if v and sum(map(len,v)) <= 380}


def advise(payload, source, guide):
    proof = spans(source)
    # Repeating one short constraint can make the model draft it twice.
    # Keep the ordinary one-field prompt for these already compact requests.
    if not proof or (len(source) <= 48 and sum(map(len, proof.values())) == 1):
        return guide
    payload["대조할 원문"] = proof
    return guide + (
        "\n대조할 원문은 의뢰에서 뽑은 중복 인용입니다. 새 요청으로 추가하지 마세요. "
        "각 문장에서 누가 하는지와 누가 받는지를 구분하세요. "
        "조건이 붙은 동작에는 조건과 결과를 같은 항목에 씁니다. "
        "처리할 수 있는 사람과 거절할 사람을 바꾸지 마세요. "
        "금지한 동작을 긍정문으로 쓰지 말고, 조건부 금지와 기능 전체 제외를 구별하세요.")


def check_draft(source, rows):
    """Find source spans worth checking on an already scheduled revision."""
    proof = spans(source)
    content = " ".join(r["text"] for r in rows)
    absent = []
    for phrase in proof.get("주체와 대상 확인", []):
        normalized = phrase.replace("한테","에게")
        if normalized not in content.replace("한테","에게"):
            absent.append(phrase)
    for clause in proof.get("조건과 범위 확인", []):
        if any(m[0] not in content for m in _GUARD.finditer(clause)):
            absent.append(clause)
    return list(dict.fromkeys(absent))[:7]


def result_already_described(source):
    """Explicit fields or a result linked to its value need no generic screen question."""
    return bool(re.search(
        r"(?:(?:[가-힣A-Za-z0-9]{2,}(?:과|와|이랑|하고)|[,·])\s*[가-힣A-Za-z0-9 ]{2,16}|"
        r"얼마나|어디까지|어디에|언제|몇 (?:개|명|번|장|시간|분|건)|"
        r"누가|어느|무슨|(?:[가-힣]{2,}(?:을|를|만|까지|별|마다|별로|인지|인지도|는지|는지도|한지)))"
        r".{0,25}(?:보이|볼 수|보여|적어|띄우|뜨게|확인|나오|표시|살펴|알 수|조회|보고 싶|남겨)",source))


def sample_units(units, quotes, limit=12):
    """Keep whole sentences in source order. Never promote a truncated span.

    The request can describe the problem for many paragraphs before asking
    for something specific. Reserve space for the actions *and* their limits.
    """
    from app.consult_sentences import model_sentences
    if len(units) <= limit:
        return units
    lines, widths = model_sentences(units, quotes)
    saved, required, asked, qualifiers = [], [], [], []
    groups = []
    pos = 0
    for i, ((ref, line), width) in enumerate(zip(lines, widths, strict=True)):
        groups.append(range(pos, pos + width))
        pos += width
        if ref != "brief":
            saved.append(i)
        elif re.search(r"필수|반드시|꼭\s|제외|불가|금지|해야\s*합|예산|기한|마감|기간은|정정|보류|미정|말고|대신|마세요|하지 않|한테만|에게만|까지만", line):
            required.append(i)
        elif _DIRECT.search(line) or re.search(r"(?:하게요|주세요|기 바랍니다|었으면|부탁해요|줘요|해 줘|희망합니다)[.! ]*$",line):
            asked.append(i)
        elif _GUARD.search(line) or _STEPS.search(line):
            qualifiers.append(i)
    head_tail = [j for i in range(len(lines)) for j in (i, len(lines)-1-i)]
    important = sorted(set(required + asked + qualifiers))
    adjacent = [k for i in important for k in (i-1, i+1) if 0 <= k < len(lines)]
    order = saved + required + asked + qualifiers + adjacent + head_tail
    chosen = set()
    for i in dict.fromkeys(order):
        if len(groups[i]) <= limit - len(chosen):
            chosen.update(groups[i])
        if len(chosen) == limit:
            break
    return [units[i] for i in sorted(chosen)]
