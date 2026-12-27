"""Read-only FR-22 sign-in and ownership checks on one unambiguous lookup clause."""
import re

from result_conditions import MIXED, _DISPLAY_MEDIUM, _LIMIT, _SIGNED_IN, _SIGNED_OUT


_LOGIN_LOOKUP = re.compile(
    r"(?:로그인한\s*(?:회원|사용자|고객|이용자)(?:은|는|만)|로그인\s*후에만)\s+"
    r"(?P<own>(?:본인|자신)의?\s+)?(?P<object>[\w]+(?:\s+[\w]+){0,4}?)(?:을|를)\s*"
    r"(?:조회|열람|확인|볼\s*수\s*있)(?:한다|합니다|할\s*수\s*있다|다|습니다)?[.。]?"
)
_LOOKUP_FAILED = re.compile(
    r"안\s*(?:보여|보이|나오|돼|됩)|(?:보이지|표시되지|나오지|조회되지)\s*않|"
    r"(?:볼|조회할|확인할|열람할)\s*수\s*없|조회가?\s*안\s*(?:돼|되|됩)"
)
_ALLOW_LOOKUP = re.compile(
    r"(?:볼|조회할|열람할|확인할)\s*수\s*있(?:게|도록)|(?:조회|열람)(?:도|를)?\s*(?:가능|허용)"
)
_OTHER_LOOKUP = re.compile(
    r"""타인|다른\s*|남의|전체|모든\s*|관리자|운영자|공개|발송|삭제|취소|수정|다운로드|내려받|"""
    r"""[“‘"']|계약|명세|설명서|매뉴얼|조건에는|하지\s*말|마세요|금지|거절|않도록|없도록|[.!?]\s*\S"""
)


def login_lookup(request, evidence):
    """Check the exact data object, sign-in state and ownership separately."""
    if MIXED.search(request) or _DISPLAY_MEDIUM.search(request) or _OTHER_LOOKUP.search(request):
        return None
    failure, allow = _LOOKUP_FAILED.search(request), _ALLOW_LOOKUP.search(request)
    if bool(failure) == bool(allow):
        return None
    signed_out = _SIGNED_OUT.search(request) or re.search(r"비로그인|게스트|로그아웃", request)
    signed_in = _SIGNED_IN.search(request) or re.search(r"로그인한\s*(?:사용자|고객|회원|이용자)인데", request)
    for row in evidence:
        body = row["text"].split(": ", 1)[-1].strip()
        gate = _LOGIN_LOOKUP.fullmatch(body)
        if not gate or row["scope"] not in {"condition", "included"}:
            continue
        target = gate["object"]
        if len(target) < 2 or _LIMIT.search(target):
            continue
        name = r"\s*".join(map(re.escape, target.split()))
        if not re.search(r"(?<!\w)" + name + r"(?:을|를|이|가|은|는)?\s*$",
                         request[:(failure or allow).start()]):
            continue
        if any(other is not row and re.search(name, other["text"]) for other in evidence):
            return None
        if allow and signed_out and not signed_in:
            return row, "contract_change_candidate", target
        if failure:
            owned = not gate["own"] or re.search(r"(?:^|\s)(?:본인|자신|저|나)의?\s+|(?:^|\s)(?:제|내)\s+", request)
            if signed_in and not signed_out and owned and not re.search(r"실패|안\s*되|안\s*됐|하지\s*못", request):
                return row, "existing_work_candidate", target
            return row, "needs_clarification", target
    return None
