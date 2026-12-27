"""Grounded revision and explicit conditions across unrelated domains."""
from time import monotonic

import pytest

from app.consult_fidelity import alternative, main_clause, polish, unusable_title
from app.consult_requirements import grounded, SCHEMA, interpret
from app.consult_revise import edit, loss
from app.consult_v3 import draft_context
from contracts.v3.adapters.models import ConsultRequest
from test_consult_v3 import make_wire


def known(title,body):
    return dict(title=title,text=body,state="KNOWN")


@pytest.mark.parametrize("source,title,action",[
    ("보고서를 압축 파일로 받고 싶어요.","보고서 조회","내려받을"),
    ("도서관 소식지를 PDF로 받게 해 주세요.","도서관 소식지 수신","내려받을"),
    ("한 달 동안 들어온 주문을 지점별로 묶어 볼래요.","주문 묶기","묶어 볼 수"),
    ("기사가 방문한 주소를 목록에 담는 걸 부탁해요.","방문 주소 조회","담을 수"),
    ("참가자가 제출한 사진을 화보에 넣게 해주세요.","제출 사진 조회","넣을 수"),
    ("반환한 책의 수를 합산하고요.","책 수 조회","합산합니다"),
    ("배달원이 배송 결과를 쓰게 하려 해요.","배송 결과 작성","쓸 수"),
    ("팀원이 작업 일지를 저장하고 싶습니다.","작업 일지 저장","저장할 수"),
])
def test_actor_and_result_survive(source,title,action):
    row=alternative(source,known(title,"기록을 확인합니다."))
    assert row and action in row["text"]
    assert grounded([row],source)
    assert not unusable_title(row["title"])


@pytest.mark.parametrize("text",[
    "쿠폰을 넣고 싶어요. 배송비는 아직 논의 중이에요.",
    "쿠폰을 넣게 해 주세요. 쿠폰 사용은 금지입니다.",
    "쿠폰을 넣고 싶어요. 다만 미리 결제하지 않아요.",
    "쿠폰을 넣는 기능을 제외하고 싶어요.",
    "쿠폰을 쓰지 않고 싶어요.",
])
def test_no_silent_loss_of_restrictions(text):
    assert not alternative(text,known("쿠폰 선택","쿠폰을 선택합니다."))


def test_grounded_role_and_group():
    assert "번역 담당자가" in main_clause("제가 자료를 올려요.","저는 번역을 맡고 있습니다.")
    assert main_clause("제가 자료를 올려요.","계약이 복잡해요.")=="제가 자료를 올려요."
    row=polish(known("작성자별 답안 조회","답안을 봅니다."),"작성자가 과목별로 답안을 봅니다.")
    assert row["title"]=="과목별 답안 조회"


def test_revise_incomplete_or_unsafe_suggestion():
    source="복지관 강사가 반별로 수업 시간을 입력하면 월말 보고서에 합계를 보여 주세요."
    before=known("수업 시간 조회","강사가 수업 시간을 입력하면 합계를 표시합니다.")
    after=known("수업 시간 합계 조회","복지관 강사가 반별로 수업 시간을 입력하면 월말 보고서에 합계를 표시합니다.")
    unsafe=known("수업 시간 삭제","복지관 강사가 반별로 수업 시간을 입력하면 월말 보고서에서 합계를 삭제합니다.")
    assert loss(source,[before])[0]>loss(source,[after])[0]

    class Reviewer:
        port=1
        deadline=monotonic()+60
        open_dialogue=True
        def generate(self,*args,**kwargs):
            return {"items":[self.row]}

    reviewer=Reviewer()
    for proposal,expected in [(unsafe,before),(after,after)]:
        reviewer.row=proposal
        assert edit(reviewer,source,[before],SCHEMA,grounded)==[expected]


def test_single_pending_feature_uses_indexed_opt_in():
    class Client:
        deadline=monotonic()+60
    wire=ConsultRequest.model_validate(make_wire("행사 전 알림 기능을 넣을지는 아직 미정입니다."))
    prompt,quotes,*_=draft_context(wire)
    assert interpret(wire,Client(),prompt,quotes) is None
