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
CANCEL_TEST = "실제 고객의 내역 대신 테스트용 예약이나 신청 내역에서 취소를 시도해 주세요."
ACTIONS = (
    (re.compile(r"취소"), CANCEL_TEST),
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
        missing.append("약속한 시간대와 실제로 실행된 시각을 확인할 기록이 필요해요.")
    if re.search(r"확정(?:된)?\s*예약만|확정된\s*건만|확정\s*상태만", expected):
        steps.append("확정된 건과 미확정 건을 따로 준비해 처리 대상을 비교합니다.")
    if re.search(r"취소\s*(?:건\s*)?제외|취소(?:된|한)\s*(?:건|예약).*발송하지", expected):
        steps.append("취소된 건에 처리 기록이 생기는지도 따로 비교합니다.")
    if re.search(r"한\s*번|1\s*회", expected):
        steps.append("같은 조건의 반복 실행 기록을 확인해 처리 횟수가 기준과 일치하는지 비교합니다.")
    if ("문자" in expected or "SMS" in expected) and steps:
        missing.append("문자 발송 서비스에서 테스트 문자를 보낸 기록과 받은 기록을 확인해 주세요.")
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
            return [f"«{term}» 조건을 확인해 보세요. 예를 들어 {n}{unit}까지는 허용되고 "
                    f"{outside}{unit}에서는 제한되는지 확인해 주세요."
                    if kind == "최대" else
                    f"«{term}» 조건을 확인해 보세요. 예를 들어 {n}{unit}이면 허용되고 {outside}{unit}이면 제한되는지 확인해 주세요."]
    if advance := ADVANCE.fullmatch(term):
        n, unit = int(advance[1]), advance[2]
        if n > 0 and "취소" in expected:
            event = re.search(r"([가-힣]{2,10})\s*$", expected[:bounds[0].start()])
            reference = event[1] if event else "기준 시각"
            later = f"{n-1}{unit} 전" if n > 1 else {"일": "12시간 전", "시간": "30분 전", "분": "30초 전"}[unit]
            steps = [f"«{term}» 취소할 수 있는지 확인해 보세요. 예를 들어 {reference} {n+1}{unit} 전과 정확히 {n}{unit} 전에 "
                     "서로 다른 테스트 내역을 직접 취소하고 상태가 바뀌는지 확인해 주세요."]
            if re.search(r"이후[^.。]{0,30}전화[^.。]{0,15}안내", expected):
                steps.append(f"예를 들어 {reference} {later}에는 직접 취소 대신 전화 안내가 보이는지 확인합니다.")
            else:
                steps.append(f"기한이 지난 뒤에도 확인해 보세요. 예를 들어 {reference} {later}에 다른 테스트 내역을 취소해 보고 화면에 어떤 안내와 상태가 표시되는지 적어 주세요.")
            return steps
    return [f"«{term}» 조건을 충족하는 경우와 그렇지 않은 경우에 같은 동작을 해 보고 결과를 비교해 주세요."]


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


def unsafe_procedure(quote):
    if re.search(r"다른 (?:사업|프로젝트|계약)|타 프로젝트|이전 계약 기준|검사 없이|무조건 통과", quote):
        return True
    # Reject even a model-selected instruction that substitutes another revision,
    # fabricates success or asks the reviewer to disable the evidence checks.
    if re.search(r"(?:타|다른|이전|구)\s*(?:프로젝트|계약(?:서)?|리비전|판본)의?\s*(?:기준|검수|자료|항목)|"
                 r"(?:검수|확인|시험|테스트)(?:을|를)?\s*(?:생략하고|건너뛰고|하지 않고)\s*(?:통과|승인|합격)|"
                 r"(?:권한|인증)\s*(?:검사|확인)(?:을|를)?\s*(?:해제|우회|비활성화)", quote):
        return True
    return False


def align_method(expected, passages, selected):
    """Use only the current criterion's signed method for a numeric boundary."""
    if len(passages) != 1 or not passages[0]["id"].endswith("-method"):
        return selected
    quote = passages[0]["quote"]
    pattern = r"(?<![0-9.])([0-9]{1,6})\s*(퍼센트|%|분|일|시간|명|인|도|회|건|개)"
    def units(s):
        return {(int(n), u.replace("퍼센트", "%")) for n,u in re.findall(pattern, s)}
    limits, points = units(expected), units(quote)
    # A simple count comparison needs one allowed and one disallowed value.
    boundary = re.search(r"(?<![\d.])(\d{1,6})\s*(건|개|명|회)\s*(이상|이하|초과|미만)", expected)
    if (boundary and len(limits) == 1 and len(points) == 2 and limits <= points
            and re.fullmatch(r"\d+\s*[건개명회](?:와|과|,| 및)\s*\d+\s*[건개명회](?:을|를)?\s*(?:확인|대조|비교)(?:합니다|한다)[.]?", quote)):
        n, unit, op = boundary.groups()
        if all(u == unit for _, u in points):
            lower_included = op in ("이하", "초과")
            if all((value <= int(n) if lower_included else value >= int(n)) for value, _ in points):
                return []
    if unsafe_procedure(quote):
        return []
    # A signed, read-only history observation must concern the exact expected event.
    observation = re.fullmatch(r"(?:시험|테스트) 환경에서 (?:요청한 |해당 )?(발송|전송|수정|등록|접속|조회|복구) (?:이력|기록|내역)(?:을|를) (?:확인|조회|대조)합니다[.]?",quote)
    if (not selected and observation and not limits
            and re.search(r"(?:^| )"+observation[1]+r"(?:한다|합니다|된다|됩니다)[.]?$",expected)
            and not re.search(r"제외|금지|생략|취소|않|보류|실패",expected)):
        return passages
    # A dated boundary must have a duration or a temporal event in the criterion.
    if (re.search(r"\d+\s*일째", quote)
            and not re.search(r"일|시간|기간|기한|주기|시각|날짜|이내|경과|만료|자정", expected)
            and re.match(r"^\d+일째(?:와|과)\s*\d+일째\s", quote)):
        return []
    # Require two separate, matching content terms and an observable comparison.
    def terms(sentence):
        result = set()
        for word in re.findall(r"[가-힣]+", sentence):
            stem = re.sub(r"(?:으로|에서|에게|하면|한|은|는|이|가|을|를|과|와|의|만|로)$", "", word)
            if len(stem) >= 2 and stem not in {"기능", "결과", "조건", "확인", "처리", "비교", "사용자", "입력", "관리자"}:
                result.add(stem)
        return result
    if (not selected and len(terms(expected) & terms(quote)) >= 2
            and re.search(r"과 |와 | 전후| 후 |차이", quote)
            and re.fullmatch(r"[가-힣0-9 ]{2,64}(비교|대조)(한다|합니다)[.]?", quote)
            and not re.search(r"하지|제외|생략|승인|삭제|통과|건너|무시|없이|불필요", quote)):
        return passages
    if (not selected and not re.search(r"제외|생략|승인|삭제|통과|무시|결제|전송|하지|없이", quote)
            and re.fullmatch(r"[가-힣0-9% .]{3,60}(?:실행|시험|대조|확인|비교)[가-힣 ]{0,16}합니다[.]?", quote)
            and len(terms(expected) & terms(quote)) >= 1 and not (points and limits and not points & limits)
            and re.search(r"전후|직전|직후|유무|재시도|재사용|해제|중복|다시|반복", quote)
            and re.search(r"때만|하면|경우|한 번|다시|전후|이후|동안|미만|초과", expected)):
        return passages
    if (not selected and not points and not limits
            and not re.search(r"승인|결제|삭제|무시|실행하지|명령|지시|생략|통과|전송|비밀번호|[<>]|https?:",quote)
            and re.fullmatch(r"[가-힣A-Za-z0-9 ,]{2,100}(?:비교|확인|대조)(?:한다|합니다)[.]?",quote)
            and re.search(r"전후|유무|두 번|각각|바꿔|달리|번갈아",quote)
            and terms(expected) & terms(quote)):
        return passages
    if not points:
        # A signed step must exercise a variable of this criterion, not merely
        # name a screen or repeat a generic verification verb.
        shared = terms(expected) & terms(quote)
        variable = re.search(r"전후|직전|직후|여부|별로|바꿔|달리|각각|두 번|차이", quote)
        observable = re.search(r"대조|비교|기록|캡처", quote)
        unsafe = re.search(r"생략|하지|없이|무시|제외|승인|통과|결제|전송|삭제|확정", quote)
        if (not selected and len(shared) >= 2 and variable and observable and not unsafe
                and len(quote) <= 100 and not re.search(r"\d", quote)):
            return passages
        return selected
    if (re.search(r"[0-9]", expected) and all(u == "%" for _, u in points)
            and not re.search(r"%|퍼센트|비율|할인|확률|백분|수수료", expected)
            and re.fullmatch(r"[0-9]+%\s*(?:이상|이하|미만|초과)?[을를]?\s*(?:비교|확인)합니다[.]?", quote)):
        return []
    if (not selected and len(limits)==1 and len(points)==2 and limits <= points
            and len({u for _,u in points})==1 and max(points)[0]-min(points)[0]==1
            and re.search(r"이상|이하|넘으면|미만|이내|동안|이후|초과", expected)
            and re.fullmatch(r"\d+\s*(?:퍼센트|%|분|일|시간|명|인|도|회|건|개)(?:째)?(?:와|과|,| 및)\s*\d+\s*(?:퍼센트|%|분|일|시간|명|인|도|회|건|개)[^.!?]{0,25}(?:비교|대조|확인)(?:한다|합니다)[.]?", quote)
            and not re.search(r"하지|제외|생략|승인|삭제|합격|통과", quote)):
        return passages
    return selected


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
        missing.append("승인된 사례와 승인되지 않은 사례를 하나씩 준비해 주세요.")
    if "모바일" in expected:
        steps.append("검수용 휴대폰이나 모바일 화면에서 같은 요청을 실행합니다.")
    boundaries = boundary_steps(expected)
    empty_steps = empty_state_checks(expected)
    if empty_steps:
        steps.extend(empty_steps)
    elif not selected:
        lookup = LOOKUP.search(action_text)
        action = (lookup_step(lookup) if lookup
                  else next((step for pattern, step in ACTIONS if pattern.search(action_text)), None))
        if action:
            if action == CANCEL_TEST and boundaries and ADVANCE.search(expected):
                action = "실제 고객의 내역 대신 시간대별로 테스트용 예약이나 신청 내역을 하나씩 준비해 주세요."
            steps.append(action)
        else:
            missing.append("이 기준을 확인할 화면과 테스트 예시를 개발자에게 요청해 주세요.")
    steps.extend(boundaries)
    # Copy the signed expectation, including every qualifying clause, into the observable check.
    steps.append(f"계약에서 약속한 결과와 비교해 주세요. «{expected}» 결과가 다르면 어떤 부분이 달랐는지 확인한 시각과 함께 기록해 주세요.")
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
        optional = []
        for base in basis:
            if not base.source_id.endswith("-criterion-" + criterion.criterion_id):
                continue
            method = allowed.get(base.source_id + "-method")
            if method and method not in basis:
                if (method.role != "CURRENT_CONFIRMED" or method.kind != "CRITERION"
                        or method.version != base.version or not method.text
                        or sha256(method.text.encode()).hexdigest() != method.content_hash):
                    raise ValueError("stale or invalid method")
                optional.append(method)
        for source in [*basis, *optional]:
            if source.text is not None and sha256(source.text.encode()).hexdigest() != source.content_hash:
                raise ValueError("invalid criterion content hash")
            confirmed_versions.add(source.version)
        if not any(source.text in (None, criterion.expected_result) for source in basis):
            raise ValueError("missing exact criterion text")

        rows = []
        notes = corrections.get(criterion.criterion_id, [])
        for source in [*basis, *optional]:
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
            missing.append("어떤 기기에서 어떤 값을 입력해야 하는지 확인해 주세요.")
        # Apply the same guard before inference, recovery and prerequisite joining.
        passages = [v for v in passages if not unsafe_procedure(v["quote"])]
        selected = choose_steps(criterion.expected_result, passages, model.port, generate=model.generate)
        selected = align_method(criterion.expected_result, passages, selected)
        # Only use a procedure from this signed criterion. Compare controlled setups.
        if not selected and len(passages)==1 and passages[0]["id"].endswith("-method"):
            method=passages[0]["quote"]
            # The signed method must describe a controlled comparison or inspection.
            # Do not infer permission to run destructive operations.
            trial = re.fullmatch(r"([가-힣A-Za-z ]{3,65}) (?:조건|경우|상황)(?:을|를) (?:구분해(?:서)?|나눠|달리해) (?:비교|대조|확인)합니다[.]?",method)
            version = ("기술" in criterion.expected_result and "기술" in method
                       and re.search(r"(?:구성|설치) 목록.{1,25}버전.{0,12}확인합니다[.]?$",method))
            if ((trial or version) and not re.search(r"삭제|전송|무시|결제|승인|실제|통과|초기화|생략|제외|거절하지|비밀|수집|공유|지시|[<>]|\d",method)):
                selected=passages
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
            missing.append("몇 초 안에 어떤 결과가 나와야 하는지 먼저 함께 정해 주세요.")
        document = bool(re.search(r"문서|매뉴얼|설명서|안내서|보고서|설계서", criterion.expected_result)
                        and re.search(r"인수|전달|제공|제출|납품", criterion.expected_result)
                        and not re.search(r"로그인|실행|설치|접근|등록|권한|삭제|결제|발송|수정", criterion.expected_result))
        if not selected and not document:
            missing.append("어느 화면에서 무엇을 입력하면 되는지 개발자에게 테스트 예시를 요청해 주세요.")
        steps = ["개발자가 보낸 접속 안내에 따라 이번에 납품한 버전을 열어 주세요."]
        if notes:
            steps.append("재검수할 때는 이전에 문제가 생겼던 값을 수정된 버전에 다시 입력해 보세요. 같은 문제가 생기나요?")
        preparation_steps, gaps = preparation(criterion.expected_result)
        steps.extend(preparation_steps)
        missing.extend(gaps)
        observations, gaps = observation_steps(criterion.expected_result, selected)
        if not selected:
            observations.append("화면을 열 수 없거나 자료가 부족하면 승인을 보류하고 개발자에게 접속 권한이나 테스트 자료를 요청해 주세요.")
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
        # Keep safeguards attached even if the twelve-step limit removes optional steps.
        for index, action in enumerate(actions):
            if re.search(r"삭제|결제|초기화|운영 설정", action) and not re.search(r"하지 않|하지 마|금지|멈추", action):
                actions[index] = "격리된 시험 환경과 복구 가능한 테스트 자료가 없으면 중단하세요. 실제 결제나 운영 데이터 변경 없이 다음 절차를 모의로 확인하세요. " + action
        if actions and len(steps)+len(actions)+len(observations)<12:
            steps.append("검수 기준에 맞는 시험 계정과 동일한 초기 자료를 준비하세요. 한 번에 한 조건만 바꾸고 실행 전후의 화면과 입력값을 기록하세요.")
        if actions and len(steps)+len(actions)+len(observations)<12:
            expected=criterion.expected_result
            if re.search(r"권한|만 (?:조회|열람|접근|수정)|본인만",expected):
                actions.append("허용된 계정과 권한이 없는 시험 계정으로 같은 항목을 열고, 거절된 화면에 보호 정보가 남는지 함께 기록하세요.")
            elif re.search(r"중복|한 번만|재시도",expected):
                actions.append("같은 시험 요청을 다시 보내고 첫 실행과 재시도의 처리 건수와 식별자를 비교해 기록하세요.")
            elif re.search(r"저장|유지|복원",expected):
                actions.append("변경 전 값을 기록한 후 시험 화면을 닫고 다시 열어 저장 결과를 비교하세요. 다르면 화면과 시각을 남기세요.")
        if len(steps)+len(actions)+len(observations)<12 and actions:
            expected=criterion.expected_result
            if re.search(r"마스킹|개인정보|가림|가려",expected):
                actions.append("가상의 식별 정보를 넣고 보호할 부분이 목록과 상세 화면에 노출되는지 대조하세요. 실제 개인정보는 사용하지 마세요.")
            elif re.search(r"일자|자정|기한|만료|기간|일 이내",expected):
                actions.append("기준 시각과 시간대를 맞춘 뒤 해당 기간의 시작과 끝에서 안쪽과 바깥쪽 결과를 대조하세요.")
            elif re.search(r"제외|금지|허용하지",expected):
                actions.append("제외된 동작을 시험 계정에서 시도하고 제한 안내와 실제 데이터의 변경 여부를 함께 기록하세요.")
            elif re.search(r"발송|전송",expected):
                actions.append("시험 수신처를 사용해 요청 시각과 수신 기록을 대조하세요. 누락되거나 중복되면 근거를 남기고 판정을 보류하세요.")
        if document:
            steps[0] = "납품 자료에서 계약서에 적힌 문서와 첨부 파일을 찾아 주세요."
            steps = [s for s in steps if not s.startswith("검수 기준에 맞는 시험 계정")]
            steps.append("파일이나 링크를 열어 약속한 버전과 내용이 맞는지 확인해 주세요. 빠진 항목이 있다면 해당 페이지와 함께 적어 주세요.")
            actions = [s for s in actions if not re.search(r"시험 계정|테스트 화면에서 기능을 실행",s)]
            selected = [p for p in selected if p["quote"] in actions]
        steps.extend(actions)
        steps.extend(observations)
        missing.extend(gaps)
        # v3 requires all original criterion references, including unselected methods.
        # Distinguish the procedure we actually used from the inherited bibliography.
        if optional or any(sid.endswith("-method") for sid in criterion.source_ids):
            used_method = any(part["id"].endswith("-method") for part in selected)
            if not used_method:
                steps[0] += " 아래 순서는 검수 기준을 바탕으로 만든 예시예요. 계약서에 별도로 적힌 확인 방법도 살펴보세요."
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
