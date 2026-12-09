"""Identify direct requests to change a related contract quantity."""
from decimal import Decimal
import re


AMOUNT = r"(?<![\d.,-])(\d{1,8}(?:\.\d{1,2})?)\s*(만원|원|MB|GB|시간|분|일|건|개|명|장|자)"
NUMBER = re.compile(AMOUNT, re.IGNORECASE)
LIMIT = re.compile(rf"(?:최대\s*{AMOUNT}|{AMOUNT}\s*(?:까지|이내))", re.IGNORECASE)
INCREMENT = re.compile(rf"{AMOUNT}\s*단위로", re.IGNORECASE)
REQUEST = re.compile(r"해\s*주|주세요|바꿔|늘려|줄여|높여|올려|상향|허용")
FAILURE_OR_MIXED = re.compile(r"안\s*(?:되|돼|나오|보이)|않|실패|오류|없|[?？]|그리고|또한")
AMBIGUOUS_LIMIT = re.compile(r"별도|예외|최소|이상|까지는\s*불가|(?:까지|이내).{0,12}(?:않|없|금지)")
STOP = {"한번", "최대", "허용", "변경", "요청", "가능", "이번", "기능", "등록", "접수", "유지"}
UPLOAD = re.compile("첨부|업로드")
UPLOAD_OPERATION = re.compile(r"(?:첨부|업로드)(?![한된])")
DEFECT = re.compile(r"않|실패|오류|수\s*없|안\s*(?:돼|되)")
MULTIPLE = re.compile(r"여러|다수|동시|합계|총\s*용량|묶음|[2-9]\s*(?:장|개|건)|그리고|또한")


def subject_terms(value):
    words = set(re.findall(r"[가-힣]{2,}|[a-z]{3,}", value.casefold()))
    words |= {word[:-1] for word in words if len(word) >= 3 and word[-1] in "은는이가을를에로"}
    return words - STOP


def changed_quantity(request, evidence):
    if not REQUEST.search(request) or FAILURE_OR_MIXED.search(request):
        return None
    amounts = list(NUMBER.finditer(request))
    if len(amounts) != 1:
        return None
    amount, unit = amounts[0].groups()
    subjects = subject_terms(NUMBER.sub(" ", request))
    candidates = []
    for clause in evidence:
        text = clause["text"]
        if clause["scope"] not in {"condition", "included"} or AMBIGUOUS_LIMIT.search(text):
            continue
        limits = list(LIMIT.finditer(text))
        increments = list(INCREMENT.finditer(text)) if "단위로" in request else []
        if len(limits) + len(increments) != 1 or len(list(NUMBER.finditer(text))) != 1:
            continue
        groups = (limits or increments)[0].groups()
        maximum, limit_unit = groups[:2] if groups[0] is not None else groups[2:]
        if unit.casefold() == limit_unit.casefold() and subjects & subject_terms(NUMBER.sub(" ", text)):
            candidates.append((Decimal(maximum), bool(increments), clause))
    if len(candidates) != 1:
        return None
    maximum, increment, clause = candidates[0]
    requested = Decimal(amount)
    if (increment and requested != maximum) or (not increment and requested > maximum):
        return clause
    return None


def allowed_upload_failure(request, evidence):
    """Recognize one reported file below an expressly permitted, same-unit size limit."""
    if not UPLOAD.search(request) or not DEFECT.search(request) or MULTIPLE.search(request):
        return None
    if re.search("늘려|높여|변경|상향|새로|추가로", request):
        return None
    amounts = list(NUMBER.finditer(request))
    if len(amounts) != 1:
        return None
    size, unit = amounts[0].groups()
    if unit.casefold() not in {"mb", "gb"}:
        return None
    subjects = subject_terms(NUMBER.sub(" ", request)) - {"첨부", "업로드", "파일", "화면"}
    candidates = []
    for clause in evidence:
        text = clause["text"]
        common = subjects & subject_terms(NUMBER.sub(" ", text))
        if not common or not UPLOAD.search(text):
            continue
        if clause["scope"] == "excluded":
            if UPLOAD_OPERATION.search(text):
                return None
            continue
        if AMBIGUOUS_LIMIT.search(text) or len(list(NUMBER.finditer(text))) != 1:
            continue
        bound = LIMIT.search(text)
        if bound:
            amount, limit_unit = bound.groups()[:2] if bound[1] is not None else bound.groups()[2:]
            if limit_unit.casefold() == unit.casefold():
                candidates.append((Decimal(amount), clause))
    if len(candidates) == 1 and Decimal(size) <= candidates[0][0]:
        return candidates[0][1]
    return None
