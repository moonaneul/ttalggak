"""Resolve a directly named result field against a single current clause."""
import re

from quantity_conditions import subject_terms


MISSING_FIELD = re.compile(
    r"([가-힣]{2,}\s+(?:상태|번호|등급|예정일|코드|위치|이름))[이가은는을를]\s*"
    r"(?:비어|볼\s*수\s*없|안\s*보이|보이지\s*않|표시되지\s*않|나오지\s*않)"
)
MIXED = re.compile(r"그리고|또한|도\s*추가|또\s*추가|새로|바꿔|외에도")
ACTION = re.compile("표시|확인할 수 있|조회|볼 수 있")
CONDITIONAL = re.compile(r"이상|이하|최대|최소|제외|한해|경우에만|전까지|이후부터|미승인")


def direct_result_clause(request, evidence):
    fields = MISSING_FIELD.findall(request)
    if len(fields) != 1 or MIXED.search(request):
        return None
    field = fields[0]
    field_pattern = r"\s+".join(map(re.escape, field.split()))
    context = subject_terms(request.replace(field, "")) - {"보여", "화면", "상세", "있어요", "비어"}
    candidates = []
    for row in evidence:
        text = row["text"]
        if not re.search(field_pattern, text):
            continue
        if row["scope"] != "included" or CONDITIONAL.search(text):
            return None
        shared_context = context & subject_terms(re.sub(field_pattern, "", text))
        if ACTION.search(text) and len(shared_context) >= 2:
            candidates.append(row)
    return candidates[0] if len(candidates) == 1 else None

# Fast path for a defect that names every field of a single display clause.
# A named field on a gated display can stand alone. Do not broaden the ungated detector.
_GATED_SINGLE = re.compile(r"(?P<fields>[\w]{1,32}(?:\s+[\w]{1,24}){0,2}?)(?:을|를)?\s*표시(?:한다|합니다|할 수 있다)?[.!。]?$")
_DISPLAY_FIELDS = re.compile(r"(?P<fields>[\w ]{2,65}(?:와|과|및|·)\s*[\w ]{1,35})\s*(?:을|를)?\s*표시(?:한다|합니다|할 수 있다)?[.!。]?$")
_NO_DISPLAY = re.compile(r"(?:가|이)\s*(?:표시되지|보이지|나오지)\s*(?:않|않습)|(?:가|이)\s*(?:안\s*(?:나오|보이)|빠져|누락)")
_LIMIT = re.compile(r"\d|조건|전제|이상|이하|미만|이후|이전|경우|승인|로그인|없이|에게만|시에만|제외|금지|불가")
_OTHER_SURFACE = re.compile(r"PDF|CSV|엑셀|이메일|문자|푸시|인쇄|종이|내려받|다운로드|모바일|관리자|운영자", re.I)
_NEW_SCOPE = re.compile(r"추가|새로|다운로드|내려받|연동|발송|삭제|기준을\s*바꾸|변경(?:해|하)")


_DISPLAY_GATE = re.compile(
    r"^(?:"
    r"(?P<login>로그인(?:한\s+(?:경우|회원만|사용자만)|\s*후(?:에만)?))|"
    r"(?P<role>[가-힣]{0,8}(?:담당자|운영자|관리자|회원|직원|고객|검수자|승인자|신청자|소유자))(?:\s*(?:계정|역할))?(?:에게만|만)|"
    r"(?P<approval>[^,.!?]{0,25}?승인)\s*(?:완료\s*)?후(?:에만)?|"
    r"(?P<data>[^,.!?]{2,28}?)(?:이|가)\s*(?:있는|존재하는)\s*경우(?:에만)?|"
    r"(?P<time>[^,.!?]{2,28}?)(?:\s+후(?:에만)?|\s+이후(?:에만)?|\s*상태에서만|\s*일\s*때만))\s+"
)
_SIGNED_IN = re.compile(r"로그인(?:에\s*성공|한\s*상태|한\s*(?:회원|사용자|계정)(?:으로|로)|을\s*마친|(?:을\s*)?했(?:는데|지만)|\s*(?:후|뒤|완료))")
_SIGNED_OUT = re.compile(r"로그인\s*(?:없이|전)|로그인(?:을)?\s*(?:하지|안\s*한)|비회원|미로그인")
_ENLARGE = re.compile(r"(?:에게도\s+[^.?!]{1,45}표시|도\s*표시|까지\s*표시|표시(?:할 수)?\s*있게|볼 수 있게|공개\s*해)")
_SHOW_REQUEST = re.compile(r"(?:을|를)?\s*표시(?:할 수 있게|해|되게)")
_DISPLAY_MEDIUM = re.compile(r"PDF|CSV|엑셀|이메일|문자|푸시|인쇄|종이|내려받|다운로드|모바일", re.I)


