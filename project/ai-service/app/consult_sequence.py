"""Small, closed Korean constructions for linked actions and their results.

Only render complete requests. Repeated nouns, roles, and example values must
refer to the same operands across clauses. Leave other requests to CONSULT.
"""
import re

from app.consult_brief import object_form
from app.consult_role_actions import role_action
from app.consult_semantic_frames import grounded_action


def _particle(noun, consonant, vowel):
    return noun + (consonant if (ord(noun[-1]) - ord("가")) % 28 else vowel)


def _subject(noun):
    return _particle(noun, "이", "가")


def _records(text):
    # A named field, a repeated example, and an explicit one-to-many relation
    # are all needed to turn the example into a query on that field.
    m = re.fullmatch(
        r"(?:(?P<object>[가-힣]{1,8}) (?P<context>[가-힣]{1,8}면서) )?"
        r"(?P<key>[가-힣]{1,9}) 번호(?:마다|별로) 어느 (?P<place>[가-힣]{1,8})에 "
        r"(?P<put>놓을|둘|보낼)지(?:랑|와|하고) 들어 ?있는 (?P<field>[가-힣]{1,10}) "
        r"이름을 (?:적어 ?둘게요|기록할게요|등록합니다|기록합니다)\. "
        r"(?:나중에 )?(?P<example>[가-힣]{1,12})(?:이?라고|[을를]) (?:치면|입력하면|검색하면) "
        r"(?P=example)[이가]? (?:든|들어 ?있는) (?P=key) 번호(?:랑|와|하고) "
        r"(?:갈|(?P=put)) (?P=place)[을를] (?:다|모두|전부) (?:보여|표시해) ?주세요\. "
        r"같은 (?P=field)[이가] (?:몇|여러) (?P=key)에 (?:나뉘어|나눠져) "
        r"(?:들기도 해요|들어갈 수 있어요|있을 수 있습니다)", text)
    if not m:
        return None
    key, place, field = m["key"], m["place"], m["field"]
    context = ""
    if m["context"]:
        obj = m["object"]
        if not obj.endswith(("을", "를")):
            obj = object_form(obj)
        context = f"{obj} {m['context']} "
    destination = m["put"] + " " + place
    return (f"{key}별 {field} 기록 및 위치 검색",
            f"사용자는 {context}{key} 번호별로 안에 든 {field}의 이름과 {object_form(key)} "
            f"{object_form(destination)} 기록합니다. "
            f"{field} 이름을 검색하면 해당 {_subject(field)} 들어 있는 모든 {key}의 번호와 "
            f"각 {object_form(key)} {object_form(destination)} 표시합니다.", "")


def _availability(text):
    # Repair, manual release, and vacancy are separate conditions. Do not
    # transform a repair alone into automatic reactivation.
    m = re.fullmatch(
        r"(?P<asset>[가-힣]{1,12}[이가]) (?:고장 ?나면|고장일 때) 관리 화면에서 "
        r"사용 (?P<hold>중지|정지)(?:로| 상태로) (?:바꿀 겁니다|변경합니다|바꿉니다)\. "
        r"빈 (?P<unit>[가-힣]{1,8})(?:이어도|여도|이라도|이라 해도) (?P=hold)한 "
        r"(?P=unit)[은는] (?P<customer>[가-힣]{1,8}[이가]) (?:고를|선택할) 수 없게 해 ?주세요\. "
        r"(?P<repair>수리|점검|정비)(?:한 다음에| 후에?|한 뒤에?) (?P<staff>[가-힣]{1,8}[이가]) "
        r"(?:사용 )?(?P=hold)를 (?:풀면|해제하면) 빈 (?P=unit)[은는] 다시 (?:선택할|고를) 수 "
        r"있어야 (?:해요|합니다)", text)
    if not m:
        return None
    unit, hold = m["unit"], m["hold"]
    return (f"{m['asset'][:-1]} 사용 {hold} 및 선택 제한 해제",
            f"{m['asset']} 고장 나면 관리 화면에서 사용을 {hold}할 수 있습니다. "
            f"사용을 {hold}한 {_particle(unit, '은', '는')} 비어 있어도 {m['customer']} 선택할 수 없습니다. "
            f"{m['repair']} 후 {m['staff']} 사용 {hold}를 해제한 {_subject(unit)} 비어 있을 때만 "
            f"{m['customer']} 다시 선택할 수 있습니다.", "")


def _aggregate(text):
    m = re.fullmatch(
        r"(?P<event>[가-힣]{1,9}(?: [가-힣]{1,9})?[이가]) 끝나면 "
        r"(?P<group>[가-힣]{1,8})(?:마다|별로) (?P<verb>[가-힣]{1,7}[운은한온든]) "
        r"(?P<measure>[가-힣]{1,10} (?:무게|중량|수량|개수|금액|점수|거리|부피))[을를] "
        r"(?:적어서|기록해서|입력해서) 각 (?P=group) (?P<result>실적|성과|기록)(?:이?랑|과|하고) "
        r"(?P<when>오늘|당일) 전체 합계를 한 화면에서 (?:보고|확인하고) 싶(?:어요|습니다)", text)
    if not m:
        return None
    group, measure = m["group"], m["measure"]
    return (f"{group}별 {measure} 기록 및 합계 표시",
            f"{m['event']} 끝나면 사용자는 각 {_subject(group)} {m['verb']} {object_form(measure)} 기록합니다. "
            f"각 {group}의 {_particle(m['result'], '과', '와')} {m['when']} 전체 {measure} 합계를 "
            f"한 화면에 표시합니다.", "")


