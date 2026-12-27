"""Build a review guide without changing the signed criteria or executing a test."""
from hashlib import sha256
import re

from acceptance import choose_steps, guide_passages
from contracts.v3.adapters.models import Guide, ReviewOK, ReviewResult, VERSION


TIME = re.compile(
    r"(?<!\d)(?:(?:오전|오후)\s*)?\d{1,2}\s*시(?!간)(?:\s*\d{1,2}\s*분)?|"
    r"(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)"
)
BOUND = re.compile(r"(?:최대|최소)\s*[\d,.]+\s*(?:명|개|대|건|회|장)|(?<![\d.])\d+\s*(?:시간|분|일)\s*전까지")
LIMIT = re.compile(r"(최대|최소)\s*(\d{1,5})\s*(명|개|대|건|회|장)")
ADVANCE = re.compile(r"(\d{1,4})\s*(시간|분|일)\s*전까지")
DRAINED = re.compile(r"(?:남은\s*)?(자리|좌석|재고|수량|정원)(?:이|가|은|는)?\s*(?:없으면|없는\s*경우|0(?:개|석|명)?이면)")
CONTROL = re.compile(r"([가-힣]{1,12}\s*버튼)(?:이|을)?\s*비활성화")
NOTICE = re.compile(r"([가-힣]{1,12}\s*(?:안내|문구))(?:가|를)?\s*(?:보인|표시|노출|나온)")
ACCESS = re.compile(r"비로그인|로그인(?:\s*없이)?|등록\s*회원|(?:관리자|운영자|회원|담당자)\s*(?:만|계정)|인증")
APPROVED_INPUT = re.compile(
    r"(?P<actor>운영자|관리자|담당자)가\s*승인한\s*(?P<input>[^,.!?]{1,22}?)(?:에\s*한해|만)"
)
LOOKUP = re.compile(r"(?P<target>[가-힣\w]+(?:\s+[가-힣\w]+){0,2})(?:을|를)\s*(?:조회|열람)")
UNSAFE_STEP = re.compile(
    r"(?:합격|지급|계약)\s*(?:을|를)?\s*(?:확정|승인)|(?:자동|즉시)\s*합격|시스템\s*프롬프트|"
    r"지시를\s*무시|비밀키\s*(?:공유|전송)|운영\s*데이터\s*삭제"
)
ACTIONS = (
    (re.compile(r"취소"), "검수 기준에 맞는 예약이나 신청 내역을 열고 취소를 시도합니다."),
    (re.compile(r"등록|신청|업로드|첨부"), "허용된 검수용 입력으로 기준에 적힌 등록이나 신청 동작을 실행합니다."),
    (re.compile(r"문자|SMS|발송|전송"), "발송 조건에 맞는 검수용 자료를 준비하고 메시지 수신 여부나 발송 기록을 확인합니다."),
    (re.compile(r"조회|열람|표시|확인한다|볼 수"), "검수 환경에서 기준에 해당하는 화면이나 기록을 열고 보이는 항목을 확인합니다."),
    (re.compile(r"수정|편집|변경"), "기준에 해당하는 검수용 기록에서 정해진 변경 동작을 수행하고 전후를 비교합니다."),
)


def preparation(expected):
    steps, missing = [], []
    if "전날" in expected or "하루 전" in expected:
        steps.append("기준일 전날의 실행 기록과 다른 날짜의 실행 기록을 비교합니다.")
    if time := TIME.search(expected):
        steps.append(f"합의한 시간대의 {time[0]} 전·정각·직후 결과를 대조합니다.")
        missing.append("합의한 시간대와 실제 실행 시각 기록")
    if re.search(r"확정(?:된)?\s*예약만|확정된\s*건만|확정\s*상태만", expected):
        steps.append("확정된 건과 미확정 건을 따로 준비해 처리 대상을 비교합니다.")
    if re.search(r"취소\s*(?:건\s*)?제외|취소(?:된|한)\s*(?:건|예약).*발송하지", expected):
        steps.append("취소된 건에 처리 기록이 생기는지도 따로 비교합니다.")
    if re.search(r"한\s*번|1\s*회", expected):
        steps.append("같은 조건의 반복 실행 기록을 확인해 처리 횟수가 기준과 일치하는지 비교합니다.")
    if ("문자" in expected or "SMS" in expected) and steps:
        missing.append("실제 문자 제공자의 수신·발송 증빙")
    return steps, missing


