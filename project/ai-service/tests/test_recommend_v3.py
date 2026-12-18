"""FR-28 transport, evidence ownership, ranking and failure regression."""
from hashlib import sha256
import json
from pathlib import Path
from urllib.error import URLError

from fastapi.testclient import TestClient
import pytest

from app import change_v3
from app.main import app
from app.recommend_v3 import MAX_PAIRS, recommendation_basis, shortlist
from contracts.v3.adapters.models import RecommendOK, RecommendRequest, validate_pair


EXAMPLE = Path(__file__).resolve().parents[2] / "contracts/v3/examples/RECOMMEND_request.json"
TOKEN = "fixture-only"


def source(sid, kind, text, version=1):
    return {"source_id": sid, "kind": kind, "role": "CANDIDATE_UNCONFIRMED", "version": version,
            "content_hash": sha256(text.encode()).hexdigest(), "text": text, "document_id": None,
            "start_offset": 0, "end_offset": len(text)}


def add_candidate(wire, member, text, skills=("Spring",)):
    sid = f"experience-{member}-v1"
    wire["sources"].append(source(sid, "PROFILE", text))
    wire["payload"]["candidates"].append({
        "member_id": member, "profile_revision": 1, "skills": list(skills),
        "experiences": [{"experience_id": member, "title": "작업 경험", "implemented_features": [text],
                         "source_id": sid}],
    })


@pytest.fixture
def wire(monkeypatch):
    monkeypatch.setenv("AI_SERVICE_TOKEN", TOKEN)
    monkeypatch.setenv("AI_LOCAL_MODEL_PORT", "17865")
    monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN", TOKEN)
    body = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    item = body["payload"]["posting"]["items"][0]
    body["sources"] = [source("s-posting", "POSTING", f"[사용 대상: CUSTOMER]\n{item['title']}\n{item['text']}")]
    body["payload"]["candidates"] = []
    add_candidate(body, "7", "방문 3시간 전까지 예약 취소, 이후 매장 전화 안내를 구현")
    add_candidate(body, "8", "예약 화면에서 사용자가 직접 일정을 철회하도록 구현", ("Django",))
    add_candidate(body, "9", "Spring Boot로 창고 물건 재고 수량을 집계")
    return body


def post(wire, **headers):
    data = json.dumps(wire, ensure_ascii=False).encode()
    return TestClient(app).post("/internal/v3/analyses", content=data, headers={
        "X-Internal-Token": TOKEN, "X-Request-SHA256": sha256(data).hexdigest(), **headers,
    })


@pytest.fixture
def fake_model(monkeypatch):
    calls = []
    def generate(payload, *_args, **_kwargs):
        calls.append(payload)
        experiences = payload["requirements"][0]["experiences"]
        return {
            "direct": [e["ref"] for e in experiences if "3시간" in e["excerpt"]],
            "similar": [e["ref"] for e in experiences if "철회" in e["excerpt"]],
        }
    monkeypatch.setattr(change_v3, "ask_local_json", generate)
    return calls


def test_java_shaped_wire_returns_direct_and_similar_experiences(wire, fake_model):
    wire["sources"].append(source("profile-PRIVATE", "PROFILE", "비공개 강의 실무 자료"))
    body = post(wire).json()
    validate_pair(RecommendRequest.model_validate(wire), RecommendOK.model_validate(body))
    direct, related = body["result"]["candidates"]
    assert direct["member_id"] == "7" and direct["matched_item_ids"] == ["item-cancel"]
    assert related["member_id"] == "8" and related["unverified_item_ids"] == ["item-cancel"]
    assert direct["source_ids"] == ["experience-7-v1"]
    assert related["source_ids"] == ["experience-8-v1"]
    assert "유사 구현 기록" in related["reasons"][0] and "확인 필요" in related["reasons"][1]
    assert "비공개 강의" not in str(fake_model) and "PRIVATE" not in str(body)
    assert set(body["used_source_ids"]) == {"s-posting", "experience-7-v1", "experience-8-v1"}


