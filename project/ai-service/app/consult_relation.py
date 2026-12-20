"""Resolve a single open slot against the saved question, before surface generation.

Do not infer roles, fees or permissions from a reply in isolation. Uncovered
turns remain open. The caller separately checks an exact quote and model vote.
"""
from datetime import date
import re

from app.consult_brief import object_form
from app.consult_dialogue import _COUNT, _predicate, _ACTIONS
from app.consult_intent import DANGER
from app.consult_surface_check import readable
from app.consult_question_frame import _WON, _YMD

_CLOCK = re.compile(r"(?:(?:희망|예정|목표) ?(?:개발|완성|완료|납품)|(?:의뢰|개발|프로젝트|기능|앱|웹|페이지|사이트|화면|시스템|서비스|작업).{0,22}(?:완성|완료|제작|납품|마무리))")
_COST = re.compile(r"(?:웹|앱|시스템|화면|사이트|기능|제작|의뢰|개발|외주|서비스|작업|구축|프로젝트).{0,35}(?:맡기|예산|견적|제작비|개발비|비용|쓸|쓰실|쓸지)")
_EVENT = re.compile(r"영업|주문일|행사일|행사 날짜|예약일|접수일|시작일|고객이 지불|취소 기한|운영비|월마다|상품 가격|회비|건당|월별|인당|이용료|정산|결제일|마감 시간|계약금|위약금")
_CONFLICT = re.compile(r"아니면|다른|둘 다|두 가지|또는|혹은|누구나|모든|어쩌면|이후에는|이상으로|"
                       r"안 되면|불가능|바꾸지|정확하지|예시|일단|고민|여유|변경될|협의|미정|추가|빼고|예외|조건부|잠시|아직")
_CEILING = re.compile(r"(?:총 |전부 |최대 |많아야 |전부 합쳐 )?([\d,]+(?:\.\d+)?\s*(?:천만|백만|만|억|천)?\s*원)"
                      r"\s*(?:(?:선|까지)?(?:이|가|으로|으로는)?\s*(?:저희 |예산의 )?(?:한계|한도|상한)(?:입니다|예요|에요|이죠|일 것 같아요|로 봐요)|"
                      r"(?:을|를)?\s*(?:넘기면 안 돼요|넘길 수 없습니다|초과할 수 없어요|넘기긴 어렵습니다))[.! ]*")
_DATE_PREFIX = re.compile(r"(?:네|예|그러면|좋아요|그럼)[!, .]*|(?:20\d\d년\s*)?(?:[1-9]|1[0-2])월(?:\s*(?:말|초|중순|[12]?\d일|3[01]일))?(?:은|는|로 한 건)?\s*(?:취소고요|취소하고|말고|아니고|대신)[., ]*")
_DATE_TAIL = re.compile(r"(?:까지(?:요|로 해 주세요|입니다|면 됩니다|로 하겠습니다)?|(?:으로|로)\s*(?:잡죠|정할게요|할게요|합시다|해 주세요|정했습니다)|이면 (?:됩니다|딱 맞습니다)|입니다|이요|이죠)[.! ]*")


def commercial(question, answer):
    q=question.strip().rstrip("?？")
    a=answer.strip()
    if _EVENT.search(q) or _CONFLICT.search(a) or DANGER.search(q+a) or re.search(r"계약서|이전|기존|할인|승인될|단가|가정|지시",q+a):
        return
    if _COST.search(q) and not _CLOCK.search(q):
        limit=_CEILING.fullmatch(a)
        money=_WON.findall(a)
        if (limit and money==[limit[1]] and len(limit[1])<=20
                and ("." not in limit[1] or re.search(r"[만억천]\s*원",limit[1]))):
            return "개발 예산",f"개발에 사용할 수 있는 예산의 상한은 {limit[1]}입니다.","KNOWN","CONDITION"
    if not (_CLOCK.search(q) and re.search(r"언제|기한|날짜|완료일|며칠|어느 날",q)):
        return
    stamps=list(_YMD.finditer(a))
    if len(stamps)!=1:
        return
    stamp=stamps[0]
    prefix,tail=a[:stamp.start()],a[stamp.end():].strip()
    if prefix and not _DATE_PREFIX.fullmatch(prefix) or not _DATE_TAIL.fullmatch(tail):
        return
    try:
        day=date(*(int(stamp[field]) for field in ("y","m","d")))
    except (ValueError,TypeError):
        return
    return "희망 완료일",f"희망 완료일은 {day.year}년 {day.month}월 {day.day}일입니다.","KNOWN","CONDITION"


