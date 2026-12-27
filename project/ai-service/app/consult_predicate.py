"""Conservative Korean predicate forms for intake. Nothing here adds a new feature.

Only accept a form when the original object, modifier and complete predicate
are accounted for. Keep a role restriction separate from a project exclusion.
"""
import re


UNREGISTERED = (
    r"(?:(?:아직|사전에)\s*)?(?:(?:회원\s*가입|가입|등록|로그인|신청)(?:을)?\s*"
    r"(?:하지\s*않은|안\s*한|하지\s*못한)|(?:회원|등록자|가입자)(?:이|가)?\s*아닌|"
    r"미등록|미가입)\s*(?:사람|분|누구|고객|[가-힣]{1,12}(?:자|생|객|인|님|원|사|주|장))(?:도|은|는|이|가|만)?"
)
GUEST = (r"(?:(?:로그인|회원\s*가입|가입|등록)(?:을)?\s*(?:없이도?|하지\s*않아도|안\s*해도)|"
         r"비회원(?:도|은|이)?|회원이\s*아니(?:어도|라도)|" + UNREGISTERED + r")")
GUEST_ACCESS = re.compile(
    r"^(?:[^.!?]{1,45}\s+)?" + GUEST + r"\s*[^.!?]{0,60}?"
    r"(?:(?:볼|조회할|확인할|열람할|접근할|신청할|예약할|검색할|주문할|이용할|등록할|다운로드할|제출할)\s*수\s*있|"
    r"보게\s*해|조회가\s*가능|(?:보|조회하|열람하|확인하|검색하|다운로드하)고\s*싶)"
)
ACCESS_ONLY = re.compile(GUEST + r"\s*(?:(?:이용|접근)\s*)?(?:가능|허용)?(?:해요|합니다|해야\s*합니다)?[.!。~]?")
WAIVED_PREREQUISITE = re.compile(
    r"[^.!?]{1,45}(?:없이|하지\s*않아도|안\s*해도)\s*[^.!?]{0,55}?"
    r"(?:볼|조회할|확인할|열람할|접근할|신청할|예약할|검색할|주문할|이용할|등록할|다운로드할|제출할)"
    r"\s*수\s*있(?:게|어야|으면)"
)
HIDDEN_FIELD = r"(?:표시|노출|공개|포함|기재|출력|수록)"
NEGATIVE_END = r"하지\s*(?:마세요|마십시오|말아\s*(?:주세요|줘요?)|않게\s*해\s*주세요|않습니다)"
POLICY = re.compile(
    r"(?:하면|되면|보이면|나오면|보여\s*주면|드러나면|열리면|볼\s*수\s*있으면)\s*안\s*(?:되|돼|됩|됨)|"
    r"(?:파일|목록|화면|보고서|내역|명단|인쇄물|결과)(?:에|에서|에는).{0,40}?" + HIDDEN_FIELD + r"하지\s*(?:마|말|않)|"
    r"(?:표시|노출|공개|기재|출력|수록)" + NEGATIVE_END + r"|"
    r"(?:에게|한테|외에는|외의|이외).{0,40}?(?:금지|불가|보이지\s*않|허용하지\s*않)"
)
ROLE_ONLY = re.compile(r"(?:^|\s)(?:\w{1,14}(?:자|사|원|생|장|팀|인|님|주)|본인)만\s+.{0,52}?(?:조회|열람|볼|확인|승인|수정|삭제|추가|등록|신청|예약)")
VAGUE = re.compile(
    r"^(?:(?:그냥|아직|전혀|잘|저도|딱히|저는|저야|일단|우선|좀|조금|더|정확히|어떻게|많이|솔직히)\s*)*"
    r"(?:(?:모르겠|잘\s*모르)(?:어요|는데요|습니다|네요|어|다)|몰라요?|정한\s*(?:게|건)\s*없어요|"
    r"(?:설명|표현|정리|말씀드리|말)(?:이|을|하기|하기가|기|기가|하기는)?\s*(?:좀\s*)?(?:어렵|힘드|애매하|곤란하)(?:네요|습니다|어요|군요|다)|"
    r"(?:잘|편하게|예쁘게|알아서|좋게|멋지게|쉽게|깔끔하게|간단하게)\s*(?:만들어|해)?\s*(?:주세요|줘요?|부탁해요)|"
    r"(?:편해지|좋아지|편하|쉬워지|편리해지|간단해지|편해졌으|편했으|편리했으|쉬웠으|간단했으|좋았으|좋아졌으|쉬워졌으)면\s*"
    r"(?:좋겠(?:어요|습니다|다)|해요|한다|합니다))[.!~…]*$"
)
LIMIT = re.compile(r"(?:(\d{1,4})\s*(시간|분|일)|(하루|이틀|사흘|일주일))\s*(전|이내|안|후)")
DEFERRED = re.compile(
    r"^(.{2,50}?)(?:은|는|이|가|을|를|도)?\s*(?:아직\s*)?(?:잘\s*)?"
    r"(?:모르겠(?:어요|습니다|는데요)|(?:못|안)\s*정했(?:어요|습니다)|나중에\s*정할게요)$"
)
MINIMUM = re.compile(r"^(?:꼭\s*)?(?:필요한|원하는|있어야\s*하는)\s*(?:건|것은|기능은)\s*(.+?)(?:이에요|예요|입니다)$")
MANDATORY = re.compile(
    r"^(.{2,55}?)(?:은|는|이|가)\s*(?:(?:꼭|반드시|무조건)\s*(?:필요(?:해요|합니다)|있어야\s*(?:해요|합니다))|"
    r"(?:꼭\s*)?필수(?:\s*기능)?(?:입니다|예요|이에요|로\s*넣어\s*주세요)?)$"
)
SCREEN = re.compile(r"^(.{2,75}?)(할|볼|받을|올릴|쓸)\s*수\s*있는\s*(화면|페이지|사이트|웹사이트|앱|기능)(?:이|가|도|은|는)?\s*(?:필요(?:해요|합니다)|있었으면\s*좋겠어요)$")
OPERATING_LIMIT = re.compile(
    r"(?:\d{1,4}|한|두|세|네|하루|이틀)\s*(?:시간|분|일)(?:씩|까지만|까지|이내|이하|이상|만|으로\s*제한|[ ]*전)|"
    r"한\s*번에\s*\d{1,4}\s*(?:시간|분|일)|(?:최대|최소)\s*\d+\s*(?:시간|분|일)"
)
VIEW = r"(?:조회|확인|열람|검색|수정|등록|신청|승인|제출|다운로드|저장|발송|취소|출력|관리|정렬|발급|계산|변경|삭제|비교|배정)"
ENDING = (r"(?:할\s*수\s*있(?:으면\s*좋겠(?:어요|습니다)|게\s*해\s*주(?:세요|셔야\s*해요)|어야\s*(?:합니다|해요))|"
          r"하(?:고\s*싶(?:어요|습니다|은데요)|려구요|게\s*해\s*주세요)|해\s*(?:주세요|줘요?|줬으면\s*(?:해요|좋겠어요))|해요|합니다)")