@pytest.mark.parametrize("change", [
    "stale_id", "stale_hash", "duplicate_candidate", "duplicate_experience", "shared_source",
    "foreign_source_id", "inconsistent_version", "unsupported_source_kind", "historical_source",
    "tampered_summary", "invented_summary", "wrong_offset", "mispaired_posting",
])
def test_inconsistent_basis_never_calls_model(wire, fake_model, change):
    posting = wire["payload"]["posting"]
    candidates = wire["payload"]["candidates"]
    experience = candidates[0]["experiences"][0]
    proof = wire["sources"][1]
    if change == "stale_id":
        wire["context"]["posting_revision_id"] = "posting-1"
    elif change == "stale_hash":
        posting["snapshot_hash"] = "b" * 64
    elif change == "duplicate_candidate":
        candidates.append(candidates[0])
    elif change == "duplicate_experience":
        candidates[1]["experiences"][0]["experience_id"] = experience["experience_id"]
    elif change == "shared_source":
        candidates[1]["experiences"][0]["source_id"] = experience["source_id"]
    elif change == "foreign_source_id":
        proof["source_id"] = experience["source_id"] = "experience-other-v1"
    elif change == "inconsistent_version":
        proof["version"] = 2
    elif change == "unsupported_source_kind":
        proof["kind"] = "APPLICATION"
    elif change == "historical_source":
        proof["role"] = "HISTORICAL_REFERENCE"
    elif change == "tampered_summary":
        proof["content_hash"] = "c" * 64
    elif change == "invented_summary":
        experience["implemented_features"] = ["문자 API로 예약 변경을 발송"]
    elif change == "wrong_offset":
        proof["end_offset"] += 1
    elif change == "mispaired_posting":
        posting["items"][0]["text"] = "이전 공고의 조건"
    response = post(wire)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert not fake_model


@pytest.mark.parametrize("output", [
    [], {"direct": [4], "similar": []}, {"direct": [True], "similar": []},
    {"direct": [1], "similar": [1]}, {"direct": [1, 1], "similar": []},
    {"direct": [], "similar": [], "member_id": "other"},
])
def test_untrusted_model_output_fails_without_candidate(wire, monkeypatch, output):
    monkeypatch.setattr(change_v3, "ask_local_json", lambda *_a, **_k: output)
    reply = post(wire)
    assert reply.status_code == 502
    assert reply.json()["result"] is None and reply.json()["error"]["code"] == "OUTPUT_INVALID"


def test_model_cannot_confirm_an_unverified_numeric_condition(wire, monkeypatch):
    def generate(payload, *_args, **_kwargs):
        rows = payload["requirements"][0]["experiences"]
        return {"direct": [next(r["ref"] for r in rows if "철회" in r["excerpt"])], "similar": []}
    monkeypatch.setattr(change_v3, "ask_local_json", generate)
    candidate, = post(wire).json()["result"]["candidates"]
    assert candidate["matched_item_ids"] == []
    assert candidate["unverified_item_ids"] == ["item-cancel"]


def test_excluded_undecided_and_skill_only_stay_out_of_model(wire, fake_model):
    items = wire["payload"]["posting"]["items"]
    items.extend([{**items[0], "item_id": id_, "title": id_, "source_ids": [], "state": state}
                  for id_, state in (("only-excluded", "EXCLUDED"), ("pending", "UNDECIDED"))])
    wire["payload"]["candidates"].append({
        "member_id": "keyword-only", "profile_revision": 1, "skills": ["예약", "Spring"], "experiences": [],
    })
    body = post(wire).json()
    assert "only-excluded" not in str(body) and "only-excluded" not in str(fake_model)
    assert "pending" not in str(fake_model)
    assert "keyword-only" not in str(body)
    assert all("pending" in c["unverified_item_ids"] for c in body["result"]["candidates"])


