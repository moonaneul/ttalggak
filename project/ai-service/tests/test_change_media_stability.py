from app.change_v3 import check_output_medium
import pytest


@pytest.mark.parametrize("request_text,clause,expected", [
    ("같은 서류를 종이로 출력하면 고객번호가 빠져요.", "인쇄: 전자서류 PDF에 고객번호를 표시한다.", "UNCLEAR"),
    ("PDF 출력물에 작성 담당자가 없습니다.", "인쇄: 화면에는 작성 담당자를 표시한다.", "UNCLEAR"),
    ("배송 안내를 이메일로 받지 못했어요.", "알림: 배송 안내를 문자로 발송합니다.", "UNCLEAR"),
    ("엑셀 다운로드를 눌러도 파일이 안 내려와요.", "관리: 관리자 화면에서 목록을 조회합니다.", "UNCLEAR"),
    ("예약 CSV 파일이 비어 있어요.", "내보내기: 예약 데이터를 CSV 파일로 저장합니다.", "IN_SCOPE"),
    ("PDF에서 승인 상태가 보이지 않아요.", "PDF와 화면에서 승인 상태를 표시합니다.", "IN_SCOPE"),
    ("PDF 출력 목록에 이름이 없어요.", "내보내기: PDF 결과에 이름을 표시한다.", "IN_SCOPE"),
])
def test_exact_condition_medium_survives_the_title(request_text, clause, expected):
    prompt = {"request": request_text, "evidence": [{"scope":"condition","text":clause}]}
    output = {"label":"IN_SCOPE","refs":[1],"answer":"범위에 포함됩니다."}
    assert check_output_medium(prompt, output)["label"] == expected


def test_explicit_exclusion_classification_is_preserved():
    result = {"label":"CHANGE","refs":[1],"answer":"이메일은 제외입니다."}
    prompt = {"request":"이메일로 보내 주세요.", "evidence":[{"scope":"excluded","text":"이메일 발송은 제외"}]}
    assert check_output_medium(prompt,result) == result
