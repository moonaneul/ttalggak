"""Pure Korean text and portfolio helpers shared by preview and live recommendation."""
from collections import Counter
import re
import unicodedata


PORTFOLIO_NOISE = {"개발", "신규", "기능", "개선", "앱", "구축", "경험", "작업", "상태", "서비스", "화면"}


def features(text):
    words = re.findall(r"[a-z0-9가-힣]+", unicodedata.normalize("NFKC", text).casefold())
    return Counter((1, token) for token in words) + Counter(
        (2, word[i:i+2]) for word in words for i in range(len(word)-1)
    )


def relevant_terms(text):
    return {token for kind, token in features(text) if kind == 1 and token not in PORTFOLIO_NOISE and len(token) > 1}


ARTIFACT = re.compile(r"포스터|배너|인쇄\s*서식|전단|삽화|홍보물")
ARTIFACT_WORK = re.compile(r"디자인|편집|인쇄|제작")
SOFTWARE_ACTION = re.compile(r"신청|결제|주문|예약|등록|조회|검색|인계|승인|취소|권한|발송")
SOFTWARE_PROOF = re.compile(r"개발|구현|시스템|프로그램|웹\s*앱")


def artifact_only(text):
    return bool(
        ARTIFACT.search(text) and ARTIFACT_WORK.search(text)
        and not (SOFTWARE_ACTION.search(text) and SOFTWARE_PROOF.search(text))
    )
