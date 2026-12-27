from app.consult_rewrite import verified, recover_actions
from contracts.v3.adapters.models import Item


def row(quote="주문서를 보고 싶어요", title="주문서 조회", text="주문서를 조회할 수 있습니다."):
    return {"quote": quote, "title": title, "text": text}


def test_model_cannot_expand_a_quote_into_fees_login_or_unasked_automatic_work():
    brief = "우리 납품 주문서를 보고 싶어요."
    assert verified(row(), brief)
    for wrong in (
        row(quote="거래 명세표"),
        row(title="회원 주문서 조회"),
        row(text="회원 가입 후 주문서를 조회합니다."),
        row(text="자동으로 주문서 문자 알림을 발송합니다."),
        row(text="주문서 2장을 조회합니다."),
        row(text="주문서를 보고 싶어요."),
        row(text="주문서 또는"),
        row(text="주문서를 조회하고 승인합니다."),
    ):
        assert not verified(wrong, brief)


def test_rewrite_has_no_authority_over_saved_scope_or_unverified_sources():
    class Model:
        def generate(self, *args, **kwargs):
            raise AssertionError("no model call expected")

    excluded = Item(item_key="old", item_id="old", title="주문서 조회", text="주문서 조회 제외",
                    source_ids=["active"], kind="FEATURE", state="EXCLUDED")
    assert not recover_actions(Model(), ("주문서를 보고 싶어요.", ""), 17, {}, {})
    assert not recover_actions(Model(), ("주문서를 보고 싶어요.", "sid"), 17, {}, {"old": excluded})


def test_limited_rewrite_can_only_add_a_grounded_action_and_still_requires_selection():
    class Model:
        deadline = float("inf")
        port = 8080

        def generate(self, data, *_args, **kwargs):
            assert set(data) == {"의뢰"}
            return {"actions": [row(), row(), row(text="주문서를 5시간 전에 취소합니다.")]}

    item, = recover_actions(Model(), ("납품 주문서를 보고 싶어요.", "valid-source"), 21, {}, {})
    assert item.kind == "FEATURE" and item.state == "KNOWN"
    assert item.source_ids == ["valid-source"] and item.title == "주문서 조회"


def test_second_pass_respects_the_remaining_request_budget():
    class Model:
        deadline = 0

    assert recover_actions(Model(), ("주문서를 보고 싶어요.", "valid-source"), 21, {}, {}) == []


def test_required_display_operations_remain_coherent():
    from app.consult_rewrite import concrete_request, explicit_action

    for text, expected in [
        ("남은 표가 몇 장인지 올리고 싶습니다.", "남은 표 수 등록"),
        ("지점별 교환 건수를 한눈에 봐야 합니다.", "지점별 교환 건수 조회"),
        ("올해 내역만 엑셀로 내려받는 것도 필수입니다.", "올해 내역 엑셀 다운로드"),
    ]:
        raw = Item(item_key="scope_1", item_id="user", title=text, text=text, source_ids=["brief"],
                   kind="FEATURE", state="KNOWN")
        assert concrete_request(text)
        updated = explicit_action(raw)
        assert updated.title == expected and updated.text.endswith("합니다.")
        assert updated.source_ids == raw.source_ids