def display_prerequisite(request, evidence):
    """Compare a defect or express access change against the same gated fields."""
    defect = _NO_DISPLAY.search(request)
    widen = None if defect or not _ENLARGE.search(request) else _SHOW_REQUEST.search(request)
    action = defect or widen
    if not action or MIXED.search(request) or _DISPLAY_MEDIUM.search(request):
        return None

    reported = request[:action.start()].strip()
    if widen:
        reported = re.sub(r"(?:에게|까지|도|을|를)$", "", reported).rstrip()
    matches = []
    for row in evidence:
        _, separator, text = row["text"].partition(": ")
        body = text if separator else row["text"]
        gate = _DISPLAY_GATE.match(body)
        field_text = body[gate.end():].strip() if gate else body.strip()
        fields = _DISPLAY_FIELDS.fullmatch(field_text)
        if gate and not fields:
            fields = _GATED_SINGLE.fullmatch(field_text)
        if not fields:
            continue
        names = fields["fields"].strip().removesuffix("을").removesuffix("를").rstrip()
        if re.search(r"(?:^|\s)" + re.escape(names) + r"$", reported):
            matches.append((row, gate))
    if len(matches) != 1:
        return None
    row, gate = matches[0]
    if not gate or row["scope"] != "included":
        return None

    kind, phrase = gate.lastgroup, gate[gate.lastgroup].strip()
    quoted = re.escape(phrase)
    if kind == "login":
        confirmed = _SIGNED_IN.search(request)
        outside = _SIGNED_OUT.search(request)
    elif kind == "role":
        confirmed = re.search(quoted + r"\s*(?:계정|역할)(?:에서|(?:으로|로)\s*(?:로그인|접속|들어|확인))", request)
        outside = re.search(quoted + r"\s*(?:외|가 아닌)|다른\s*(?:역할|권한)", request)
    elif kind == "approval":
        confirmed = re.search(quoted + r"\s*(?:완료\s*)?(?:후|뒤|를 받은)", request)
        outside = re.search(quoted + r"\s*(?:전|없이|되지 않)|미승인", request)
    elif kind == "data":
        confirmed = re.search(quoted + r"(?:이|가)\s*(?:있는|있는데|존재하는)", request)
        outside = re.search(quoted + r"(?:이|가)\s*(?:없|없는|누락)", request)
    else:
        confirmed = re.search(quoted + r"\s*(?:후|뒤|이후)", request)
        outside = re.search(quoted + r"\s*(?:전|이전)", request)

    # A quotation, a failed attempt and an observation of success have different force.
    if confirmed:
        clause = re.split(r"[.!?。\n]", request[:confirmed.start()])[-1] + request[confirmed.start():]
        clause = re.split(r"[.!?。\n]", clause)[0]
        if re.search(r"매뉴얼|조항|안내문|계약(?:서)?(?:에는|에|상)|합의서|명세|설명서|문구|라고\s*(?:적|하|했)|(?:해야|한다|된다)는|조건(?:은|으로|이|을)|규칙|라고\s*알|라고\s*써|라고\s*되어|[“‘\"']", clause):
            confirmed = None
        elif re.search(r"(?:완료|승인|로그인|결제|예약|접속|생성|등록|인증)(?:이|가|을|를|도)?\s*(?:되지|안\s*(?:되|됩|됐)|못|실패|아직|불가|하지\s*못|안\s*됐|됐는지|했는지|전입니다)", clause):
            confirmed = None
            outside = True
    if defect and kind == "login" and not confirmed and re.search(r"로그인(?:\s*완료)?[이가]?\s*(?:안\s*됩|안\s*되|실패|되지\s*않)", request):
        # v3 permits one candidate. Link an explicit sign-in obligation only, not the gated display.
        login_rows = [r for r in evidence if r is not row and r["scope"] == "included"
                      and re.search(r"로그인(?:을|이)?\s*(?:지원|제공|가능|할 수|한다)", r["text"])]
        if len(login_rows) == 1:
            return login_rows[0], "existing_work_candidate", "로그인", False
    if widen and outside and not confirmed:
        return row, "contract_change_candidate", gate[0].strip(), False
    if defect:
        classification = "existing_work_candidate" if confirmed and not outside else "needs_clarification"
        return row, classification, gate[0].strip(), bool(outside and not confirmed)
    return None


def compound_display_decision(request, evidence):
    if not _NO_DISPLAY.search(request) or MIXED.search(request) or _NEW_SCOPE.search(request):
        return None
    if len(_NO_DISPLAY.findall(request)) != 1 or _OTHER_SURFACE.search(request):
        return None
    defect = _NO_DISPLAY.search(request)
    if defect is None:
        return None
    reported = request[:defect.start()].strip()
    offered = []
    uncertain = []
    for row in evidence:
        _, separator, body = row["text"].partition(": ")
        body = body if separator else row["text"]
        match = _DISPLAY_FIELDS.fullmatch(body.strip())
        if not match:
            # Only flag a partial or conditional display when a reported field
            # is explicitly present in this clause.
            if ACTION.search(body):
                fields = re.split(r"와\s+|과\s+|\s+및\s+|·", reported)
                last = fields[-1].strip()
                first = fields[0].strip().rsplit(" ", 1)[-1]
                if len(fields) == 2 and min(len(first), len(last)) >= 2 and (
                    re.search(re.escape(first) + r"(?:을|를|와|과)?\s+표시", body)
                    or (first in body and last in body and _LIMIT.search(body))
                ):
                    uncertain.append(row)
            continue
        fields = match["fields"].strip()
        if fields.endswith(("을","를")):
            fields = fields[:-1].rstrip()
        if not re.search(r"(?:^|\s)" + re.escape(fields) + r"$", reported):
            if _LIMIT.search(body) and len(reported.split()) >= 3:
                # Conditions can be part of the clause's subject, ahead of the reported fields.
                for size in (3, 4, 5):
                    detail = " ".join(reported.split()[-size:])
                    if len(detail.split()) == size and fields.endswith(" " + detail):
                        uncertain.append(row)
                        break
            continue
        if row["scope"] != "included" or _LIMIT.search(body) or _OTHER_SURFACE.search(body):
            uncertain.append(row)
        else:
            offered.append(row)
    if len(offered) == 1 and not uncertain:
        return offered[0], "existing_work_candidate"
    if not offered and len(uncertain) == 1:
        return uncertain[0], "needs_clarification"
    return None


def compound_display_clause(request, evidence):
    result = compound_display_decision(request, evidence)
    return result[0] if result and result[1] == "existing_work_candidate" else None