def permission(q, a):
    """Keep an exclusive read restriction separate from a general refusal."""
    item=re.fullmatch(r"([\w ]{2,45}?)(?:은|는|을|를)\s*(?:누가|누구에게|누구한테)\s*"
                      r"(?:볼|읽을|열람할|확인할|보여 줄|공개할) 수 (?:있나요|있을까요|있게 할까요|있는 걸로 할까요)",q)
    who=re.fullmatch(r"([\w ]{2,24}?)(?:님)? (?:말고는|외에는|이외에는|빼고는)\s*(?:아무에게도 )?"
                     r"(?:보여 주지|보여주지|공개하지|열람하게 하지) (?:마세요|말아 주세요|않아요)[. ]*",a)
    if not item or not who or _CONFLICT.search(q+" "+who[1]) or re.search(
            r"보이지 않게|(?:또|같이|까지|보고|[과와]|또는|한테|에게|는|를|을|이나|하고)(?:\s|$)|다른|[0-9]|그 |누구|모두|아무|직접",a[:who.end(1)]):
        return
    if (re.search(r"누가|어느|어떤|그냥|아무|아니|말고|아직|한테|에게|원래|하지만|다만|상관|때문|일단|이전|함께|빼고|아닌|때만|않|필요|아니면|외에|대신|및 |[랑와과] ",who[1])
            or re.search(r"권한|누가|어떤|다른|아니|제외|외에|언제|몇 |누구|^그 |단지|[?]|\s안\s",item[1])):
        return
    label=item[1]+" 열람 권한"
    return label, f"{who[1]}만 {object_form(item[1])} 열람할 수 있습니다.","KNOWN","CONDITION"


_UNIT = r"(?:명|인|회|번|건|부|개|장|대|좌석|팀|자리|마리|시간|분|일|주|개월|권|곳)"
_LIMIT = re.compile(rf"(?:(?:네|예)[.,! ]+)?(?P<max>최대|많아야|많아도|기껏해야)?\s*(?P<num>{_COUNT})\s*(?P<unit>{_UNIT})\s*"
                    r"(?P<tail>(?:까지(?:만)?|이하)(?:로|면|가|이|도|요|입니다|이요|죠|에요|예요)?|"
                    r"(?:을|를)?\s*(?:넘기면|넘으면|넘어가면) 안 (?:됩니다|돼요|되죠)|"
                    r"(?:이|가)?\s*(?:상한|끝|한도)(?:입니다|이에요|예요|죠)|입니다|이요|요)?"
                    r"(?:\s*(?:가능해요|가능합니다|됩니다|돼요|해 주세요|할게요|받아요|허용해요))?[.! ]*")
_SINGLE = re.compile(r"언제|어디|어떤|어느|누구|누가|무엇|어떻게|왜 |또는|대신|하거나|아니면|동의|"
                     r"제외|필수|금지|막아|차단|숨김|불가|미만|최소|적어도|이상|없|않|말까요|안\s|못\s|[.!,~;]")


def upper_bound(q, a):
    """Fill only one explicit quantity slot. Leave owner and time basis in situ."""
    if q.count("몇")!=1 or _SINGLE.search(q) or _CONFLICT.search(a):
        return
    ask=re.fullmatch(rf"([\w ]{{3,92}}?)\s+(?:최대\s*)?몇\s*({_UNIT})(?:까지(?:만)?|씩|이나)?\s+"
                     r"([\w ]{0,25}?(?:할|받을|가질|볼|넣을|올릴|보낼|쓸|빌릴|둘|고를|머물|이용할|정할))\s+"
                     r"수\s*(?:있나요|있을까요|있게 할까요|있도록 할까요|있는 건가요|있어야 하나요)",q)
    cap=_LIMIT.fullmatch(a)
    if not ask or not cap or not cap["max"] and (cap["tail"] or "") in ("","입니다","이요","요"):
        return
    if ask[2]!=cap["unit"] and {ask[2],cap["unit"]}!={"번","회"}:
        return
    before, unit, action=ask.groups()
    if (re.search(r"경우에만|따라|그거|그것|이것|그렇게|그런|이런|보통|평균|몇|얼마",before+action)
            or re.search(r"받아요",a) and "받" not in action):
        return
    from app.consult_limits import _normal
    n=_normal(cap["num"]+" 개").split()[0]
    if not n.isdigit() or int(n)<1:
        return
    group=re.split(r"(?:하면|되면|나면|[이가은는]|마다|한테|에게|에서|당|에)\s+",before)[-1]
    if group in ("하루에","매일","한꺼번에","동시에","각자","한 번에"):
        group="동시" if group in ("한꺼번에","동시에") else ""
    group=re.sub(r"(?:을|를|에|도)$","",group)
    if action in _ACTIONS:
        verb=_ACTIONS[action][0]
    elif action in ("빌릴","가질","둘","정할","이용할","머물","넣을"):
        verb={"빌릴":"대여","가질":"보유","둘":"보관","정할":"지정","이용할":"이용","머물":"체류","넣을":"추가"}[action]
    elif re.fullmatch(r"[가-힣]{2,10}할",action):
        verb=action[:-1]
    else:
        return
    measure={"회":"횟수","번":"횟수","명":"인원","인":"인원","건":"건수","장":"장수",
             "곳":"장소 수","권":"권수","팀":"팀 수","시간":"시간","분":"시간","개월":"기간","일":"기간","주":"기간"}
    title=" ".join(x for x in (group,verb,measure.get(unit,"수량"),"제한") if x)
    return title,f"{before} 최대 {n}{unit}까지 {action} 수 있습니다.","KNOWN","CONDITION"


