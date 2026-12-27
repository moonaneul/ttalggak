"""Do not add recipients, publication rights or excluded scope to a draft."""
from time import monotonic
import pytest

from app.consult_single_slot import resolve_slot
from test_consult_requirements import Local, invoke, make_wire


def test_model_may_not_reopen_a_standalone_exclusion():
    model = Local({"tags": "F", "question": "관리자가 상태를 바꿀 수 있나요?"})
    model.open_dialogue = True
    result = invoke(model, make_wire("상태를 바꾸는 건 이번엔 빼 주세요.")).result
    item, = result.suggested_items
    assert item.state == "EXCLUDED" and result.excluded_item_keys == [item.item_key]
    assert any(q.question_id == "q-primary_action" for q in result.questions)
    assert not any("바꿀" in q.question for q in result.questions)


def decide(question, answer, brief, state="KNOWN"):
    model = Local({"state": state, "quote": answer})
    model.open_dialogue = True
    model.deadline = monotonic() + 20
    resolution = resolve_slot(model, question, answer, brief)
    return resolution, len(model.inputs)


@pytest.mark.parametrize("question,answer,brief,target", [
    ("완료 문자는 누구한테 보낼까요?", "서류를 제출한 직원에게만요.", "담당자가 완료 문자를 보냅니다.", "서류를 제출한 직원에게만"),
    ("반환 안내는 누구에게 보낼까요?", "그 물건 맡긴 손님한테만 보내 주세요.", "반환 안내를 보내고 싶습니다.", "해당 물건을 맡긴 손님에게만"),
    ("재고 알림을 누구에게 전송할까요?", "창고 담당자한테만 보내 주세요.", "재고 알림을 보내야 합니다.", "창고 담당자에게만"),
])
def test_one_vote_for_a_qualified_recipient(question,answer,brief,target):
    items, calls = decide(question, answer, brief)
    assert calls == 1 and len(items) == 1
    title, text, state, kind = items[0]
    assert target in text and "보냅니다." in text
    assert state == "KNOWN" and kind == "CONDITION"
    assert decide(question, answer, brief, "AMBIGUOUS") == ([], 1)


@pytest.mark.parametrize("reply", [
    "전부에게 보내 주세요.", "공장 담당자나 창고 담당자한테만요.", "그분만요.",
    "승인하지 않은 직원에게만요.", "그 직원한테만 보내고 본인도요.", "고객만 빼 주세요.",
    "서류를 제출한 직원에게만요. 팀장에게도 보내요.", "직원에게만 보내지 마세요.",
])
def test_ambiguous_or_compound_recipient_is_not_authorized(reply):
    assert not decide("결과 문자는 누구에게 보낼까요?", reply, "결과 문자를 전송합니다.")[0]


def test_do_not_override_existing_recipients():
    assert not decide("결과 문자를 누구에게만 보낼까요?", "구매자에게만요.", "결과 문자를 판매자에게 보냅니다.")[0]
    assert not decide("결과 문자는 누구에게 보낼까요?", "구매자에게만요.", "결과 문자는 판매자에게만 전송합니다.")[0]
    assert not decide("결과 문자는 누구에게 보낼까요?", "구매자에게만요.", "결과 문자를 판매자에게 보냅니다.")[0]


def test_shared_list_does_not_publish_attached_files():
    brief = "공연 목록을 관객들이 볼 수 있게 해 주세요. 공연마다 배우가 올린 사진도 있어요."
    card = dict(title="공연 목록 조회", text="관객들이 공연 목록을 조회할 수 있습니다.", state="KNOWN")
    model = Local({"items": [card]}, {"items": [card]})
    model.open_dialogue = True
    result = invoke(model, make_wire(brief)).result
    assert "사진" not in str(model.inputs)
    assert "사진" not in str(result.suggested_items)
    assert result.suggested_items[0].title == "공연 목록 조회"
    assert any("사진" in q.question for q in result.questions)


@pytest.mark.parametrize("tail", [
    "공연마다 사진도 공개해야 해요.", "공연마다 사진도 보여 줄 수 있어요.",
    "공연마다 사진도 있어요. 사진은 스태프만 봐요.", "각 공연마다 사진 공개 제한도 있어요.",
    "공연마다 명단도 있어요. 명단도 올려 주세요.",
])
def test_do_not_strip_an_explicit_permission_rule(tail):
    from app.consult_requirements import list_context
    assert not list_context("공연 목록을 관객들이 볼 수 있게 해 주세요. " + tail)


