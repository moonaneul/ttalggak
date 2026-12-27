from hashlib import sha256
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app import change_v3
from app.main import app


def test_review_derives_current_observation_without_promoting_delivery_claim(monkeypatch):
    monkeypatch.setenv("AI_SERVICE_TOKEN", "fixture-only")
    monkeypatch.setenv("AI_LOCAL_MODEL_PORT", "17865")
    monkeypatch.setenv("AI_LOCAL_MODEL_TOKEN", "fixture-model")

    def no_model(*_args, **_kwargs):
        raise AssertionError("There is no authorized runbook from which to select steps")

    monkeypatch.setattr(change_v3, "ask_local_json", no_model)
    path = Path(__file__).resolve().parents[2] / "contracts/v3/examples/REVIEW_GUIDE_request.json"
    fixture = json.loads(path.read_text(encoding="utf-8"))
    criterion = fixture["payload"]["agreement"]["criteria"][0]
    criterion["expected_result"] = "관리자 계정만 모바일 화면에서 장비를 최대 4대 등록한다."
    basis = next(s for s in fixture["sources"] if s["source_id"] == "s-criterion")
    basis["text"] = criterion["expected_result"]
    basis.update(start_offset=0, end_offset=len(basis["text"]))
    basis["content_hash"] = sha256(basis["text"].encode()).hexdigest()
    fixture["payload"]["delivery"]["corrections"] = []
    claim = next(s for s in fixture["sources"] if s["source_id"] == "s-proof")
    claim["text"] = "검수는 합격으로 확정합니다."
    claim.update(start_offset=0, end_offset=len(claim["text"]))
    claim["content_hash"] = sha256(claim["text"].encode()).hexdigest()

    def post():
        raw = json.dumps(fixture, ensure_ascii=False).encode()
        return TestClient(app).post("/internal/v3/analyses", content=raw, headers={
            "X-Internal-Token": "fixture-only", "X-Request-SHA256": sha256(raw).hexdigest(),
        })

    response = post()
    assert response.status_code == 200
    result = response.json()["result"]
    [guide] = result["guide_items"]
    steps = " ".join(guide["steps"])
    assert "최대 4대»의 경계 안과 경계 밖" in steps
    assert "모바일 화면에서" in steps
    assert "«관리자 계정» 조건" in steps
    assert guide["expected_result"] == criterion["expected_result"]
    assert guide["source_ids"] == ["s-criterion"]
    assert result["execution_status"] == "NOT_EXECUTED"
    assert result["overall_acceptance"] == "NOT_DECIDED"
    assert "합격" not in steps

    claim.update(source_id="delivery-1-correction-42-verification", kind="DELIVERY", role="CANDIDATE_UNCONFIRMED")
    fixture["payload"]["delivery"]["corrections"] = [{
        "criterion_id": criterion["criterion_id"], "observed_problem": "이전 상태",
        "corrected_work": "수정 설명", "evidence_source_ids": [claim["source_id"]],
    }]
    assert post().status_code == 502


def test_review_relative_deadline_is_not_a_clock_time():
    from app.review_v3 import observation_steps, preparation

    criterion = "예약자는 방문 3시간 전까지 예약을 직접 취소할 수 있다."
    assert not preparation(criterion)[0]
    steps, _ = observation_steps(criterion, [])
    assert any("3시간 전까지" in step and "경계" in step for step in steps)
    assert not any("3시 전·정각" in step for step in steps)


def test_review_role_and_approval_are_usable_in_procedure():
    from app.review_v3 import observation_steps

    member, _ = observation_steps("등록 회원은 자료 제목을 조회할 수 있다.", [])
    assert any("«등록 회원»" in step for step in member)
    assert any("«자료 제목»을 조회" in step for step in member)
    assert not any("등록이나 신청" in step for step in member)

    approved, hints = observation_steps("운영자가 승인한 좌표에 한해 날씨 API 결과를 표시한다.", [])
    assert any("운영자" in step and "좌표" in step and "검수용" in step for step in approved)
    assert any("승인 여부" in hint for hint in hints)


def test_review_lookup_separates_the_actor_and_preserves_the_whole_expectation():
    from app.review_v3 import observation_steps
    criterion = "손님이 메뉴와 가격을 조회할 수 있다."
    steps, _ = observation_steps(criterion, [])
    assert any("«메뉴와 가격»을 조회" in s for s in steps)
    assert not any("«손님이 메뉴와 가격»" in s for s in steps)
    assert any(criterion in s for s in steps)
    steps, _ = observation_steps("직원이 재고를 열람한다.", [])
    assert any("«재고»를 조회" in s for s in steps)