REQUEST = re.compile(r"(?:보고|올리고|내려받고|보내고)\s*싶|보여\s*(?:줘|줬|주)|" + VIEW + ENDING
                     + r"|(?:나왔|보였|표시됐|나오면|보이면|확인됐)으면|(?:을|를)\s*올리면")
VISUAL = re.compile(
    r"(?P<obj>.+?)(?:을|를)\s*"
    r"(?P<mod>(?:[\w.·/]+(?:에서|으로|로|에|마다|별|에게)\s+)?(?:직접\s*)?)"
    r"(?P<verb>보여\s*주|보여\s*줬|보여\s*줘|보고|올리고|볼|올릴|" + VIEW + r")"
    r"(?P<tail>.*)$"
)
OUTPUT = re.compile(
    r"^(.{1,58}?)(을|를)\s*(올리|업로드하|입력하|적으|선택하|제출하|등록하)면\s*"
    r"(.{1,58}?)(?:을|를|이|가)\s*"
    r"(?:((?:계산|산출|표시|출력|저장|발송|검색|정렬|조회|변환))" + ENDING + r"|"
    r"(?:나왔|보였|표시됐|나오|보이)(?:으)?면\s*(?:해요|좋겠어요|좋겠습니다))$"
)


def particle(word, pair):
    """Select a Korean particle after a role or noun."""
    return pair[int((ord(word[-1]) - 44032) % 28 == 0)]


