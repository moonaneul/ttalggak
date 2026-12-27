"""A known construction should depend on who does what, not the industry."""
import pytest
from app.consult_brief import structured, separate, term
from app.consult_intent import read_narrative


@pytest.mark.parametrize("source,required",[
    ("출근한 순서대로 사번을 등록하면 즉시 명단이 생성되는 화면을 원합니다.", ("출근한 순서대로","사번을","즉시","명단을")),
    ("도서관에서 QR을 학생이 찍으면 사서가 올린 강좌표가 스마트폰에 나왔으면 합니다.",("도서관","학생","사서","강좌표","스마트폰")),
    ("강연 참가자에게 순번을 중복 없이 뽑아서 배정하는 기능이 필요합니다.", ("강연 참가자","순번","중복","추첨")),
    ("작성한 기사는 기자와 데스크만 미리 볼 수 있습니다. 데스크가 승인해야 독자에게도 보여야 합니다.",("기사","기자와 데스크만","데스크 승인 후에만","독자")),
    ("연락처를 한 곳에서 변경하면 안내장과 주소록에도 함께 반영되게 해주세요.",("연락처","안내장과 주소록","같은 값")),
    ("동물마다 접종한 날짜를 달력에서 골라 저장하고 마지막으로 접종한 지 며칠 지났는지 확인하고 싶어요.",("동물마다","달력에서","접종한 날짜","며칠")),
    ("작가로 작품을 검색합니다. 검색한 작품 중 대출 가능한 것만 골라 볼 수 있어야 합니다.",("작가","작품","원하면","대출 가능한 것만")),
    ("버스를 선택하면 터미널로, 지하철을 선택하면 공원으로 길 안내가 되도록 해요.",("버스를 선택하면 터미널로","지하철을 선택하면 공원으로")),
])
def test_conditional_operand_alignment(source,required):
    rows=structured(source)
    assert rows
    rendered=" ".join(r["text"] for r in rows)
    assert all(s in rendered for s in required)
    assert all(r["title"]!=source and r["text"]!=source and r["text"].endswith("니다.") for r in rows)


@pytest.mark.parametrize("sentence",["이용료는 4만 원입니다.","티켓은 2028년 6월 4일까지 받습니다.",
    "홈페이지에서 판매할 옷은 3만 원입니다.","거래할 때 기한은 2027년 3월 4일까지입니다."])
def test_product_fee_and_user_deadline_are_not_project_terms(sentence):
    assert term(sentence) is None and separate(sentence)==sentence


def test_only_explicit_project_terms_leave_the_action():
    source="신청을 받습니다. 앱 개발에는 75만 원까지 쓸 수 있어요. 사이트 납품은 2028년 1월 3일까지 부탁합니다."
    assert separate(source)=="신청을 받습니다."
    assert term("앱 개발에는 75만 원까지 쓸 수 있어요.")==("budget","75만 원")


def test_a_concrete_request_can_retry_one_failed_interpretation():
    class Sample:
        port=0
        deadline=float('inf')
        calls=0
        def generate(self,*args,**kwargs):
            self.calls+=1
            if self.calls==1:
                return {'definite':[{'title': '내용', 'text':'게시판에서 78개를 표시합니다.'}]}
            return {'definite':[{'title':'기증 내역 표시','text':'선택한 날짜의 기증 내역을 표시합니다.'}]}
    selected={}
    model=Sample()
    assert read_narrative(model,('날짜를 고르면 그날 기증 내역이 나왔으면 합니다.','brief'),11,selected,{},True)
    assert model.calls==2
    assert next(iter(selected.values())).text=='선택한 날짜의 기증 내역을 표시합니다.'
