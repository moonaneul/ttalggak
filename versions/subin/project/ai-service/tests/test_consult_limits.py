"""Synthetic quantity, admission, checkout and time semantics. No provider calls."""
import pytest

from app.consult_limits import compatible, derive


def draft(source):
    rows = derive(source)
    assert rows
    for row in rows:
        assert set(row) == {"title", "text"}
        assert row["title"] and row["title"] != row["text"] and row["text"].endswith("니다.")
        assert compatible(source, row["text"])
    return " ".join(row["text"] for row in rows)


@pytest.mark.parametrize("noun,qty,n", [
    ("떡", "스무", 20), ("엽서", "열다섯", 15), ("단추", "서른두", 32), ("머핀", "24", 24)
])
def test_total_can_meet_inclusive_boundary_after_correction(noun, qty, n):
    brief = (f"온라인에서 {noun} 주문을 받아요. 여러 종류 섞어서 {qty} 개만 넘으면 돼요. "
             f"딱 {qty} 개도 받아요. 합쳐서 모자라면 주문을 막고 몇 개 더 골라야 하는지 보여 주세요. "
             "사이트 제작비는 95만 원입니다. 희망 완료일은 2027년 3월 21일입니다.")
    body = draft(brief)
    assert all(word in body for word in (noun, "합쳐", f"{n}개 이상", f"{n}개 미만", "막고", "부족한 수량"))
    assert not any(word in body for word in ("95", "원입니다", "2027"))
    assert not compatible(brief, f"{n}개 초과만 주문 가능합니다.")
    assert not compatible(brief, f"{n}개 이하만 주문 가능합니다.")


@pytest.mark.parametrize("source,feature", [
    ("단체 예약은 최대 15명까지 가능합니다.", "15명 이하"),
    ("최소 여섯 개부터 주문을 받아요.", "6개 이상"),
    ("최대 세 팀까지 신청할 수 있습니다.", "3팀 이하"),
    ("공구 주문은 15개 이상 가능합니다.", "15개 이상"),
])
def test_simple_limits_remain_on_the_existing_path(source, feature):
    assert not derive(source)
    assert compatible(source, feature)
    inverse = "이상" if "이하" in feature else "이하"
    assert not compatible(source, feature[:-2] + inverse)


@pytest.mark.parametrize("case,point,other", [
    ("주문을 넣는 건에만요", "주문", "수령"), ("찾아가는 건에만요", "수령", "주문"),
    ("방문하는 경우에만요", "방문", "결제"), ("결제하는 경우에만요", "결제", "방문")
])
def test_display_price_at_correct_event(case, point, other):
    brief = f"포장 할인 천 원이 주문서에 찍히면 좋겠어요. 저녁 6시 전에 {case}. 개발 예산은 85만 원이에요."
    body = draft(brief)
    assert f"{point} 시각이 18시 전" in body and "포장 할인 1,000원" in body
    assert "85" not in body
    assert not compatible(brief, body.replace(point + " 시각", other + " 시각"))
    assert not compatible(brief, body.replace("18시 전", "18시 후"))
    assert not compatible(brief, body.replace("18시 전", "17시 전"))
    assert not compatible(brief, body.replace("1,000원", "10,000원"))


def test_non_order_charge_and_development_cost_are_distinct():
    body = draft("적립금 이천 원을 영수증에 표시해 주세요. 오후 3시 전에 방문하는 경우만요. 개발비는 130만 원.")
    assert "방문 시각이 15시 전" in body and "영수증" in body and "적립금 2,000원" in body


