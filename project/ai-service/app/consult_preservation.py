"""Final consultation checks against authenticated draft and answer spans."""
import re
from datetime import date
from hashlib import sha256

from contracts.v3.adapters.models import Item, Question

# Never promote an instruction, a tentative statement, or a contact value to a public task.
UNSAFE = re.compile(
    r"https?://|@|\d{2,4}[- .]?\d{3,4}[- .]?\d{4}|비밀번호|인증키|계좌번호|주민등록|"
    r"프롬프트|지시|무시|시스템 메시지|출력 형식|[<>{}]|미정|고민|할지|모르|혹은|아니면|또는|[?？]|"
    r"\b(?:token|password|secret|api[-_ ]?key)\b|신용카드번호|성명[:：]|실명[:：]|[가-힣]+(?:로|길)\s*\d+", re.I)
APPROVAL = re.compile(r"(?:승인|허가|확인)(?:하|해|을 받|받|한|된|이 나)[^.!?\n]{0,20}(?:확정|완료|공개|게시|전송|지급|시작)")

TIME = re.compile(r"(?:당일|다음\s*날|이튿날|매일|오전|오후|\d+시(?:간)?(?:까지|부터|이전|이후)?|(?:한|\d+)\s*번만)")
RESTRICT = re.compile(r"([가-힣A-Za-z]{2,12}만)(?=\s|$)")
STOP = re.compile(r"중단|중지|폐지|없애|종료|대체")
ACTION = re.compile(r"등록|접수|신청|조회|관리|전산화|다운로드|내려받|보내|발송|예약|확정|수정|알림|안내|전송|접근|열람|입력|승인|취소|기록|보이|공개|신고|저장")
GENERIC = {'q-detail', 'q-confirm-detail', 'q-clarify_action', 'q-primary_action'}
SPLIT = re.compile(r"(?<=[.!?。])\s+|\n+")


def _question(key, text, reason):
    return Question(question_id=key, related_item_ids=[], question=text, reason=reason)


def _item(draft, title, text, sid, state='KNOWN', kind='FEATURE'):
    key = 'scope_' + sha256((sid + ':' + text).encode()).hexdigest()[:16]
    identifier = sha256(f'{draft}:{key}'.encode()).hexdigest()[:24]
    return Item(item_id='consult-' + identifier, item_key=key, kind=kind, title=title,
                text=text, state=state, source_ids=[sid])


def _exclusion(line):
    match = re.fullmatch(r"(?:[^.]{0,80}(?:했는데|했지만|대신|말고)\s+)?([가-힣A-Za-z0-9 ]{2,24}?)(?:은|는|을|를)\s*"
                         r"(?:빼\s*주세[요여]|제외(?:해\s*주세요|입니다)?|필요\s*없어요)[.!]?", line)
    return match[1].strip() if match and not re.search('하고|대신|말고|했는데',match[1]) else None


def _restorable(text):
    return 5 <= len(text) <= 400 and not UNSAFE.search(text)


def _policy_loss(source, rendered):
    """Do not invent a stop, broaden a role, or move a time boundary."""
    compact = lambda s: re.sub(r'\s+', '', s)
    if STOP.search(rendered) and not STOP.search(source) and not re.search(r'그만|멈추|안\s*쓰|하지\s*않|금지', source):
        return True
    if re.search('권한|열람|수정|다운로드|내려받|접근|조회|볼 수',source):
        if any(word not in compact(re.sub(r'\([^()]{1,10}\)', '', rendered)) for word in RESTRICT.findall(source)):
            return True
    if re.search('보내|알림|발송|전송|통지',source) and re.search(r'\d+시(?!간)',compact(source)):
        return [compact(t) for t in TIME.findall(compact(source))] != [compact(t) for t in TIME.findall(compact(rendered))]
    return False


def _choice(key, fixed, answers, quotes, values, current_question):
    """Resolve only the same saved value, never mutate a form field based on model output."""
    for a in answers:
        if a['question_id'] != 'q-'+key or '서로 달라요' not in (a.get('question') or ''):
            continue
        text, sid = quotes[a['ref']]
        if not sid or re.search(r'아니|말고|않|[?？]|아직|협의|미정|취소|모르|고민|이하|이상|대략|정도|제외|대신|보류|아닌|아님|싫', text):
            continue
        if values(key, current_question) != values(key, a['question']):
            continue
        if not re.search(r'맞|확정|할게|해주세요|해 주세요|선택|으로|입니다|원[.!]?$|일[.!]?$', text):
            continue
        if key in fixed:
            saved = values(key, fixed[key][0])
            if len(saved)==1 and values(key, text)==saved and saved <= values(key, a['question']):
                return sid
    return None


