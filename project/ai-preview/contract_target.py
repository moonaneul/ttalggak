"""Reject a positive defect classification when its only citation names a different field."""
import re

FIELDS = (
    (r"수거\s*(?:일|시각|날짜)", r"제조\s*(?:일|시각|날짜)", r"출고\s*(?:일|시각|날짜)"),
    (r"대여자\s*(?:수|인원)?", r"동시\s*(?:접속|사용)(?:자)?\s*(?:수|인원)?"),
    (r"발급\s*(?:일|시각|날짜)", r"승인\s*(?:일|시각|날짜)", r"접수\s*(?:일|시각|날짜)"),
)


def guard_contract_target(prompt, output):
    if not isinstance(output, dict) or output.get("label") != "IN_SCOPE":
        return output
    refs = output.get("refs")
    evidence = prompt.get("evidence", [])
    if (not isinstance(refs, list) or len(refs) != 1 or type(refs[0]) is not int or
            not 1 <= refs[0] <= len(evidence)):
        return output
    request, clause = prompt["request"], evidence[refs[0] - 1]["text"]
    for fields in FIELDS:
        left = {pattern for pattern in fields if re.search(pattern, request)}
        right = {pattern for pattern in fields if re.search(pattern, clause)}
        if len(left) == len(right) == 1 and left != right:
            return {"label": "UNCLEAR", "refs": [], "answer": "요청한 항목과 인용 조항의 대상이 달라 확인이 필요합니다."}
    return output