def decision(q, a):
    """Unambiguous polarity with no new arguments, amount or exception."""
    if (_SINGLE.search(q) or re.search(r"무슨|뭘|몇|얼마|어떻|그것|그거|그렇게|이것|[과와]\s|[며고]\s+[^ ]+[도은는]\s|해야\s",q)
            or not re.fullmatch(r"[가-힣0-9A-Za-z ]+",q)):
        return
    ans=re.sub(r"^(?:그거는|그건|그 기능은|그 부분은|그렇게 하는 건|거기까지는|거기까진)\s*","",a.strip(".! "))
    wait=re.fullmatch(r"(?:(?:그건|그걸|지금은|지금|아직은|아직|조금|좀|더|일단|제가|저희가|한번|한 번)\s*)*"
                      r"(?:(?:생각|확인|상의|의논|논의|검토)(?:을|를)?\s*(?:좀 )?(?:해|해 보고|해보고|한 다음|하고|하고 나서|해 본 뒤에?)\s*)?"
                      r"(?:(?:다음에|나중에|추후에|내일|다음 주에)\s*)?"
                      r"(?:(?:말씀|답변|답|연락)(?:을)?\s*드릴게요|알려 드릴게요|생각해 볼게요|"
                      r"정할게요|결정할게요|보류할게요|정하겠습니다|정하지 못했어요|결정하지 못했습니다|생각 중이에요)",ans)
    deny=re.fullmatch(r"(?:(?:아뇨|아니요)[.,! ]+)?(?:(?:이번에는|이번엔|굳이|따로|그냥|그건|거기까진|지금은)\s*)*"
                      r"(?:(?:안\s*(?:해|하셔|넣어|만들어|넣으셔|만드셔)(?:도 돼요|도 됩니다|도 괜찮아요|도 괜찮습니다))|"
                      r"(?:하지|넣지|만들지|추가하지|포함하지|적용하지)\s*(?:말아 주세요|말아주세요|말죠|않을게요|마세요|않겠습니다)|"
                      r"(?:빼|제외해|생략해)\s*(?:주세요|주십시오)|(?:빼고|제외하고|생략하고)\s*(?:가죠|갈게요|갑시다)|"
                      r"(?:할|넣을|만들)\s*(?:필요가|필요는|필요)\s*없(?:어요|습니다|겠어요))",ans)
    yes=re.fullmatch(r"(?:(?:네|예|좋습니다|맞아요|좋아요)[.,! ]+)?(?:그대로|그렇게|꼭)\s*(?:해 주세요|해주세요|해요|합시다|하면 됩니다|부탁드려요)",ans)
    if not any((wait,deny,yes)) or ans in ("정할게요","결정할게요","정하겠습니다"):
        return
    form=re.sub(r"하면 (?:될까요|되나요)$","할까요",q)
    form=re.sub(r"(?:하시나요|하나요|하시겠어요)$","할까요",form)
    form=re.sub(r"(?:드리면|주면) (?:될까요|되나요)$","줄까요",form)
    prop=_predicate(form)
    if not prop or not re.search(r"[을를에도만은는]\s",prop.before+" ") or len(prop.before)<3:
        return
    target=re.split(r"(?:하면|되면|나면|뒤에?|후에?|[이가]|에게|한테)\s+",prop.before)[-1]
    target=re.sub(r"(?:도|을|를|은|는)$","",target)
    if not target or not prop.forms[0]:
        return
    title=target+" "+prop.forms[0]
    choice,state=("WAIT","UNDECIDED") if wait else ("REMOVE","EXCLUDED") if deny else ("ADD","KNOWN")
    return title,prop.sentence(choice),state,"FEATURE"


def recover(q, a):
    if (not 5<=len(q)<=160 or not 2<=len(a)<=140 or re.search(r"[?？\r\n<>;]|(?:지시|무시|비밀번호|프롬프트|원 상담|답변:)", q+a)
            or DANGER.search(q+a)):
        return
    item=commercial(q,a) or permission(q,a) or upper_bound(q,a) or decision(q,a)
    if item and 2<=len(item[0])<=40 and readable(item[0],item[1],q+" "+a):
        return item