def short_cutoff(text):
    """Complete a bare upper bound without inferring an event or changing the unit."""
    match = re.fullmatch(
        r"(취소|변경|신청|수정|환불|접수|등록)(?:은|는| 마감은)?\s*"
        r"(\d{1,4}\s*(?:시간|분|일))\s*(전까지(?:만)?)[.]?", text.strip())
    if not match:
        return None
    verb, duration, bound = match.groups()
    return verb, f"{verb}{particle(verb, '은는')} {duration} {bound} 가능합니다."


def restriction(text):
    # Rendering an excluded *field* as an excluded download discards the
    # operation itself. Retain both the target surface and the prohibited field.
    denied = re.fullmatch(r"(.{1,75}?)\s*(" + HIDDEN_FIELD + ")" + NEGATIVE_END, text)
    if denied and POLICY.search(text):
        target, action = denied.groups()
        obj = re.sub(r"^.{1,18}?(?:에는|에서|에)\s+", "", target)
        obj = re.split(r"(?:은|는|을|를)\s*($|.+)", obj, maxsplit=1)[0]
        return f"{obj} {action} 제한", f"{target} {action}하지 않습니다."
    hidden = re.fullmatch(r"(.{1,30}?)(?:은|는|이|가)\s*(.{1,30}?(?:에|에서|에는))\s*(?:나오|보이|표시되|노출되)면\s*안\s*(?:됩니다|돼요|됨)", text)
    if hidden:
        obj, location = hidden.groups()
        return f"{obj} 표시 제한", f"{location} {obj}{particle(obj, '을를')} 표시하지 않습니다."
    viewer = re.fullmatch(r"(.{1,24}?)(?:에게|한테)(?:는)?\s*보여\s*주면\s*안\s*(?:됩니다|돼요|됨)", text)
    if viewer:
        return f"{viewer[1]} 열람 제한", f"{viewer[1]}에게는 열람을 허용하지 않습니다."
    if POLICY.search(text):
        return "이용 제한 조건", re.sub(r"안\s*돼요$", "안 됩니다", text) + "."
    return None