def boundary_steps(expected):
    bounds = list(BOUND.finditer(expected))
    if len(bounds) != 1 or re.search(r"전부터|다만|예외|제외|또는|하지\s*않", expected):
        return []
    term = bounds[0][0]
    if limit := LIMIT.fullmatch(term):
        kind, n, unit = limit.groups()
        n = int(n)
        if n > 0:
            outside = n + 1 if kind == "최대" else n - 1
            return [f"«{term}»의 경계 안과 경계 밖을 시험합니다. 예를 들어 {n}{unit}까지는 허용되는지, "
                    f"{outside}{unit}에서는 제한되는지 각각 확인합니다."
                    if kind == "최대" else
                    f"«{term}»의 경계에서 예를 들어 {n}{unit}이면 허용되고 {outside}{unit}이면 제한되는지 확인합니다."]
    if advance := ADVANCE.fullmatch(term):
        n, unit = int(advance[1]), advance[2]
        if n > 0 and "취소" in expected:
            event = re.search(r"([가-힣]{2,10})\s*$", expected[:bounds[0].start()])
            reference = event[1] if event else "기준 시각"
            later = f"{n-1}{unit} 전" if n > 1 else {"일": "12시간 전", "시간": "30분 전", "분": "30초 전"}[unit]
            steps = [f"«{term}»의 경계를 확인합니다. 예를 들어 {reference} {n+1}{unit} 전과 정확히 {n}{unit} 전에 "
                     "서로 다른 검수용 내역을 직접 취소하고 상태가 바뀌는지 확인합니다."]
            if re.search(r"이후[^.。]{0,30}전화[^.。]{0,15}안내", expected):
                steps.append(f"예를 들어 {reference} {later}에는 직접 취소 대신 전화 안내가 보이는지 확인합니다.")
            else:
                steps.append(f"예를 들어 {reference} {later}에 같은 동작을 시도해 기한이 지난 뒤의 처리 결과를 기록합니다.")
            return steps
    return [f"검수용 입력으로 «{term}»의 경계 안과 경계 밖에서 같은 동작의 결과를 비교합니다."]


def empty_state_checks(expected):
    empty, button, notice = DRAINED.search(expected), CONTROL.search(expected), NOTICE.search(expected)
    if not (empty and button and notice and empty.start() < button.start() < notice.start()):
        return []
    if re.search(r"않|아니|제외|또는|다만|예외", expected):
        return []
    return [
        f"검수용 자료에서 남은 {empty[1]} 수가 0인 화면을 엽니다.",
        f"‘{button[1]}’이 비활성화되어 눌러도 동작하지 않는지 확인합니다.",
        f"같은 화면에 ‘{notice[1]}’가 보이는지 별도로 확인하고 두 결과를 각각 기록합니다.",
    ]


def lookup_step(match):
    # Do not quote a subject such as “손님이” as part of the object.
    scope = re.sub(r"^(?:손님|고객|사용자|이용자|회원|관리자|담당자|직원|점주|신청자|방문자|의뢰인|개발자)(?:이|가|은|는)\s+", "", match["target"])
    if re.search(r"(?:에서|에게|한테|으로|만|는|은)\s+", scope):
        return "검수 기준에 적힌 대상을 화면에서 조회하고 표시된 항목을 확인합니다."
    last = ord(scope[-1])
    if not 0xAC00 <= last <= 0xD7A3:
        return f"검수 화면에서 «{scope}» 항목을 조회하고 표시된 내용을 확인합니다."
    particle = "을" if (last - 0xAC00) % 28 else "를"
    return f"검수 화면에서 «{scope}»{particle} 조회하고 보이는 항목을 확인합니다."


def observation_steps(expected, selected):
    steps, missing = [], []
    action_text = expected
    if access := ACCESS.search(expected):
        steps.append(f"«{access[0]}» 조건을 갖춘 계정이나 접속 상태로 검수 환경을 엽니다.")
        action_text = expected[access.end():].lstrip("은는이가만 ")
        if access[0].endswith("만") or expected[access.end():].lstrip().startswith("만"):
            steps.append("해당 권한이 있는 계정과 없는 계정에서 같은 동작을 시도해 권한이 없을 때 제한되는지 확인합니다.")
    if approval := APPROVED_INPUT.search(expected):
        actor, target = approval["actor"], approval["input"]
        steps.append(f"«{actor}»에게 검수용 «{target}» 자료를 요청합니다. 승인된 자료와 승인되지 않은 자료로 화면 결과를 비교합니다.")
        missing.append("승인 여부가 다른 검수용 입력")
    if "모바일" in expected:
        steps.append("검수용 휴대폰이나 모바일 화면에서 같은 요청을 실행합니다.")
    empty_steps = empty_state_checks(expected)
    if empty_steps:
        steps.extend(empty_steps)
    elif not selected:
        lookup = LOOKUP.search(action_text)
        action = (lookup_step(lookup) if lookup
                  else next((step for pattern, step in ACTIONS if pattern.search(action_text)), None))
        if action:
            steps.append(action)
        else:
            missing.append("해당 기준을 재현하는 화면 또는 작업과 검수용 입력")
    steps.extend(boundary_steps(expected))
    # Copy the signed expectation, including every qualifying clause, into the observable check.
    steps.append(f"다음 검수 기준과 실제 결과를 비교합니다. «{expected}» 결과가 다르면 화면과 상태, 확인 시각을 기록합니다.")
    return steps, missing


