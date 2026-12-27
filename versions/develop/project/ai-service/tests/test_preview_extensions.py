from app import change_v3  # Loads the sibling preview module using the service's import path.
from followup import acceptance_guide, extract_conditions


def test_execution_terms_keep_original_offsets_and_missing_fields():
    text = "📑 계약\n개발 인력: 프론트 1인, 백엔드 1인\n일수 기준: 영업일\n중도금: 화면설계 승인 후\n"
    extracted = extract_conditions({"profile": "execution", "documents": [{
        "id": "doc-1", "revision_id": "V2", "source_id": "section-3", "page_no": 2, "text": text,
    }]})
    for field, expected in {"staffing": "프론트 1인, 백엔드 1인", "day_basis": "영업일", "interim_payment": "화면설계 승인 후"}.items():
        item, = extracted["fields"][field]
        assert text[item["start"]:item["end"]] == expected
        assert (item["document_id"], item["revision_id"], item["source_id"], item["page_no"]) == (
            "doc-1", "V2", "section-3", 2,
        )
    assert "early_termination" in extracted["missing_fields"]


def test_screenshots_do_not_fill_required_execution_evidence():
    basis = {"project_id": "restaurant", "revision_id": "V2", "delivery_id": "2"}
    scope = {**basis, "criterion_id": "cancel-reminder"}
    result = acceptance_guide({**basis, "criteria": [{
        "id": "cancel-reminder", "expected_result": "취소된 예약에는 알림이 발송되지 않는다.",
        "required_evidence_types": ["SCREENSHOT", "SCHEDULED_JOB_LOG", "PROVIDER_RECEIPT"],
    }], "observations": [
        {**scope, "id": "shot", "kind": "SCREENSHOT"},
        {**scope, "id": "old-log", "kind": "SCHEDULED_JOB_LOG", "delivery_id": "1"},
        {**scope, "id": "another-project", "kind": "PROVIDER_RECEIPT", "project_id": "foreign"},
    ]})
    coverage = result["checks"][0]["evidence_coverage"]
    assert coverage == {"observed_ids": ["shot"], "missing_types": ["PROVIDER_RECEIPT", "SCHEDULED_JOB_LOG"],
                        "status": "incomplete_evidence"}
