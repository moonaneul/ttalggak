from app.consult_display import scoped_exclusion, wording


def test_explicit_format_keeps_every_column_and_last_action():
    fields = "이름, 수령처, " * 25 + "접수 사유"
    title, body = wording("신청 목록 검색", "담당자가 신청 목록을 검색할 때 " + fields +
                          "를 함께 확인하고 마지막에는 결과를 엑셀로 저장할 수 있어야 합니다.")
    assert title == "신청 목록 검색 및 엑셀 저장"
    assert body == "담당자가 신청 목록을 검색하면 " + fields + "를 함께 표시합니다.\n결과를 엑셀로 저장할 수 있어야 합니다."


def test_no_scope_expansion_from_compound_or_unrelated_questions():
    assert scoped_exclusion("공유", "다른 회원에게 예약 내역을 공유할까요?") == "다른 회원에게 예약 내역 공유"
    assert scoped_exclusion("다운로드", "지출 내역을 파일로 내려받는 기능도 넣을까요?") == "지출 내역 파일 다운로드"
    assert not scoped_exclusion("공유", "검색하고 결과를 공유할까요?")
    assert not scoped_exclusion("전송", "검색 결과를 공유할까요?")
    assert not scoped_exclusion("공유", None)


def test_titles_and_sentences_describe_work():
    assert wording("기록", "도면 조회를 따로 제공합니다.")[1] == "도면을 조회할 수 있어야 합니다."
    assert wording("희망 예산", "예산은 25만 원이에요.")[1] == "희망 예산은 25만 원입니다."
    assert wording("희망 예산", "예산은 미정이에요.")[1] == "예산은 미정이에요."
    assert wording("견적서 확인", "고객이 견적서를 올리면 관리자가 확인할 수 있어야 합니다.")[0] == "견적서 업로드 및 확인"
    assert wording("좌석 목록 조회", "방문일을 선택하면 해당 날짜의 좌석 목록을 표시합니다.")[0] == "방문일별 좌석 목록 조회"