def test_empty_scope_is_not_an_error(wire, fake_model, monkeypatch):
    monkeypatch.delenv("AI_LOCAL_MODEL_PORT")
    wire["payload"]["posting"]["items"][0]["state"] = "UNDECIDED"
    response = post(wire)
    assert response.status_code == 200
    assert response.json()["result"] == {"outcome": "NO_CANDIDATES", "candidates": []}
    assert not fake_model


@pytest.mark.parametrize(("error", "status", "code"), [
    (TimeoutError(), 504, "MODEL_TIMEOUT"), (URLError("offline"), 503, "MODEL_UNAVAILABLE"),
    (json.JSONDecodeError("invalid", "", 0), 502, "OUTPUT_INVALID"),
])
def test_transport_failure_keeps_result_empty(wire, monkeypatch, error, status, code):
    def fail(*_args, **_kwargs):
        raise error
    monkeypatch.setattr(change_v3, "ask_local_json", fail)
    response = post(wire)
    assert response.status_code == status
    assert response.json()["result"] is None
    assert response.json()["error"]["code"] == code


def test_authentication_and_wire_sha_are_checked_first(wire, fake_model):
    assert post(wire, **{"X-Internal-Token": "different"}).status_code == 401
    assert post(wire, **{"X-Request-SHA256": "0" * 64}).status_code == 400
    assert not fake_model


def test_shortlist_coverage_is_explicit_and_deterministic(wire):
    for member in range(10, 45):
        add_candidate(wire, str(member), "별도 사내 문서 등록 시스템 구현")
    original = RecommendRequest.model_validate(wire)
    pairs, limited = shortlist(original, recommendation_basis(original))
    assert limited and len(pairs) == MAX_PAIRS
    assert [p.evidence.member_id for p in pairs[:2]] == ["7", "8"]
    wire["payload"]["candidates"].reverse()
    reverse = RecommendRequest.model_validate(wire)
    assert shortlist(reverse, recommendation_basis(reverse)) == (pairs, limited)


def test_shared_v3_fixture_keeps_inline_optional_sources(wire, monkeypatch):
    monkeypatch.setattr(change_v3, "ask_local_json", lambda *_a, **_k: {"direct": [1], "similar": []})
    body = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    response = post(body)
    assert response.status_code == 200
    candidate, = response.json()["result"]["candidates"]
    assert candidate["member_id"] == "member-7" and candidate["source_ids"] == ["s-profile"]



def test_explicit_denials_do_not_enter_semantic_evidence(wire, fake_model):
    add_candidate(wire, "10", "예약 취소 기능 구현 경험이 없습니다.")
    add_candidate(wire, "11", "예약 취소 구현 경험 없음. 물류 재고 수량 조회 구현.")
    result = post(wire).json()["result"]
    assert {candidate["member_id"] for candidate in result["candidates"]} == {"7", "8"}
    assert "경험 없음" not in str(fake_model) and "경험이 없습니다" not in str(fake_model)
    assert "물류 재고 수량 조회" in str(fake_model)


def test_relevant_search_omission_stays_unverified(wire, fake_model):
    add_candidate(wire, "10", "매장 예약 취소 목록과 취소 내역 조회를 구현했다")
    add_candidate(wire, "11", "예약 취소 기능은 구현 예정입니다")
    candidates = post(wire).json()["result"]["candidates"]
    assert [c["member_id"] for c in candidates] == ["7", "8", "10"]
    alternative = candidates[-1]
    assert alternative["matched_item_ids"] == []
    assert alternative["unverified_item_ids"] == ["item-cancel"]
    assert alternative["source_ids"] == ["experience-10-v1"]
    assert "검색된 구현 기록" in alternative["reasons"][0]


def test_search_does_not_pad_empty_semantic_result(wire, monkeypatch):
    monkeypatch.setattr(change_v3, "ask_local_json", lambda *_a, **_k: {"direct": [], "similar": []})
    assert post(wire).json()["result"] == {"outcome": "NO_CANDIDATES", "candidates": []}


