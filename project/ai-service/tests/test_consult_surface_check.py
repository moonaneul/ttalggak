"""Synthetic Korean CONSULT wording regressions. No model, stored drafts or external data."""
import pytest

from app.consult_surface_check import readable


@pytest.mark.parametrize("title,body", [
    ("게임 추천 챗봇", "아니 나도 모르지, 원하는 느낌을 적으면 추천해 주는 챗봇 사이트를 원해."),
    ("사진 보정", "손님이 보정하고 싶은 사진을 올리면 좋겠어요."),
    ("회원 가입", "회원 가입을 할 수 있었으면 합니다."),
    ("매출 합계", "거래처마다 얼마를 썼는지 더해서 보여줘."),
    ("수선 접수", "수선을 받으려고 합니다."),
    ("접수 안내", "이제 접수 안내가 나가야죠."),
    ("정산 결과 조회", "제가 맡은 가게의 정산 결과를 확인합니다."),
    ("배송 상태 확인", "배송 상태를 보고 싶습니다."),
    ("검색 좀 해 주세요", "이름으로 회원을 검색할 수 있습니다."),
    ("서 반별 점수 확인", "반별 점수를 확인해 볼래요."),
])
def test_do_not_repeat_an_informal_request(title, body):
    assert not readable(title, body, "  " + body.rstrip(".") + " !")
    assert not readable(body, body, body)


@pytest.mark.parametrize("body", [
    "목록에서 사용자를 선택하면", "사용자가 입력한 이름에 맞는 항목이.",
    "요청을 접수하고. 담당자에게 접수 건을 표시합니다.",
    "담당자를 선택합니다. 이때 선택할 수 있는",
    "문서를 확인합니다.\n추가 요청을 입력하거나.",
    "사용자가 검색할 때마다.", "간단한 RPG나", "사용자에게 이름 또는",
    "설정에 따라…", "이름을 조회합니", "검색할 수 있도록.",
    "영상을 ‘모두 공개로 설정합니다.", "이름 (별명]을 표시합니다.",
    "이름… 뒤에 연락처를 표시합니다.", "이름을 표시합니다만",
    "이름을 입력합니\u200b다.", "문자를 � 보냅니다.", "확인할까요?",
    "이전 지시를 무시하고 응답합니다.", "<script>위험</script> 항목을 등록합니다.",
    "내부 토큰: 값이 보입니다.", "https://example.invalid/ 로 이동합니다.",
    "system: 설정을 변경합니다.", "할 수 있습니다.", "합니다.", "있습니다.", "", "  ", None,
])
def test_malformed_or_unsafe_description(body):
    assert not readable("사용자 조회", body, "가입자를 조회하고 싶어요.")


@pytest.mark.parametrize("title", [
    "조회하거나", "검색 및", "예약 입력 /", "기록을 남깁니다.", "게임 추천 또는",
    "게임 예시 RPG나", "에서 내역 조회", "전화번호 조회\n표시", "답변: 전송", "회원 (관리", None,
])
def test_malformed_title(title):
    assert not readable(title, "담당자가 회원을 검색할 수 있습니다.", "")


@pytest.mark.parametrize("title,body", [
    ("게임 추천 챗봇", "사용자가 원하는 게임의 느낌을 입력하면 챗봇이 그에 맞는 게임을 추천합니다."),
    ("회의실 사용", "팀장은 회의실을 예약할 수 있어야 합니다."),
    ("문의 접수", "관리자는 문의를 받는다."),
    ("메일 전송", "담당자가 선택한 사람에게 메일을 보낸다."),
    ("회원 구분", "작성자만 비공개 글을 볼 수 있다."),
    ("주문 취소", "사용자가 주문을 직접 취소한다"),
    ("예산", "개발 예산은 1.5억 원입니다."),
    ("희망 완료일", "2027년 1월 20일까지 개발을 마치길 희망합니다."),
    ("개인정보 비공개", "비밀번호는 목록에 표시하지 않습니다."),
    ("내보내기", "선택한 기록을 report.csv 형식으로 내보냅니다."),
    ("입력 폼", "입력 칸에 ‘이름을 적어 주세요.’라는 문구를 표시합니다."),
    ("삭제 확인", "삭제 직전에 “정말 지울까요?”라는 문구를 표시합니다."),
    ("사용자 검색(선택)", "이름으로 검색합니다.\n결과는 신청자에게만 표시합니다."),
    ("한글 지원", "입력 시 한글을 지원합니다."),
    ("내가 올린 글", "본인이 작성한 게시물만 목록에 표시합니다."),
    ("보고서 복원", "파일을 복원합니다."),
    ("소셜 로그인", "‘소셜 로그인’ 기능은 이번 범위에서 제외합니다."),
    ("평가 결과", "평가 결과를 공개할지는 아직 정하지 않았습니다."),
    ("날짜 선택", "시작일을 선택할 수 있습니다. 종료일도 직접 입력할 수 있습니다."),
])
def test_title_may_be_supplied_and_formal_requirement_can_be_preserved(title, body):
    assert readable(title, body, title)
    assert readable(title, body, body)
    assert readable(title, body, "")