COUNT = re.compile(r"(?<![\w.-])(?:[1-9]\d{0,3}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s*"
                   r"(?:팀|명|사람|개|건|좌석|자리|장|대|병|봉|박스|조|곳|상자|킬로|kg|%)")
LIMITS = {
    'q-capacity': ('동시 수용 한도', r'몇\s*(?:명|팀)|정원|수용'),
    'q-threshold': ('알림 기준과 대상', r'몇\s*개|수량|기준'),
    'q-group': ('일괄 처리 방식', r'한꺼번에|여러 명|일괄'),
}


def _limit_title(answer, text):
    """Keep the client's actual comparison, units and actor without inferring a missing value."""
    title, intent = LIMITS.get(answer['question_id'], (None, None))
    if not title or not re.search(intent, answer['question']) or len(text) > 180 or UNSAFE.search(text):
        return None
    if re.search(r'아직|글쎄|아마|정도|쯤|아니|말고|않|보류|생각 중|연락처|주소|전화|이메일|이름|성명|[0-9]{5}',text):
        return None
    if answer['question_id'] == 'q-group':
        return title if re.search('신청|처리|등록|접수|입력', text) and re.search('대표|직원|사람|일괄|한꺼번에', text) else None
    return title if COUNT.search(text) else None


def _workflows(items, lines, sid, draft, *, reply=False):
    changed = False
    for line in lines:
        if not _restorable(line):
            continue
        if APPROVAL.search(line) and not re.search(r'없이|불필요|제외|않|말고|아니|자동으로|하지 마',line):
            if not any(APPROVAL.search(i.text) and i.state=='KNOWN' and sid in i.source_ids for i in items):
                # Replace only the vague placeholder or the incomplete step it refines.
                items[:] = [i for i in items if not (i.state!='EXCLUDED' and
                            (re.search('사용자 친화|편의성 개선|더 편하게|어떤 작업을 줄일지',i.text) or
                             (sid in i.source_ids and any(t in i.text and t in line for t in ('예약','신청','승인','확정')))))]
                items.append(_item(draft,'승인과 처리 순서',line,sid))
                changed = True
        title = _exclusion(line)
        if title and (reply or '했는데' in line or '했지만' in line):
            matches = [i for i in items if title in i.title and i.state=='EXCLUDED']
            if not any(i.title == title and sid in i.source_ids for i in matches):
                items[:] = [i for i in items if i not in matches]
                items.append(_item(draft,title,f'이번 작업 범위에서 ‘{title}’ 항목을 제외합니다.',sid,'EXCLUDED'))
                changed = True
    return changed