def test_owner_diversity_and_original_evidence(wire):
    for n in range(10,44):
        add_candidate(wire, str(n), "주문 변경 기능을 구현했습니다. 이력을 확인했습니다.")
    request = RecommendRequest.model_validate(wire)
    pairs, limited = shortlist(request, recommendation_basis(request))
    assert limited and len({p.evidence.member_id for p in pairs}) == MAX_PAIRS
    assert all(p.excerpt in p.evidence.text for p in pairs)


def test_entity_plus_action_and_repeated_tail():
    from app.recommend_v3 import concepts, experience_excerpt
    text = "자재 입출고 이력을 구현했습니다. 변경 이력을 확인했습니다."
    terms = concepts("창고로 물건이 들어온 날짜")
    assert terms and not concepts("담당 부서를 검색")
    assert experience_excerpt(text, {"변경", "이력을"}, intent=terms,
                              frequencies={"변경 이력을 확인했습니다.": 26}) == text.split(". ")[0] + "."


def feature_request(wire, *descriptions):
    wire["payload"]["posting"]["items"] = []
    wire["payload"]["candidates"] = []
    wire["sources"] = []
    for i, text in enumerate(descriptions):
        sid = f"post-{i}"
        wire["sources"].append(source(sid, "POSTING", text))
        wire["payload"]["posting"]["items"].append(dict(
            item_id=f"feature-{i}", item_key=f"requested-{i}", kind="FEATURE",
            title="의뢰 범위", text=text, state="KNOWN", source_ids=[sid]))


def add_experience(wire, member, exp, text):
    candidate = next(c for c in wire["payload"]["candidates"] if c["member_id"] == member)
    sid = f"experience-{exp}-v1"
    wire["sources"].append(source(sid, "PROFILE", text))
    candidate["experiences"].append(dict(experience_id=exp, title="업무", implemented_features=[text],
                                         source_id=sid))


def test_one_item_two_actions_preserves_offsets_original_id_and_partial_scope(wire, monkeypatch):
    requested = "🛠 장비 대여 신청과 장비 반납 기한 알림을 제공합니다."
    feature_request(wire, requested)
    apply = "공방의 장비 대여 신청 기능을 구현했습니다."
    notify = "장비 반납 기한 알림을 구현했습니다."
    add_candidate(wire, "7", apply)
    add_candidate(wire, "8", apply)
    add_experience(wire, "8", "22", notify)
    request = RecommendRequest.model_validate(wire)
    pairs, limited = shortlist(request, recommendation_basis(request))
    assert not limited and len(pairs) == 6
    assert {requested[p.start:p.end] for p in pairs} == {
        "🛠 장비 대여 신청", "장비 반납 기한 알림을 제공합니다."}
    assert all(p.item == request.payload.posting.items[0] for p in pairs)

    def generate(payload, *_args, **_kwargs):
        groups = payload["requirements"]
        assert [g["details"] for g in groups] == [
            "🛠 장비 대여 신청", "장비 반납 기한 알림을 제공합니다."]
        # The provider cannot assign the application excerpt to the alert too.
        return {"direct": list(range(1, len(pairs) + 1)), "similar": []}

    monkeypatch.setattr(change_v3, "ask_local_json", generate)
    response = post(wire).json()
    validate_pair(request, RecommendOK.model_validate(response))
    full, partial = response["result"]["candidates"]
    assert full["member_id"] == "8" and full["matched_item_ids"] == ["feature-0"]
    assert full["unverified_item_ids"] == []
    assert full["source_ids"] == ["experience-8-v1", "experience-22-v1"]
    assert partial["member_id"] == "7" and partial["unverified_item_ids"] == ["feature-0"]
    assert partial["matched_item_ids"] == [] and partial["source_ids"] == ["experience-7-v1"]
    assert len(partial["reasons"]) == 2
    assert apply in partial["reasons"][0] and notify not in str(partial)
    assert "확인 필요" in partial["reasons"][1] and "반납 기한 알림" in partial["reasons"][1]