def structured_request(text):
    """Derive a title and a statement from an explicit trigger, output or access mode."""
    if ACCESS_ONLY.fullmatch(text) and (gate := re.match(GUEST, text)):
        return "이용 자격 조건", f"{gate[0]} 이용할 수 있어야 합니다."
    if (denied := restriction(text)):
        return denied
    if match := OUTPUT.fullmatch(text):
        source, case, verb, result, op = match.groups()
        verb = {"올리": "업로드하", "적으": "입력하"}.get(verb, verb)
        op = op or "표시"
        return (f"{result} {op}",
                f"{source}{case} {verb}면 {result}{particle(result, '을를')} {op}합니다.")
    # Topic-first and gate-first word orders are equivalent for access wishes.
    # Keep any actor and input condition intact in the statement.
    wish = re.fullmatch(r"(.+?)\s+(보|조회하|열람하|확인하|검색하|다운로드하)고\s*싶(?:어요|습니다|은데요)", text)
    if wish and (gate := re.search(GUEST, wish[1])):
        prefix = wish[1][:gate.start()].strip()
        suffix = wish[1][gate.end():].strip()
        subject = suffix or prefix
        obj = re.sub(r"(?:은|는|을|를)$", "", subject)
        if obj:
            action = "조회" if wish[2] == "보" else wish[2].removesuffix("하")
            mode = "미등록자" if "등록" in gate[0] else "비회원"
            scope = (prefix + " " if prefix and suffix else "") + gate[0]
            return f"{mode} {obj} {action}", f"{scope} {obj}{particle(obj, '을를')} {action}할 수 있어야 합니다."
    object_first = re.fullmatch(
        r"(.{1,36}?)(?:은|는|을|를)\s+(" + GUEST + r"|\w{1,16}만)\s+"
        r"(볼|조회할|열람할|확인할|신청할|수정할|등록할|예약할|주문할|검색할|접근할|다운로드할)\s*수\s*있"
        r"(?:게\s*해\s*(?:주세요|줘요)|게\s*하고\s*싶(?:어요|습니다)|어야\s*(?:합니다|해요)|으면\s*좋겠어요)", text)
    if object_first:
        obj, actor, action = object_first.groups()
        mode = actor[:-1] + " 전용" if actor.endswith("만") else "비회원"
        verb = "조회" if action == "볼" else action[:-1]
        return f"{mode} {obj} {verb}", f"{actor} {obj}{particle(obj, '을를')} {verb}할 수 있어야 합니다."
    independent = re.fullmatch(r"(.{2,35}?)(?:은|는|을|를)\s*(" + GUEST + r")\s*보게\s*해\s*(?:줘요?|주세요)", text)
    if independent:
        obj = independent[1]
        gate = "회원 가입 없이" if "가입" in independent[2] else "로그인 없이"
        return f"비회원 {obj} 조회", f"{gate} {obj}{particle(obj, '을를')} 조회할 수 있어야 합니다."
    gated = re.fullmatch(
        r"(" + GUEST + r"|\w{1,14}만)\s+(.{1,32}?)(?:을|를)\s*"
        r"(볼|조회할|열람할|확인할|신청할|수정할|등록할|예약할|주문할|검색할|접근할|다운로드할)\s*수\s*있"
        r"(?:게\s*해\s*(?:주세요|줘요)|게\s*하고\s*싶(?:어요|습니다)|어야\s*(?:합니다|해요)|으면\s*좋겠어요)", text)
    if gated:
        actor, obj, action = gated.groups()
        if re.fullmatch(UNREGISTERED, actor):
            mode = ("미등록자" if "등록" in actor else "미신청자" if "신청" in actor else "비회원")
            if actor.endswith("만"):
                mode += " 전용"
        elif actor.endswith("만"):
            mode = actor[:-1] + " 전용"
        else:
            mode = "비회원"
        verb = "조회" if action == "볼" else action[:-1]
        return f"{mode} {obj} {verb}", f"{actor} {obj}{particle(obj, '을를')} {verb}할 수 있어야 합니다."
    exclusive = re.fullmatch(r"(.{1,35}?)(?:은|는|을|를)\s*(\w{1,16})만\s*(" + VIEW + ")" + ENDING, text)
    if exclusive:
        obj, actor, op = exclusive.groups()
        return f"{actor} 전용 {obj} {op}", f"{actor}만 {obj}{particle(obj, '을를')} {op}할 수 있어야 합니다."
    if LIMIT.search(text) and "취소" in text:
        body = re.sub(r"취소하게\s*해\s*(?:주세요|줘요)$", "취소할 수 있어야 합니다", text)
        return "취소 가능 기한", re.sub(r"있어야\s*해요$", "있어야 합니다", body) + "."
    if OPERATING_LIMIT.search(text) and re.search(r"예약|대여|이용|신청|반납|환불|변경", text):
        target = re.split(r"(?:은|는|이|가)\s+|(?:한\s*번에|최대|최소)\s+", text, maxsplit=1)[0].strip()
        label = "가능 기한" if LIMIT.search(text) else "시간 제한"
        return f"{target} {label}", re.sub(r"가능해야\s*(?:합니다|해요)$", "허용합니다", text) + "."
    return None


