from types import SimpleNamespace

from app.main import app
from app.recommend_v3 import search_alternative


def test_partial_exact_object_requires_implementation_and_does_not_replace_direct_result():
    item = SimpleNamespace(item_id="menu", title="보관 위치", text="택배 보관 위치를 배정하고 저장한다.")
    direct = SimpleNamespace(evidence=SimpleNamespace(member_id="direct"), item=item)
    partial = SimpleNamespace(evidence=SimpleNamespace(member_id="partial"), item=item,
                              excerpt="택배 보관 위치를 표시하는 조회 화면을 구현했다.", score=1.0)
    copy_only = SimpleNamespace(evidence=SimpleNamespace(member_id="copy"), item=item,
                               excerpt="택배 보관 위치를 안내하는 홍보 문구를 표시하도록 구현했다.", score=2.0)
    ranked = [("direct", {"menu": (direct, True)})]
    assert search_alternative([partial, copy_only], ranked) is partial
    assert search_alternative([copy_only], ranked) is None
    assert search_alternative([partial], []) is None