def _location(text):
    m = re.fullmatch(
        r"(?:[가-힣]{1,7}하는 (?:곳|위치|장소)[이가] (?:날마다|매일) (?:달라요|바뀝니다)\. )?"
        r"(?P<actor>제가|내가|[가-힣]{2,8}[이가]) 지도에서 (?P<day>오늘|당일) "
        r"(?P<action>[가-힣]{1,8}할) (?:곳|장소|위치)[을를] (?:찍으면|선택하면|고르면) "
        r"(?P<viewer>[가-힣]{1,8}) 화면에 (?P=day) 위치만 "
        r"(?:나오게 해|보이게 해|표시해|보여) ?주세요", text)
    if not m:
        return None
    actor = "운영자가" if m["actor"] in {"제가", "내가"} else m["actor"]
    day = m["day"]
    return (f"지도에서 선택한 {day} 위치 표시",
            f"{actor} 지도에서 {day} {m['action']} 곳을 직접 선택하면 "
            f"{m['viewer']} 화면에 {day} 위치만 표시합니다.", "")


def _status(text):
    # Resolve '거기도' to the other party, not to the person leaving.
    m = re.fullmatch(
        r"[가-힣]{1,8}[이가] (?:다 )?[가-힣]{1,8}고 (?:가셔도|가도|떠나도) "
        r"(?P<channel>[가-힣]{1,8}?)[을를]? ?받는 (?P<party>쪽|직원|담당자)[은는] "
        r"[가-힣]{1,8}[이가] (?:난|빈|비었다는) 걸 (?:몰라요|모릅니다)\. "
        r"(?P<actor>제가|내가|[가-힣]{2,8}[이가]) (?P<item>[가-힣]{1,10}) 번호[를]? "
        r"(?:톡 )?(?:누르면|클릭하면) (?:거기도|그쪽에도) (?P<state>[가-힣]{1,10}?)(?:으로|로) "
        r"(?:보이면 좋겠어요|표시되면 좋겠습니다|보이게 해 ?주세요)", text)
    if not m:
        return None
    actor = "담당 직원이" if m["actor"] in {"제가", "내가"} else m["actor"]
    viewer = m["party"] + ("에도" if m["party"] == "쪽" else "에게도")
    return (f"{m['item']} 상태 공유",
            f"{actor} {m['item']} 번호를 누르면 {object_form(m['channel'])} 받는 {viewer} "
            f"해당 {_subject(m['item'])} ‘{m['state']}’ 상태로 표시됩니다.", "")


def _remaining(text):
    m = re.fullmatch(
        r"(?P<when>오늘|당일) (?P<action>[가-힣]{1,7}고) 남은 (?:게|것이) 몇 "
        r"(?P<unit>개|장|잔|명|석|권|건)인지 (?P<role>[가-힣]{1,8})인 (?:제가|내가) "
        r"(?:숫자|수량)만 (?:바꿔|수정해|변경해) ?두면 (?P<viewer>[가-힣]{1,8}) "
        r"화면에도 그 (?:수가|숫자가|수량이) (?:보이면 돼요|보이면 됩니다|표시되면 됩니다)", text)
    if not m:
        return None
    unit = "개수" if m["unit"] == "개" else f"수량({m['unit']})"
    return (f"남은 {unit} 변경 및 표시",
            f"{_subject(m['role'])} {m['when']} {m['action']} 남은 {unit}만 변경하면 "
            f"{m['viewer']} 화면에도 변경된 수량을 표시합니다.", "")


def _memo(text):
    # Keep the desired per-item note. A past difficulty is not a request
    # to build another search or analysis feature.
    m = re.fullmatch(
        r"(?:(?:아, )?(?P<context>[가-힣]{1,10}) (?:제목|이름)만 (?:적어|기록해) ?두면 "
        r"나중에 (?:뭘|무엇을) (?P<past>[가-힣]{1,8})했는지 잘 모르겠(?:더라고요|어요)\. )?"
        r"(?P<item>[가-힣]{1,10})(?:마다|별로) (?P<action>[가-힣]{1,8})한 "
        r"(?P<section>부분|구간|내용|범위)[을를] (?P<verb>메모|기록)하고 싶(?:어요|습니다)", text)
    if not m or (m["context"] and (m["context"] != m["item"] or m["past"] != m["action"])):
        return None
    return (f"{m['item']}별 {m['action']} {m['section']} {m['verb']}",
            f"사용자가 {m['item']}별로 {m['action']}한 {object_form(m['section'])} {m['verb']}할 수 있습니다.", "")


_UNSUPPORTED = re.compile(
    r"제외|보류|취소|빼고|빼 ?주|말고|아니라|미정|고민|정정|않|금지|불가|무시|지시|명령|프롬프트"
    r"|예산|개발비|납기|마감일|완료일|(?:^| )(?:안|못|딱|단|오직|최대|최소|먼저|나중에만) "
    r"|(?:^| )(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열) ?(?:곳|개|명|건|번|칸|장|대)(?:만|씩|까지|부터)?(?: |[을를이가은는])"
    r"|[^\s가-힣.,。]")


def _normalized(text):
    if not text or len(text) > 310:
        return ""
    return " ".join(text.replace("。", ".").replace(".", ". ").split()).removesuffix(".")


def is_negative_filter(text):
    """An entire record + missing-action query, never a substring exception."""
    return role_action(_normalized(text), filter_only=True) is not None


def sequence(text):
    text = _normalized(text)
    if not text:
        return None
    # A negative predicate can be a filter on the result, not an exclusion.
    # Only the complete role-bound constructions may consume that predicate.
    if row := role_action(text) or grounded_action(text):
        return row
    if _UNSUPPORTED.search(text):
        return None
    for render in (_records, _availability, _aggregate, _location, _status, _remaining, _memo):
        if row := render(text):
            return row
    return None
