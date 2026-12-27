"""Separate the speaker from the implementer in self-reported evidence."""
import re

_ROLES = {
    "관리": r"일정 (?:조율|관리)|프로젝트 관리|외주 관리|일정만 조율|PM 업무",
    "시험": r"테스트|품질 검수|통합 시험|QA 업무",
    "설계": r"아키텍처 설계|구조 설계|설계만",
    "디자인": r"디자인|시안 제작",
}
_OTHER = re.compile(r"(?:외부\s*(?:팀|업체|개발자)|외주사|팀원|협력사|동료|타사|다른\s*(?:팀|직원))"
                    r"(?:가|이|에서|는|은)\s*(?:(?:직접|전부|모두)\s*)?(?:했|맡|담당|구현|개발|구축|만들|진행|처리)")
_BUILD = re.compile(r"(?:개발|구현|구축|제작|연동)(?:했|하였|했습니다|을 맡|을 담당|하고)|만들었")


def role_conflict(text, need):
    """Token overlap with a third party's work must not rescue an unsupported vote."""
    if re.search(r"(?:개발|구축|구현|제작)(?:을|를)?\s*(?:할 예정|할 계획|예정|준비 중|준비하고|하지 않)", text):
        return True
    if re.search(r"(?:외주사|타사|외부 팀|팀원|다른 팀|동료)(?:와|과)\s*(?:함께|공동)", text):
        return False
    owner = re.split(r"저는 |제가 |본인은 |제 담당은 |내 역할은 ", text)[-1]
    duties = {k for k, pattern in _ROLES.items() if re.search(pattern, owner)}
    requested = {k for k, pattern in _ROLES.items() if re.search(pattern, need)}
    if _OTHER.search(text):
        if duties & requested and owner != text and not re.search(r"구현|개발자|구축", need):
            return False
        if re.search(r"(?:구현|개발|제작|구축)(?:은|는|을|를)?\s*(?:외부|외주|팀원|동료|협력|다른)", text):
            return True
        if owner != text and _BUILD.search(owner) and not _OTHER.search(owner):
            return False
        return True
    return bool(duties and not duties & requested and not _BUILD.search(owner)
                and re.search(r"만 |담당|조율했|맡았", owner))


def role_note(text):
    if re.search(r"공동|함께|페어로", text):
        return "공동 수행 진술"
    if re.search(r"일부만|중 .{1,14}만|일부분", text):
        return "부분 수행 진술"
    return ""