def test_conflicting_actions_rejected_even_if_provider_returns_direct(wire, monkeypatch):
    feature_request(wire, "수리할 기계마다 작업할 사람을 지정해 주세요.")
    add_candidate(wire, "7", "장소별 작업대 시간 예약 화면을 구현했습니다.")
    add_candidate(wire, "8", "정비 현장 업무 담당자 배정 기능을 구현했습니다.")
    monkeypatch.setattr(change_v3, "ask_local_json",
                        lambda *_a, **_k: {"direct": [1, 2], "similar": []})
    chosen, = post(wire).json()["result"]["candidates"]
    assert chosen["member_id"] == "8"
    assert chosen["source_ids"] == ["experience-8-v1"]


@pytest.mark.parametrize(("one", "two", "first", "second"), [
    ("책 검색을 하고,", "빌린 책을 반납했는지 확인하고 싶습니다.",
     "도서관 책 검색 화면을 구현했습니다.", "서점에 도서 반납 확인 기능을 납품했습니다."),
    ("강사 일정을 조회하고,", "수강료를 냈는지도 확인하고 싶습니다.",
     "문화 센터에 강사 일정 조회 모듈을 납품했습니다.", "수강료 납부 확인을 구현했습니다."),
])
def test_repeated_titles_independent_experience_and_owner_priority(
        wire, monkeypatch, one, two, first, second):
    feature_request(wire, one, two)
    for i in range(10, 29):
        add_candidate(wire, str(i), first)
    add_candidate(wire, "29", first)
    add_experience(wire, "29", "100", second)
    request = RecommendRequest.model_validate(wire)
    pairs, limited = shortlist(request, recommendation_basis(request))
    assert limited and len(pairs) == 30
    assert pairs[0].excerpt == first and pairs[15].excerpt == second
    assert pairs[0].evidence.member_id == pairs[15].evidence.member_id == "29"
    monkeypatch.setattr(change_v3, "ask_local_json",
                        lambda *_a, **_k: {"direct": [1, 2, 16], "similar": []})
    complete, partial, *_ = post(wire).json()["result"]["candidates"]
    assert complete["member_id"] == "29"
    assert complete["matched_item_ids"] == ["feature-0", "feature-1"]
    assert complete["source_ids"] == ["experience-29-v1", "experience-100-v1"]
    assert partial["matched_item_ids"] == ["feature-0"]
    assert partial["unverified_item_ids"] == ["feature-1"]
    assert "의뢰 범위" not in str(partial["reasons"])


@pytest.mark.parametrize("description", [
    "전화번호와 주소를 저장합니다.", "주문 취소 또는 예약 변경 중 하나만 지원합니다.",
    "입고 등록과 재고 변경은 제외합니다.", "예약 취소 이후 금액을 환불합니다.",
])
def test_do_not_turn_objects_dependencies_or_alternatives_into_distinct_obligations(wire, description):
    from app.recommend_parts import item_parts
    feature_request(wire, description)
    item = RecommendRequest.model_validate(wire).payload.posting.items[0]
    part, = item_parts(item)
    assert part.text == description


@pytest.mark.parametrize("excerpt, expected", [
    ("도서관에서 책 검색 화면을 개발했습니다.", True),
    ("도서관에서 책 검색을 구현할 예정입니다.", False),
    ("책 검색을 제외하고 새 화면만 개발했습니다.", False),
    ("책 검색 배너를 개발했습니다.", False),
    ("도서 대출 기간을 변경하도록 개발했습니다.", False),
])
def test_uncovered_group_only_gets_attributed_search_evidence(wire, monkeypatch, excerpt, expected):
    from app.recommend_v3 import missing_workflow
    feature_request(wire, "대여 장비의 반납 여부를 확인합니다.", "자료실에서 책 검색을 하고 싶어요.")
    add_candidate(wire, "7", "반납 여부 확인 화면을 구현했습니다.")
    add_candidate(wire, "8", excerpt)
    wire["payload"]["candidates"][1]["experiences"][0]["title"] = "자료실 책 검색"
    request = RecommendRequest.model_validate(wire)
    pairs, _ = shortlist(request, recommendation_basis(request))
    first = next(p for p in pairs if p.evidence.member_id == "7" and p.part.item.item_id == "feature-0")
    others = [p for p in pairs if p.evidence.member_id == "8"]
    assert missing_workflow(others, []) is None
    assert missing_workflow(others, [("7", {first.part.key: (first, False)})]) is None
    extra = missing_workflow(others, [("7", {first.part.key: (first, True)})])
    assert (extra is not None) == expected
    if expected:
        monkeypatch.setattr(change_v3, "ask_local_json",
                            lambda *_a, **_k: {"direct": [pairs.index(first)+1], "similar": []})
        out = post(wire).json()["result"]["candidates"]
        assert len(out) == 2
        assert out[1]["matched_item_ids"] == []
        assert "feature-1" in out[1]["unverified_item_ids"]
        assert out[1]["source_ids"] == [extra.evidence.source_id]
        assert excerpt in out[1]["reasons"][0]
        assert "확인 필요" in out[1]["reasons"][0]


