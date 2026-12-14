import pytest
from app.main import app
from result_conditions import compound_display_clause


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
