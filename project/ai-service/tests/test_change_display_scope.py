import pytest
from app.main import app
from followup import compare_request
from result_conditions import compound_display_clause, display_prerequisite


@pytest.mark.parametrize("request_text,clause,scope,accepted", [
    ("고객 화면에 합의한 메뉴와 가격이 표시되지 않아요.", "메뉴 소개: 메뉴와 가격 표시", "included", True),
    ("강좌명과 정원이 보이지 않습니다.", "목록: 강좌명과 정원을 표시한다.", "included", True),
    ("가격과 메뉴가 보이지 않습니다.", "메뉴 소개: 메뉴와 가격 표시", "included", False),
    ("메뉴와 가격이 표시되지 않아요.", "메뉴 소개: 메뉴 표시", "included", False),
    ("메뉴와 가격이 보이지 않습니다.", "메뉴 소개: 메뉴와 가격 표시", "excluded", False),
    ("메뉴와 가격이 보이지 않습니다.", "안내: 로그인한 경우 메뉴와 가격을 표시한다.", "included", False),
    ("PDF에 메뉴와 가격이 보이지 않습니다.", "안내: 메뉴와 가격 표시", "included", False),
    ("메뉴와 가격이 보이지 않습니다. 그리고 알림을 추가해 주세요.", "안내: 메뉴와 가격 표시", "included", False),
])
def test_display_proof_requires_all_fields_and_unique_scope(request_text, clause, scope, accepted):
    evidence = [{"id":"s1","text":clause,"scope":scope}]
    assert (compound_display_clause(request_text, evidence) is not None) is accepted


@pytest.mark.parametrize("clause,request_text,classification", [
    ("로그인한 경우 메뉴와 가격을 표시한다.", "손님용 화면에 합의한 메뉴와 가격이 표시되지 않아요. 수정해 주세요.", "needs_clarification"),
    ("운영자만 기증 날짜와 기증 수량을 표시한다.", "운영자 계정으로 들어갔는데 기증 날짜와 기증 수량이 보이지 않습니다.", "existing_work_candidate"),
    ("담당자 승인 후 정산 금액과 계좌 번호를 표시한다.", "담당자 승인 전에 정산 금액과 계좌 번호도 표시할 수 있게 해 주세요.", "contract_change_candidate"),
    ("강의 종료 후 강의 번호와 강의 시간을 표시한다.", "강의 종료 후에도 강의 번호와 강의 시간이 표시되지 않아요.", "existing_work_candidate"),
    ("측정 데이터가 있는 경우 점검 위치와 점검 등급을 표시한다.", "점검 위치와 점검 등급이 보이지 않아요.", "needs_clarification"),
    ("로그인한 회원만 행사 이름과 행사 시간을 표시한다.", "계약에 로그인한 회원만 본다고 했지만 행사 이름과 행사 시간이 표시되지 않아요.", "needs_clarification"),
    ("로그인 후 배송 업체와 배송 번호를 표시한다.", "로그인하지 않은 상태에서 배송 업체와 배송 번호가 보이지 않습니다.", "needs_clarification"),
])
def test_display_prerequisite_is_applied_to_current_evidence(clause, request_text, classification):
    evidence = [{"id": "current-1", "text": "확정 조항: " + clause, "scope": "included",
                 "project_id": "1", "version": "2", "related_requirement_ids": ["req-1"]}]
    result = compare_request({"project_id": "1", "requested_version": "2", "active_version": "2",
                              "user_text": request_text, "evidence": evidence}, port=0)
    assert result["classification"] == classification
    assert result["decision_source"] == "display_prerequisite_rule"
    assert result["evidence_ids"] == ["current-1"]
    assert result["citations"][0]["text"] == evidence[0]["text"]
    if classification == "needs_clarification":
        assert "표시 조건" in result["questions"][0]


def test_display_prerequisite_leaves_different_fields_and_ambiguous_clause_to_existing_pipeline():
    clause = {"text": "확정 조항: 승인 후 배송 날짜와 전표 번호를 표시한다.", "scope": "included"}
    assert display_prerequisite("제품 이름과 제품 수량이 보이지 않습니다.", [clause]) is None
    assert display_prerequisite("배송 날짜와 전표 번호가 보이지 않습니다.", [clause, clause]) is None