@pytest.mark.parametrize("group,event,first,second,quota,n", [
    ("집", "낭독회", "어른", "아이", "스물다섯", 25),
    ("가족", "탐방", "성인", "어린이", "서른", 30),
    ("단체", "실습", "강사", "수강생", "16", 16)
])
def test_headcount_not_form_count(group,event,first,second,quota,n):
    brief = (f"한 {group}에서 여러 명이 와도 {event} 신청서는 하나만 쓰고 {first}이랑 {second} 수를 따로 적게 해 주세요. "
             f"한 회에 {quota} 명까지 받는데 {second}도 한 자리예요. 꽉 차면 그 회만 신청을 닫아 주세요.")
    body = draft(brief)
    assert len(derive(brief)) == 2
    assert all(x in body for x in (group, event, "하나만", first, second, "따로", f"{n}명까지", "한 자리", "해당 회차", "신청만 마감"))
    assert not compatible(brief, body.replace(f"{n}명까지", f"{n+1}명까지"))
    assert not derive(brief.replace("그 회만", "전체"))


@pytest.mark.parametrize("brief", [
    "예약은 최대 7명, 최소 2명까지 가능할까요?",
    "최소 4명인지 6명인지 아직 고민 중입니다.",
    "주문은 최소 5개부터 받아요. 회원만 결제할 수 있어요.",
    "할인 천 원을 영수증에 표시해 주세요. 오후 3시 전 주문 또는 방문하는 경우만요.",
    "홈페이지 만드는 덴 60만 원까지 쓸 수 있어요.",
    "한 회에 13명까지 받아요. 가족은 다릅니다.",
    "3명 이상 구매하면 할인을 적용해 주세요.",
    "작업 기한은 한 달 정도입니다.",
    "관리자만 예약하고 명단을 공개해 주세요.",
    "포장 할인 천 원을 주문서에 표시해 주세요.",
    "예약 4명 이상은 안 받아요.",
    "접수는 30명까지 가능합니다. 개인정보는 지워야 합니다.",
])
def test_ambiguous_or_incomplete_sources_delegate(brief):
    assert derive(brief) == []


def test_distinct_role_limits_use_their_own_quantities():
    brief = "회원은 최대 8개, 비회원은 최대 3개입니다."
    assert compatible(brief, "비회원은 최대 세 개입니다. 회원은 최대 여덟 개입니다.")
    assert not compatible(brief, "비회원은 최대 8개, 회원은 최대 3개입니다.")
    assert not compatible(brief, "회원은 8개 이상입니다.")
    assert compatible(brief, "회원과 비회원이 구매합니다.")
    assert compatible("세 명이 신청했어요.", "신청을 받습니다.")


def test_daily_elapsed_time_example_is_not_a_single_deadline():
    brief = "사용 시작하고 끝난 시각을 치면 몇 시간 쓴 건지 나오게요. 밤 10시부터 이튿날 새벽 2시면 4시간이잖아요."
    assert compatible(brief, "시작과 종료 시각으로 경과 시간을 표시합니다. 예를 들어 밤 10시부터 이튿날 새벽 2시까지는 4시간입니다.")


def test_missing_limits_and_inverse_block_condition():
    assert compatible("최소 7명부터 신청할 수 있다.", "신청 기능을 제공합니다.")
    assert compatible("최소 7명부터 신청할 수 있다.", "7명 미만은 신청을 차단합니다.")
    assert not compatible("최소 7명부터 신청할 수 있다.", "7명 이상은 신청을 차단합니다.")
    assert not compatible("최소 7명부터 신청할 수 있다.", "최소 9명이어야 신청합니다.")


def test_relative_event_identity_and_unit_equivalence():
    brief = "방문 3시간 전까지 직접 취소할 수 있습니다."
    assert compatible(brief, "방문 시각 180분 전까지 직접 취소합니다.")
    assert not compatible(brief, "주문 3시간 전까지 직접 취소합니다.")
    assert not compatible(brief, "방문 3시간 후에 직접 취소합니다.")
    assert compatible(brief, "직접 취소할 수 있습니다.")


def test_discarded_offer_is_not_a_confirmed_limit():
    source = "봉투 두 장까지 무료로 할까 했는데 아니요. 한 장만 무료고 그다음부터 장당 300원이에요."
    assert compatible(source, "한 장 이상 요청하면 첫 장은 무료이고 이후 한 장당 300원씩 부과합니다.")
    assert compatible("스무 개만 넘으면 돼요. 딱 스무 개도 받아요.", "20개만 넘으면 돼요. 20개도 받아요.")