def test_even_a_late_rewrite_cannot_publish_an_attachment():
    from app.consult_v3 import _present_consult
    brief = "독서 모임 회원들이 읽은 책 목록을 다 같이 봤으면 해요. 책마다 감상문도 있어요."
    card = dict(title="책 목록 조회", text="회원들이 책 목록과 감상문을 함께 봅니다.", state="KNOWN")
    model = Local({"items": [card]}, {"items": [card]})
    model.open_dialogue = True
    response = invoke(model, make_wire(brief))
    item, = response.result.suggested_items
    assert item.title == "책 목록 조회" and "함께 조회" in item.text
    item.text = card["text"]
    result = _present_consult(response, [], {"draft-123-brief": brief}, {})
    assert not result.result.suggested_items and not result.used_source_ids
    assert any(q.question_id == "q-clarify_action" for q in result.result.questions)


@pytest.mark.parametrize("writer,viewer", [("생산 담당자","매장 직원"), ("매장 직원","생산 담당자")])
def test_swapping_roles_changes_both_permissions(writer,viewer):
    from app.consult_predicate import particle
    brief = (f"창고별 재고량을 {writer}도 보고 고칠 수 있게 하고, "
             f"{viewer}{particle(viewer,'은는')} 보기만 하게 해 주세요.")
    # The first draft takes '보고' to mean sending a report, not reading.
    proposal = dict(title="재고량 전달", text=f"창고별 재고량을 {writer}에게 보고합니다.", state="KNOWN")
    model = Local(*[{"items":[proposal]} for _ in range(3)])
    model.open_dialogue = True
    result = invoke(model, make_wire(brief)).result
    edit, read = result.suggested_items
    assert writer+"도" in edit.text and "조회하고 수정" in edit.text and viewer not in edit.text
    assert viewer in read.text and "볼 수만" in read.text and writer not in read.text
    assert all("창고별 재고량" in i.text and i.source_ids == ["draft-123-brief"] for i in (edit,read))


@pytest.mark.parametrize("invalid", [
    "재고량을 매장 직원만 보고 고칠 수 있게 하고, 회원은 보기만 하게 해 주세요.",
    "재고량을 매장 직원도 보고 고칠 수 있게 하고, 매장 직원은 보기만 하게 해 주세요.",
    "재고량을 매장 직원도 보고 고칠 수 있게 하고, 고객은 보기만 하게 해 주세요. 단, 주말은 제외해 주세요.",
    "재고량을 매장 직원도 보고 고칠 수 있게 하고, 팀장은 보기만 하게 해 주세요. 판매량도 볼 수 있어요.",
])
def test_never_infer_grants_for_ambiguous_scopes(invalid):
    from app.consult_requirements import role_assignment
    assert not role_assignment(invalid,[dict(state="KNOWN",text="매장 직원이 재고량을 조회합니다.")])


def test_related_asset_readers_do_not_inherit_list_access():
    brief = "참가자들이 제출한 영상 목록을 다 같이 봤으면 해요. 영상마다 촬영 원본도 있어요."
    q = "각 영상의 촬영 원본은 누가 볼 수 있어야 하나요?"
    for reply, expected in [
        ("촬영한 회원 본인과 심사자만요.", "회원 본인 및 심사자만 볼 수 있습니다."),
        ("촬영한 회원 본인만요. 심사자도 못 봐요.", "회원 본인만 볼 수 있습니다. 심사자는 볼 수 없습니다."),
    ]:
        rows,calls = decide(q,reply,brief)
        assert calls == 1 and expected in rows[0][1]
        assert decide(q,reply,brief,"AMBIGUOUS") == ([],1)
    for reply in ("촬영한 회원 본인만요. 회원도 못 봐요.", "촬영한 회원 본인만요. 사실 누구나 가능해요.",
                  "촬영한 회원 본인만요. 심사자도 못 들어요.", "그분이랑 저만요."):
        assert not decide(q,reply,brief)[0]
    assert not decide(q,"촬영한 회원 본인만요.",brief.replace("촬영 원본","썸네일"))[0]


@pytest.mark.parametrize("fragment,label", [
    ("내역을 공유하는 건 할지 말지","내역 공유하기"),
    ("합격 후 결과를 알려 주는 것은 할지 말지는","합격 후 결과 알리기"),
    ("증빙을 올려 주는 건 할지 말지","증빙 올리기"),
])
def test_unfinished_choice_never_becomes_a_heading(fragment,label):
    from app.consult_language import scope_label
    from app.consult_surface_check import readable, readable_question, usable_title
    assert scope_label(fragment) == label and usable_title(label)
    assert not usable_title(fragment)
    assert not readable("선택",f"‘{fragment}’ 항목의 포함 여부는 아직 정해지지 않았습니다.",fragment)
    assert not readable_question(f"이번 범위에 ‘{fragment}’ 기능을 포함할까요?")
