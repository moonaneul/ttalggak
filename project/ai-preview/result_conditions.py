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
_DISPLAY_FIELDS = re.compile(r"(?P<fields>[\w ]{2,65}(?:와|과|및|·)\s*[\w ]{1,35})\s*(?:을|를)?\s*표시(?:한다|합니다|할 수 있다)?[.!。]?$")
_NO_DISPLAY = re.compile(r"(?:가|이)\s*(?:표시되지|보이지|나오지)\s*(?:않|않습)|(?:가|이)\s*(?:안\s*(?:나오|보이)|빠져|누락)")
_LIMIT = re.compile(r"\d|조건|전제|이상|이하|미만|이후|이전|경우|승인|로그인|없이|에게만|시에만|제외|금지|불가")
_OTHER_SURFACE = re.compile(r"PDF|CSV|엑셀|이메일|문자|푸시|인쇄|종이|내려받|다운로드|모바일|관리자|운영자", re.I)
_NEW_SCOPE = re.compile(r"추가|새로|다운로드|내려받|연동|발송|삭제|기준을\s*바꾸|변경(?:해|하)")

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
