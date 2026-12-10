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