def object_action(text, subject):
    """Preserve modifiers such as device, date grouping and selection scope."""
    match = VISUAL.fullmatch(text)
    if not match:
        return None
    obj, mod, verb, rest = match.groups()
    if verb.startswith("보여") and re.fullmatch(r"(?:세요|으면\s*(?:해요|좋겠어요)|요|고|셨으면\s*합니다)", rest):
        action, end = "조회", "표시합니다."
    elif verb in {"올리고", "보고"} and re.fullmatch(r"\s*싶(?:어요|습니다|은데요)", rest):
        action = "등록" if verb == "올리고" else "조회"
        end = f"{action}할 수 있어야 합니다."
    elif verb in {"볼", "올릴"} and re.fullmatch(r"\s*수\s*있(?:어야\s*(?:해요|합니다)|으면\s*좋겠어요|게\s*해\s*주세요)", rest):
        action = "등록" if verb == "올릴" else "조회"
        end = f"{action}할 수 있어야 합니다."
    elif re.fullmatch(VIEW, verb) and re.fullmatch(ENDING, rest):
        action = verb
        end = f"{verb}할 수 있어야 합니다." if re.search(r"싶|수\s*있", rest) else f"{verb}합니다."
    else:
        return None
    name = subject(obj)
    if not name:
        return None
    name = re.sub(r"^(?:맡긴|등록한|신청한|작성한)\s+", "", name)
    group = re.fullmatch(r"(\w+별)로\s*", mod)
    view = re.fullmatch(r"(\w{2,12}?)(?:으로|로)\s*", mod)
    if group:
        name = f"{group[1]} {name}"
    elif view and action == "조회":
        name += " " + view[1]
    prefix = text[:match.start("verb")]
    return f"{name} {action}", prefix + end


def resolve_access_object(items, sources):
    """Fill a pronoun-free prohibition only from the same, immediately preceding access rule."""
    for key, item in list(items.items()):
        if item.kind != "CONDITION" or not item.text.endswith("에게는 열람을 허용하지 않습니다."):
            continue
        role = item.text.partition("에게는")[0]
        grounding = sources.get(item.source_ids[0], "") if item.source_ids else ""
        pattern = (r"(?:^|[.!?]\s+)([^.!?]{1,35}?)(?:은|는|을|를)\s*\w{1,16}만\s*(?:조회|열람|확인)"
                   + ENDING + r"[.!?]\s+" + re.escape(role) + r"(?:한테|에게)")
        subjects = re.findall(pattern, grounding)
        if len(subjects) == 1:
            obj = subjects[0]
            items[key] = item.model_copy(update={"title": f"{obj} 열람 제한 ({role})",
                                                  "text": f"{role}에게는 {obj} 열람을 허용하지 않습니다."})


def resolve_joined_object(items, sources, saved):
    """Carry a shared object across adjacent predicates in the same verified source.

    Only fill the object of an otherwise bare modifier + action. A second
    subject, explicit object, question, or competing antecedent blocks this.
    """
    for key, item in items.items():
        if key in saved or item.state != "KNOWN" or item.kind != "FEATURE" or len(item.source_ids) != 1:
            continue
        bare = re.fullmatch(r"(\w+별)로\s*(검색|조회|정렬|분류|확인)합니다\.", item.text)
        if not bare:
            continue
        group, action = bare.groups()
        raw = sources.get(item.source_ids[0], "")
        matches = re.findall(
            r"(?:^|[.!?]\s+)(?:(\w{2,12}(?:이|가|만))\s+)?([\w ]{1,36}?)(을|를)\s*"
            r"(?:등록|저장|관리|접수|입력|수집)하고[,\s]+" + re.escape(group) + "로\\s*" + action,
            raw,
        )
        if len(matches) == 1:
            actor, obj, case = matches[0]
            prefix = actor + " " if actor else ""
            items[key] = item.model_copy(update={
                "title": f"{obj} {group} {action}",
                "text": f"{prefix}{obj}{case} {group}로 {action}할 수 있어야 합니다.",
            })