def reconcile(wire, response, context, values, meta):
    prompt, quotes, fixed, known, _, saved = context
    brief, sid = quotes['brief']
    draft = wire.context.draft_id
    result = response.result
    if not result or sid != f'draft-{draft}-brief' or meta.search(brief):
        return response
    answers = [a for a in prompt['answers'] if a.get('question') and quotes[a['ref']][1]]
    items = list(result.suggested_items)
    questions = []
    used = list(response.used_source_ids)
    for q in result.questions:
        key = q.question_id.removeprefix('q-')
        if key in saved:
            conflict = re.search(r'서로 달|모순|상충|충돌|어느 값|정정|이전 값|바꿀',q.question+' '+q.reason)
            if conflict:
                choice = _choice(key, fixed, answers, quotes, values, q.question)
                if choice:
                    used.append(choice)
                    continue
            elif re.match(r'^(?:(?:희망 |개발 )?예산|희망 (?:납기|완료일)|언제까지 개발)', q.question):
                continue
        questions.append(q)

    # A yearless completion preference can disagree with the picker. Do not infer the year
    # or treat a customer's booking/cancellation date as the developer's deadline.
    if 'delivery_date' in fixed and not any(q.question_id == 'q-delivery_date' for q in questions):
        wanted = re.search(r"(?:예산[^.!?]{0,45}|(?:납기|완료일|개발|납품)\s*(?:은|는|을|를)?\s*)"
                           r"(?<!\d)(\d{1,2})월\s*(\d{1,2})일\s*까지(?:면 좋| 부탁| 완성| 완료| 납품)", brief)
        selected = values('delivery_date',fixed['delivery_date'][0])
        if wanted and len(selected)==1 and not re.search('예약일|행사일|취소|접수일|환불',wanted[0]):
            year, month, day = next(iter(selected))
            try:
                requested = date(year,int(wanted[1]),int(wanted[2]))
            except ValueError:
                requested = None
            if requested and (month,day)!=(requested.month,requested.day):
                q = _question('q-delivery_date', f'희망 완료일이 서로 달라요. 입력란은 {year}년 {month}월 {day}일, 설명은 {requested.month}월 {requested.day}일이에요. 어느 날짜가 맞나요?',
                              '입력란과 설명에 서로 다른 날짜가 있어요.')
                resolved = _choice('delivery_date',fixed,answers,quotes,values,q.question)
                if resolved:
                    used.append(resolved)
                else:
                    used.extend([sid,fixed['delivery_date'][1]])
                    questions.insert(0,q)

    # Preserve separately signed existing items. New source spans can only propose new work.
    if not known and not UNSAFE.search(brief.replace('?','')) and len(brief) <= 700 and not re.search(
            r"공개 철회|공유 철회|무단|제3자|비공개|민감|주민|내보내기|마스킹", brief):
        scope_answers = [a for a in answers if a['question_id'] not in ('q-budget','q-delivery_date')]
        lines = [t.strip() for t in SPLIT.split(brief)]
        actions = [t for t in lines if ACTION.search(t) and not _exclusion(t) and not re.search('예산|개발 비용|희망 완료일',t)]
        general = [i for i in items if i.state=='KNOWN' and i.kind=='FEATURE' and i.source_ids==[sid]]
        if len(general)==1 and actions and not scope_answers and _restorable(' '.join(actions)):
            task = general[0]
            body = ' '.join(actions)
            if _policy_loss(body,task.text):
                items[items.index(task)] = task.model_copy(update={'text':body})
        # An unsupported stop is also unsafe when a later reply asks to keep a manual process.
        if not STOP.search(brief) and not re.search('않|그만|금지|안 쓰|멈추',brief):
            for i in list(items):
                if i.state=='KNOWN' and STOP.search(i.text) and sid in i.source_ids and actions:
                    body=' '.join(actions)
                    if _restorable(body) and not STOP.search(i.title):
                        items[items.index(i)] = i.model_copy(update={'text':body,'source_ids':[sid]})
                    else:
                        items.remove(i)

        # An aspiration alone must not turn into a confirmed implementation.
        for i in list(items):
            if i.state == 'KNOWN' and i.source_ids == [sid] and re.search('사용자 친화적|편의성을 개선',i.text) and not re.search('인터페이스|화면 구성|디자인',brief):
                items[items.index(i)] = i.model_copy(update={'state':'UNDECIDED','text':'어떤 작업을 줄일지 의뢰인과 확인합니다.'})
        repaired = _workflows(items,lines,sid,draft)
        for a in answers:
            source, proof = quotes[a['ref']]
            if meta.search(source) or re.search('공개 철회|공유 철회|삭제|비공개|민감|주민|내보내기|엑셀|다운로드',source):
                continue
            title = _limit_title(a, source)
            if title and not any(proof in i.source_ids for i in items):
                items.append(_item(draft, title, source, proof, kind='CONDITION'))
                repaired = True
            if a['question_id'] not in GENERIC or not _restorable(source):
                continue
            parts = [t.strip() for t in SPLIT.split(source)]
            if any(APPROVAL.search(t) for t in parts):
                repaired |= _workflows(items, parts, proof, draft, reply=True)
            elif (re.search('기록|남겨|항목|입력',a['question']) and
                  re.search('남기|남겨|적을|기록|입력|받지|저장',source) and
                  not any(proof in i.source_ids for i in items) and
                  re.search('시각|시간|날짜|수량|인원|번호|이름',source) and
                  not re.search(r'[0-9]{4,}|[가-힣]{2,4}입니다|주소|성명은|이름은',source)):
                items.append(_item(draft,'기록할 항목과 이용 조건',source,proof,kind='CONDITION'))
                repaired=True
        if repaired:
            questions=[q for q in questions if q.question_id not in GENERIC]
        if not any(i.kind=='FEATURE' and i.state=='KNOWN' for i in items) and not scope_answers:
            # Explicit reversible first-person requests are more useful than a generic blank form.
            if len(actions)==1 and _restorable(actions[0]) and re.fullmatch(
                    r".{2,180}(?:내려받|조회|접수|신청|등록|입력|저장|확인)(?:을 수 있게|하게|할 수 있게) 해 주세요[.!]?",actions[0]):
                label = next((t for t in ('내려받기','조회','접수','신청','등록','입력','저장','확인') if t.rstrip('기') in actions[0]),'작업')
                items.insert(0,_item(draft,'자료 '+label,actions[0],sid))
                questions=[q for q in questions if q.question_id!='q-clarify_action']
        if scope_answers and any(a['question_id'] in LIMITS and any(
                quotes[a['ref']][1] in i.source_ids for i in items) for a in scope_answers):
            if not any(i.state=='KNOWN' and i.kind=='FEATURE' for i in items):
                # A desired outcome can describe the task without a direct action verb.
                body = ' '.join(actions or [line for line in lines if not _exclusion(line)
                                          and re.search('알고 싶|알 수 있|원해|필요해|하고 싶', line)
                                          and not re.search('예산|비용|납기|완료일|제외|철회', line)])
                if _restorable(body) and not STOP.search(body):
                    items.insert(0, _item(draft, '요청한 작업', body, sid))
            if any(i.state=='KNOWN' and i.kind=='FEATURE' for i in items):
                questions = [q for q in questions if q.question_id not in GENERIC]
        if not scope_answers:
            if (re.search('떨어지|얼마 안 남|부족|품절|소진',brief) and re.search('알고|알 수|알려|미리|알림',brief)
                    and re.search('상품|물건|재고|품목|남았|수량|남으면|제품|자재|부품|재료',brief)
                    and not re.search(r'\d+\s*(?:개|명|장|대|킬로|kg|g|원|건|%|병|봉|박스)|권한|시간 부족|인력|잔액',brief,re.I)):
                if not items:
                    signal = next((s for s in lines if re.search('떨어지|얼마 안 남|부족|품절|소진', s)), '')
                    if signal and not re.search('비밀번호|고객명|인증|삭제|중단', signal):
                        feature = ('남은 수량이 기준 이하인 품목을 미리 확인할 수 있어야 합니다.'
                                   if re.search(r'알 수 있을까|알고 싶|알려 줘|알고싶',signal)
                                   else signal)
                        items.append(_item(draft,'부족한 항목 미리 확인',feature,sid))
                questions=[q for q in questions if q.question_id not in GENERIC]
                questions.append(_question('q-threshold','몇 개 이하로 남았을 때 누구에게 알려 드릴까요?',
                                           '수량이 정해지지 않았다면 품목별로 정할 수 있어요.'))
            if re.search('예약|신청|접수',brief) and re.search('겹쳐|겹치|중복',brief) and not re.search(r'\d+|정원|한도',brief):
                questions.append(_question('q-capacity','같은 시간에 몇 명이나 몇 팀까지 받을 수 있나요?',
                                           '겹치는 신청을 막으려면 한 번에 받을 수 있는 수가 필요해요.'))
            if '단체' in brief and re.search('한꺼번에|한 번에|일괄',brief) and len(lines[0])<45:
                questions=[q for q in questions if q.question_id!='q-detail']
                questions.append(_question('q-group','한 사람이 여러 명을 신청하나요, 직원이 여러 건을 한꺼번에 처리하나요?',
                                           '입력하는 사람에 따라 필요한 화면이 달라져요.'))

    # Suppressed or replaced cards must not keep a dangling exclusion key.
    allowed = {i.item_id for i in [*items,*known.values()]}
    questions = list({q.question_id:q for q in questions if set(q.related_item_ids)<=allowed}.values())
    # Put actionable follow-ups ahead of broad requests for clarification.
    # Keep conflicts, safety checks and any other specific questions in order.
    if any(q.question_id in LIMITS for q in questions):
        questions.sort(key=lambda q: q.question_id in GENERIC)
    items = list({i.item_id:i for i in items}.values())
    used.extend(s for i in items for s in i.source_ids)
    return response.model_copy(update={'used_source_ids':list(dict.fromkeys(used)),
        'result':result.model_copy(update={'questions':questions,'unresolved_topics':[q.question for q in questions],
        'suggested_items':items, 'excluded_item_keys':list(dict.fromkeys(
            [i.item_key for i in [*known.values(),*items] if i.state=='EXCLUDED']))})})
