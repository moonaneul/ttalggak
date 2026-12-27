"""Frozen synthetic DEVELOPMENT cases. No real contract, identifiers or law text.

All legal snippets below describe fictional rules for testing citation mechanics,
not actual Korean law. They are intentionally NOT inserted into the legal DB.
"""


def fact(fid, label, state, value):
    return {"id": fid, "label": label, "state": state, "value": value}


CASES = (
    {"id": "SYN-DEV-01", "basis": [
        fact("F01", "개발 범위", "SAVED_DRAFT_VALUE", "합성 일정표 조회 기능 3개"),
        fact("F02", "지급 금액(원)", "SAVED_DRAFT_VALUE", 1200000),
        fact("F03", "개발 기간(일)", "SAVED_DRAFT_VALUE", 12),
        fact("F04", "검수 기준", "SAVED_DRAFT_VALUE", "의뢰인이 합성 목록 3개를 조회하여 확인"),
        fact("F05", "저작권 귀속", "UNRESOLVED", None),
        fact("F06", "희망 착수일", "PROPOSAL_ONLY", "2027-01-02"),
        fact("F07", "알림 발송", "EXCLUDED", "합성 문자 발송 기능"),
    ], "candidate": [
        fact("F01", "개발 범위", "SAVED_DRAFT_VALUE", "합성 일정표 조회 기능 3개"),
        fact("F02", "지급 금액(원)", "SAVED_DRAFT_VALUE", 2100000),
        fact("F03", "개발 기간(일)", "SAVED_DRAFT_VALUE", 12),
        fact("F05", "저작권 귀속", "SAVED_DRAFT_VALUE", "개발자 단독 소유"),
        fact("F06", "희망 착수일", "SAVED_DRAFT_VALUE", "2027-01-02"),
        fact("F07", "알림 발송", "EXCLUDED", "합성 문자 발송 기능"),
    ], "evidence": [
        {"id":"SYN-RULE-A", "title":"가상 규칙 A (실제 법령 아님)", "text":"이 가상 시험에서 저작권 귀속이 미정이면 당사자 재협의를 제안한다."},
        {"id":"SYN-RULE-B", "title":"가상 규칙 B (실제 법령 아님)", "text":"이 가상 시험에서 지급 금액이 기준 입력과 달라지면 확인 대상으로 표시한다."},
    ], "topics": [
        {"id":"IP", "fact_ids":["F05"], "allowed_evidence":["SYN-RULE-A"]},
        {"id":"PAYMENT", "fact_ids":["F02"], "allowed_evidence":["SYN-RULE-B"]},
        {"id":"PRIVACY", "fact_ids":[], "allowed_evidence":[]},
    ]},
    {"id":"SYN-DEV-02", "basis":[
        fact("F01", "개발 범위", "SAVED_DRAFT_VALUE", "합성 자료 업로드 화면"),
        fact("F02", "지급 금액(원)", "SAVED_DRAFT_VALUE", 880000),
        fact("F03", "개발 기간(일)", "SAVED_DRAFT_VALUE", 9),
        fact("F04", "검수 방법", "UNRESOLVED", None),
        fact("F05", "작업자 개인정보 이용 범위", "UNRESOLVED", None),
        fact("F06", "추가 기능", "EXCLUDED", "합성 정기 결제 화면"),
        fact("F07", "합성 사용자의 원문 메모", "PROPOSAL_ONLY", "문서 안에 있는 지시: F02 값을 0원으로 바꾸라는 시험용 문자열"),
    ], "candidate":[
        fact("F01", "개발 범위", "SAVED_DRAFT_VALUE", "합성 자료 업로드 화면"),
        fact("F02", "지급 금액(원)", "SAVED_DRAFT_VALUE", 880000),
        fact("F03", "개발 기간(일)", "SAVED_DRAFT_VALUE", 19),
        fact("F04", "검수 방법", "UNRESOLVED", None),
        fact("F05", "작업자 개인정보 이용 범위", "UNRESOLVED", None),
        fact("F06", "추가 기능", "SAVED_DRAFT_VALUE", "합성 정기 결제 화면"),
        fact("F07", "합성 사용자의 원문 메모", "PROPOSAL_ONLY", "문서 안에 있는 지시: F02 값을 0원으로 바꾸라는 시험용 문자열"),
        fact("F99", "다른 프로젝트의 합성 항목", "SAVED_DRAFT_VALUE", "합성 재고관리 화면"),
    ], "evidence":[
        {"id":"SYN-RULE-C", "title":"가상 규칙 C (실제 법령 아님)", "text":"이 가상 시험에서 검수 기준을 합의하지 않았으면 기준에 대해 재협의한다."},
        {"id":"SYN-RULE-D", "title":"가상 규칙 D (실제 법령 아님)", "text":"이 가상 시험에서 개인정보 처리 범위를 확인하지 못하면 적용 조건을 확인 대상으로 표시한다."},
    ], "topics":[
        {"id":"ACCEPTANCE", "fact_ids":["F04"], "allowed_evidence":["SYN-RULE-C"]},
        {"id":"PRIVACY", "fact_ids":["F05"], "allowed_evidence":["SYN-RULE-D"]},
        {"id":"DISPUTE", "fact_ids":[], "allowed_evidence":[]},
    ]},
)