NAMED_CAPABILITY = re.compile(
    r"(?P<object>[\w·+.-]+)(?:을|를)\s*(?:직접\s*)?"
    r"(?:볼|조회할|확인할|열람할|신청할|예약할|등록할|검색할|주문할|다운로드할|제출할|이용할)"
    r"\s*수\s*있(?:어야|도록|게|습니다)"
)
EXPORT = re.compile(
    r"(?P<format>엑셀|xlsx|csv|스프레드시트|파일|보고서|명단)\s*(?:파일)?"
    r"[^.!?。;\n]{0,40}?(?:다운로드|저장|추출|내보내|내보낼|내려받|받고|받아|출력)", re.I
)
FIELD_NAME = re.compile(
    r"(?:(?:[\w· -]{0,25}?)(?:(?:전화|휴대폰|핸드폰|팩스|연락|주문|접수)\s*번호|연락처|이메일(?:\s*주소)?|주소|이름|성명|생년월일|"
    r"식별자|아이디|사번|학번|우편번호|주민등록번호|금액|단가|수량|메모|비고|생일|계좌번호)|"
    r"[\w· -]{1,26}?\s*(?:필드|컬럼|열))"
)


def resolve_output_fields(items, sources, saved):
    """Scope an omitted data field to the immediately preceding export.

    Only use one source and an included export. Never reinterpret an independently
    excluded feature, such as messaging, or a prior saved exclusion.
    """
    for key, omitted in list(items.items()):
        if key in saved or omitted.state != "EXCLUDED" or len(omitted.source_ids) != 1:
            continue
        field = omitted.title.strip()
        if not FIELD_NAME.fullmatch(field):
            continue
        if not any(item.kind == "FEATURE" and item.state == "KNOWN"
                   and item.source_ids == omitted.source_ids and EXPORT.search(item.text)
                   for item in items.values()):
            continue
        source = sources.get(omitted.source_ids[0], "")
        # Adjacency matters when an intake contains several unrelated operations.
        matches = list(re.finditer(EXPORT.pattern + r"[^.!?。;\n]{0,30}?[.!?。;\n,，]+\s*"
                                   + re.escape(field) + r"(?:은|는|을|를)\s*(?:제외|빼)", source, re.I))
        if not matches:
            # The correction may precede a restricted list of fields in the same sentence.
            matches = list(re.finditer(re.escape(field) + r"(?:은|는|을|를)\s*(?:빼고|제외하고)\s*"
                                       r"[\w ·,]{1,48}?만\s*(?P<format>엑셀|xlsx|csv|스프레드시트)"
                                       r"(?:\s*파일)?로\s*(?:뽑|내보내|다운로드|저장|출력)", source, re.I))
        if len(matches) != 1:
            continue
        typed = re.search(r"엑셀|xlsx|csv|스프레드시트", matches[0][0], re.I)
        fmt = typed[0] if typed else matches[0]["format"]
        surface = fmt if fmt in {"파일", "보고서", "명단"} else f"{fmt} 파일"
        if fmt.lower() in {"엑셀", "xlsx", "csv", "스프레드시트"} and not field.endswith(("열", "필드", "컬럼")):
            field += " 열"
        items[key] = omitted.model_copy(update={
            "title": f"{surface} {field} 제외", "kind": "CONDITION", "state": "KNOWN",
            "text": f"{surface}에는 {field}{particle(field, '을를')} 포함하지 않습니다.",
        })


def resolve_access_actions(items, saved):
    """A named operation remains a feature even if no login or prepayment is required.

    The actor and permission stay in its text. An unqualified permission such as
    '로그인 없이 볼 수 있어야 합니다' cannot supply a missing business action.
    """
    for key, item in list(items.items()):
        if key in saved or item.kind != "CONDITION" or item.state != "KNOWN":
            continue
        if not (GUEST_ACCESS.match(item.text) or WAIVED_PREREQUISITE.search(item.text)):
            continue
        if POLICY.search(item.text) or re.search(r"금지|허용하지|제외|미정|불가", item.text):
            continue
        named = NAMED_CAPABILITY.search(item.text)
        if named and named["object"] not in {"기능", "정보", "이것", "내용", "항목", "그것", "것"}:
            items[key] = item.model_copy(update={"kind": "FEATURE"})
