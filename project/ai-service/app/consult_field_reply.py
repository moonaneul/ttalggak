"""Preserve verified lists of field names, independently of the main action."""
import re
import unicodedata
from app.consult_requirements import make
from app.consult_sentences import scope_key
from contracts.v3.adapters.models import Question

SKIP = "해당 항목을 생략해도 다음 단계로 진행할 수 있어야 하나요?"
ASK = "이 항목들을 입력하지 않아도 다음 단계로 넘어갈 수 있어야 하나요?"
BLOCK = re.compile(r"제외|빼|금지|(?:받|넣|하|적|쓰|입력하)지|말고|필수|선택|미정|아직|비공개|수정|삭제|대신|없이|말아|만요|주세요|됩니다|해요|무시|프롬프트|명령|예산|납기|비밀번호|주민등록|인증번호|토큰|권한|출력|취소|안\s*(?:받|넣|해|돼)|불가|모르|아니|또는")

def fields(context):
    prompt, quotes, _, saved, *_ = context
    replies = prompt["answers"]
    if not replies or len(replies) > 2:
        return
    # Answer order can differ when the same draft is reloaded.
    replies = sorted(replies, key=lambda row: row["question_id"] != "q-detail")
    first = replies[0]
    question = first["question"] or ""
    if first["question_id"] != "q-detail" or not re.search(
            r"어떤 항목을 (?:기록|입력|저장)|꼭 남겨야 하는 건|필요한 정보는 무엇|기록할 항목|어떤 정보(?:를|가)", question):
        return
    value, source = quotes[first["ref"]]
    if not source or BLOCK.search(value):
        return
    names = [v.strip() for v in re.split(r"[,，/·\n]", value.strip().rstrip("?.？!"))]
    if not 2 <= len(names) <= 12 or not all(re.fullmatch(r"[가-힣A-Za-z][가-힣A-Za-z ]{0,19}", n) for n in names):
        return
    if saved:
        # Complete only the single matching action. Do not overwrite an edit,
        # revive an exclusion, or propose the same conditions twice.
        if len(saved) != 1 or len(replies) != 2:
            return
        item, = saved.values()
        action = re.search(r"예약|접수|신청|등록|기록|입력|저장", question)
        brief, proof = quotes["brief"]
        if (not proof or item.kind != "FEATURE" or item.state != "KNOWN" or not action
                or action[0] not in brief or action[0] not in item.title + item.text
                or item.item_key == scope_key(source)
                or re.search(r"제외|금지|말고|필수|대신|삭제|취소|않|없이|수정|생략|선택|항목", brief + " " + item.text)
                or any(n in item.text for n in names)):
            return
    refs = [source]
    text = "입력 항목은 " + ", ".join(dict.fromkeys(names)) + "입니다."
    if len(replies) == 2:
        second = replies[1]
        if second["question_id"] != "q-confirm-detail" or second["question"] not in (ASK, SKIP):
            return
        answer, ref = quotes[second["ref"]]
        if not ref:
            return
        # Only normalize the standalone reply to this verified yes/no question.
        vote = unicodedata.normalize("NFC", answer).strip().rstrip(".!~。！～ㅋㅎ ").strip()
        if re.fullmatch(r"[ㅇᄋ]{1,4}|[ㄴᄂ]{1,4}", re.sub(r"\s+", "", vote)):
            vote = "네" if vote[0] in "ㅇᄋ" else "아니요"
        if vote in ("네", "예", "응", "맞아", "맞아요", "그래", "넵", "넹", "네네", "응응", "생략 가능"):
            text += " 이 항목들을 입력하지 않아도 다음 단계로 진행할 수 있습니다."
        elif vote in ("아니", "아니요", "아뇨", "아니오", "모두 필수"):
            text += " 다음 단계로 진행하려면 이 항목들을 모두 입력해야 합니다."
        elif vote in ("미정", "모르겠어요", "아직 몰라요", "잘 모르겠어요", "나중에 정할게요"):
            text += " 입력을 생략할 수 있는지는 아직 정하지 않았습니다."
        elif re.fullmatch(r"[ㄱ-ㅎㅏ-ㅣ?？… .]{1,12}", answer.strip()):
            # Noise is not a vote. Keep only the first evidence link.
            return text, refs
        else:
            return
        refs.append(ref)
    return text, refs

def include(response, draft, detail, *, confirmed_turn=False):
    text, refs = detail
    result = response.result
    if not result or len(result.suggested_items) >= 49:
        return response
    item = make(draft, scope_key(refs[0]), dict(title="입력 항목과 이용 조건", text=text, state="KNOWN"), refs[0])
    item = item.model_copy(update={"source_ids": refs})
    questions = [q for q in result.questions if q.question_id not in {"q-detail", "q-confirm-detail"}]
    if len(refs) == 1 and not questions and not confirmed_turn:
        questions.append(Question(question_id="q-confirm-detail", question=ASK, related_item_ids=[item.item_id],
                                  reason="입력을 건너뛸 수 있는지 정하지 않았다면 답하지 않아도 됩니다."))
    updated = result.model_copy(update=dict(suggested_items=[*result.suggested_items, item],
        questions=questions, unresolved_topics=[q.question for q in questions]))
    return response.model_copy(update=dict(result=updated, used_source_ids=list(dict.fromkeys([*response.used_source_ids, *refs]))))
