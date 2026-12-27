"""Build a review guide without changing the signed criteria or executing a test."""
from hashlib import sha256

from acceptance import choose_steps, guide_passages
from contracts.v3.adapters.models import Guide, ReviewOK, ReviewResult, VERSION


def preparation(expected):
    steps = []
    missing = []
    if "전날" in expected or "전일" in expected:
        steps.append("예약일 전날과 그 전·후 날짜를 구분해 자동 실행 기록을 비교합니다.")
    if "18시" in expected or "오후 6시" in expected:
        steps.append("합의한 시간대의 오후 6시 전·정각·직후 기록을 대조합니다.")
        missing.append("합의한 시간대의 예약 실행 기록")
    if "확정" in expected:
        steps.append("확정된 예약과 미확정 예약을 따로 준비해 발송 대상을 비교합니다.")
    if "취소" in expected and ("제외" in expected or "발송하지" in expected):
        steps.append("취소 예약에는 발송 기록과 수신 결과가 없는지 비교합니다.")
    if "한 번" in expected or "1회" in expected or "한번" in expected:
        steps.append("같은 예약의 반복 실행 기록을 확인해 한 번만 발송됐는지 비교합니다.")
    if ("문자" in expected or "SMS" in expected) and steps:
        missing.append("실제 문자 제공자의 수신·발송 증빙")
    return steps, missing


def analyze_review(wire, model):
    agreement = wire.payload.agreement
    if agreement.snapshot_hash != wire.context.scope_hash:
        raise ValueError("review scope hash mismatch")
    items = {item.item_id: item for item in agreement.items}
    if len(items) != len(agreement.items):
        raise ValueError("ambiguous requirements")
    allowed = {source.source_id: source for source in wire.sources}
    corrections = {}
    for correction in wire.payload.delivery.corrections:
        corrections.setdefault(correction.criterion_id, []).append(correction)
    if not corrections.keys() <= {criterion.criterion_id for criterion in agreement.criteria}:
        raise ValueError("correction must refer to an agreed criterion")
    guides = []
    missing = []
    confirmed_versions = set()
    for criterion in agreement.criteria:
        if items[criterion.requirement_id].state != "KNOWN" or not criterion.source_ids:
            raise ValueError("criterion must be confirmed")
        basis = [allowed[source_id] for source_id in dict.fromkeys(criterion.source_ids)]
        if any(source.role != "CURRENT_CONFIRMED" or source.kind != "CRITERION" for source in basis):
            raise ValueError("unconfirmed criterion evidence")
        for source in basis:
            if source.text is not None and sha256(source.text.encode()).hexdigest() != source.content_hash:
                raise ValueError("invalid criterion content hash")
            confirmed_versions.add(source.version)
        if not any(source.text in (None, criterion.expected_result) for source in basis):
            raise ValueError("missing exact criterion text")

        rows = []
        notes = corrections.get(criterion.criterion_id, [])
        for source in basis:
            if source.text and source.source_id.endswith("-method"):
                rows.append({"id": source.source_id, "kind": "delivery_guide", "text": source.text})
        for correction in notes:
            for source_id in correction.evidence_source_ids:
                source = allowed[source_id]
                # Text from delivery artifacts is a claim. Only the linked correction instruction is used.
                if (source.kind == "DELIVERY" and source.role == "CANDIDATE_UNCONFIRMED" and
                        source.source_id.endswith("-verification") and source.text and
                        sha256(source.text.encode()).hexdigest() == source.content_hash):
                    rows.append({"id": source_id, "kind": "delivery_guide", "text": source.text})
        passages = guide_passages(rows)
        passages = [part for part in passages if len(part["quote"]) <= 450][:8]
        # Older v3 fixtures may supply only the criterion, with no agreed method.
        if not passages:
            passages = [{"id": basis[0].source_id, "quote": "검수용 납품본에서 해당 기준의 동작을 실행합니다."}]
            missing.append("검수 환경과 시험 입력 확인")
        selected = choose_steps(criterion.expected_result, passages, model.port, generate=model.generate)
        steps = ["현행 계약과 검수 대상 납품본을 확인합니다."]
        if notes:
            steps.append("이전 납품본의 실패 동작을 확인하고 수정 납품본에서 같은 입력으로 재검수합니다.")
        steps.extend(part["quote"] for part in selected)
        extra, gaps = preparation(criterion.expected_result)
        steps.extend(extra)
        missing.extend(gaps)
        steps.append("관찰 결과와 증빙을 기록하고 계약에 적힌 기대 결과와 비교합니다.")
        guides.append(Guide(
            criterion_id=criterion.criterion_id, requirement_id=criterion.requirement_id,
            expected_result=criterion.expected_result, steps=list(dict.fromkeys(steps)),
            source_ids=list(dict.fromkeys([*criterion.source_ids, *(part["id"] for part in selected)])),
        ))
    if len(confirmed_versions) > 1:
        raise ValueError("mixed contract versions")
    result = ReviewResult(guide_items=guides, missing_environment=list(dict.fromkeys(missing)),
                          execution_status="NOT_EXECUTED", overall_acceptance="NOT_DECIDED")
    return ReviewOK(schema_version=VERSION, request_id=wire.request_id, task=wire.task, context_echo=wire.context,
                    status="OK", result=result, error=None,
                    used_source_ids=list(dict.fromkeys(key for guide in guides for key in guide.source_ids)),
                    warnings=["검수 절차 초안입니다. 실제 수행과 판정은 당사자가 기록합니다."])