@pytest.mark.parametrize("text,count", [
    ("대여 신청을 받고 교육 좌석도 갱신해 주세요.", 2),
    ("요금을 냈는지 보고 강의 일정도 조회합니다.", 2),
    ("신청을 받고 승인하면 기록을 저장합니다.", 1),
    ("계약서를 보고 담당자를 지정해 주세요.", 1),
    ("확인 결과를 보고 결제를 취소합니다.", 1),
])
def test_connective_verbs_require_an_additive_condition(wire, text, count):
    from app.recommend_parts import item_parts
    feature_request(wire, text)
    item = RecommendRequest.model_validate(wire).payload.posting.items[0]
    parts = item_parts(item)
    assert len(parts) == count
    assert all(p.item is item and text[p.start:p.end] == p.text for p in parts)


def test_queue_ticket_is_not_machine_rental():
    from app.recommend_v3 import incompatible
    assert incompatible("손님에게 대기 번호표를 발급합니다.", "운동기구 대여 신청을 구현했습니다.")
    assert not incompatible("손님에게 대기 번호표를 발급합니다.", "순번을 뽑는 화면을 구현했습니다.")


@pytest.mark.parametrize("evidence,expected", [
    ("환불 요청 등록 기능을 만들었습니다.", False),
    ("환불 요청 조회는 제외하고 등록만 구현했습니다.", False),
    ("환불 요청 등록과 신청 내역 검색을 구현했습니다.", True),
    ("환불 내역을 접수자별로 조회하는 기능을 개발했습니다.", True),
])
def test_reusing_submission_evidence_for_search_requires_its_own_action(
        wire, monkeypatch, evidence, expected):
    feature_request(wire, "이용자가 환불을 신청합니다.", "담당자가 환불 신청 내역을 검색합니다.")
    add_candidate(wire, "7", evidence)
    monkeypatch.setattr(change_v3, "ask_local_json",
                        lambda *_a, **_k: {"direct": [1, 2], "similar": []})
    row, = post(wire).json()["result"]["candidates"]
    assert "feature-0" in row["matched_item_ids"]
    assert ("feature-1" in row["matched_item_ids"]) == expected
    assert ("feature-1" in row["unverified_item_ids"]) != expected
    if not expected:
        assert any("확인 필요" in text and "검색" in text for text in row["reasons"])



def test_recommendation_displays_the_containing_sentence_only(wire):
    from app.recommend_v3 import Pair, Evidence
    from app.recommend_parts import Part, format_matches

    item = RecommendRequest.model_validate(wire).payload.posting.items[0]
    part = Part(item, 0, len(item.text))
    text = "고객 본인을 확인한 뒤 " * 22 + "예약 결과를 조회할 수 있게 구현했습니다."
    proof = Evidence("7", "experience-7-v1", text + " 다른 내용입니다.", "테스트")
    pair = Pair(part, proof, text[160:380], 1)
    result, _ = format_matches("7", {part.key: (pair, True)}, [[part]], None)
    assert text in result.reasons[0]
    assert "다른 내용입니다" not in result.reasons[0]
    assert result.source_ids == [proof.source_id]