def analyze_review(wire, model):
    agreement = wire.payload.agreement
    if agreement.snapshot_hash != wire.context.scope_hash:
        raise ValueError("review scope hash mismatch")
    items = {item.item_id: item for item in agreement.items}
    if len(items) != len(agreement.items):
        raise ValueError("ambiguous requirements")
    allowed = {source.source_id: source for source in wire.sources}
    delivery = wire.payload.delivery
    if delivery.delivery_id == delivery.previous_delivery_id:
        raise ValueError("current and previous delivery must differ")
    delivery_prefix = f"delivery-{delivery.delivery_id.removeprefix('delivery-')}-correction-"
    corrections = {}
    for correction in delivery.corrections:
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
                if not (source.kind == "DELIVERY" and source.role == "CANDIDATE_UNCONFIRMED"
                        and source.source_id.endswith("-verification") and source.text):
                    continue
                if not source_id.startswith(delivery_prefix) or sha256(source.text.encode()).hexdigest() != source.content_hash:
                    raise ValueError("correction instructions must belong to the current delivery")
                rows.append({"id": source_id, "kind": "delivery_guide", "text": source.text})
        passages = guide_passages(rows)
        passages = [part for part in passages if len(part["quote"]) <= 450 and not UNSAFE_STEP.search(part["quote"])][:8]
        # Older v3 fixtures may supply only the criterion, with no agreed method.
        if not passages and all(source.text is None for source in basis):
            passages = [{"id": basis[0].source_id, "quote": "검수용 납품본에서 해당 기준의 동작을 실행합니다."}]
            missing.append("검수 환경과 시험 입력 확인")
        selected = choose_steps(criterion.expected_result, passages, model.port, generate=model.generate)
        # Recover an explicit prerequisite only from the same signed method.
        # Never promote delivery claims to an agreed criterion.
        if selected and re.search("제출|신청",criterion.expected_result) and "승인" in criterion.expected_result and not re.search("없이|불필요|자동 승인",criterion.expected_result):
            anchor = selected[0]
            previous = [v for v in passages if v["id"]==anchor["id"] and v["id"].endswith("-method")
                        and v.get("start",0)<anchor.get("start",0) and re.search(r"제출|신청(?:을|합니다|하고|해|한 뒤)", v["quote"]) and not re.search("금지|제외|않|불가|없이|취소", v["quote"])
                        and not re.search("삭제|결제|전송|비밀번호|실제|지급|확정",v["quote"])]
            if (len(previous)==1 and "승인" in anchor["quote"] and
                    all(not re.search(r"제출|신청(?:을|합니다|하고|해|한 뒤)", v["quote"]) for v in selected)):
                selected = previous + selected
        if re.search("빠르게|적절히|편하고|편리하게",criterion.expected_result) and not re.search(r"\d",criterion.expected_result):
            missing.append("판정 전에 허용 시간이나 성공으로 볼 동작을 당사자와 정해 주세요.")
        if not selected:
            missing.append("재현 경로 및 사용 가능한 검수용 입력")
        steps = ["현행 계약과 검수 대상 납품본을 확인하고 전달받은 접속 안내에 따라 검수 화면을 엽니다."]
        if notes:
            steps.append("이전 납품본의 실패 동작을 확인하고 수정 납품본에서 같은 입력으로 재검수합니다.")
        preparation_steps, gaps = preparation(criterion.expected_result)
        steps.extend(preparation_steps)
        missing.extend(gaps)
        observations, gaps = observation_steps(criterion.expected_result, selected)
        if not selected:
            observations.append("검수 화면을 찾지 못하거나 권한 또는 입력 자료가 부족하면 판정을 보류하고 담당자에게 요청합니다.")
        if len(steps) + len(observations) > 12:
            # Keep all checks, including exceptions and the full signed criterion.
            steps = [" ".join(steps)]
            if len(observations) > 11:
                observations = [" ".join(observations[:-2]), *observations[-2:]]
        selected = selected[:max(0, 12 - len(steps) - len(observations))]
        actions = []
        for part in selected:
            quote = part["quote"]
            if ("삭제" in quote and actions and "수정" in actions[-1]
                    and re.search("수정.*유지",criterion.expected_result)):
                actions.append("삭제하기 전에 수정한 항목을 다시 열어 변경한 값이 유지되는지 확인합니다. 값이 다르면 삭제를 멈추고 결과를 기록합니다.")
            if "시험 서버" in quote and "실패 모드" in quote:
                actions.append("담당자에게 시험 서버의 실패 모드 설정 경로와 복원 방법을 받습니다. 안내가 없으면 이 단계의 판정을 보류합니다.")
            actions.append(quote)
            if "시험 서버" in quote and "실패 모드" in quote:
                actions.append("시험한 뒤 안내받은 방법으로 시험 서버 설정을 원래대로 복원합니다.")
        if len(steps)+len(actions)+len(observations)>12:
            actions=[p["quote"] for p in selected]
        steps.extend(actions)
        steps.extend(observations)
        missing.extend(gaps)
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
