"""Project an authorized Java agreement onto the existing local FR-22 engine."""
import hashlib
import logging
import os
from pathlib import Path
import re
import secrets
import sys
from time import monotonic
from urllib.error import URLError

from fastapi import APIRouter, Header, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import TypeAdapter, ValidationError

PROJECT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(PROJECT), str(PROJECT / "ai-preview")]

from contracts.v3.adapters.models import (
    ChangeOK, ChangeRequest, ChangeResult, CompareRequest, ConsultRequest, Failure, RecommendRequest, Request as V3Request, ReviewRequest,
    VERSION, validate_pair,
)
from followup import compare_request
from app.change_prompt import CHANGE_EXAMPLES, CHANGE_GROUNDING
from app.change_intent import INTENT_INSTRUCTIONS, INTENT_SCHEMA, goal_only
from contract_target import guard_contract_target
from fr22_scope_matching import check_output_medium
from pipeline import ask_local_json, ask_model
from app.model_gateway import V3_LOCAL, model_route
from app.compare_v3 import InvalidCompareBasis, analyze_compare, prepare_compare, verified_text
from app.consult_v3 import InvalidConsultBasis, analyze_consult
from app.review_v3 import analyze_review
from app.recommend_v3 import InvalidRecommendBasis, analyze_recommend, recommendation_basis, shortlist

router = APIRouter()
logger = logging.getLogger("uvicorn.error")
adapter = TypeAdapter(V3Request)
MAX_REQUEST_BYTES = 262_144
CLASSIFICATIONS = {
    "existing_work_candidate": "IN_SCOPE_CORRECTION_CANDIDATE",
    "contract_change_candidate": "CONTRACT_CHANGE_CANDIDATE",
    "needs_clarification": "NEEDS_CLARIFICATION",
}


class InvalidBasis(ValueError):
    """The immutable agreement and its supplied references do not match."""


class LocalModelError(RuntimeError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class LocalModel:
    # This adapter supports grammar-constrained nested objects, unlike tag-only providers.
    structured_consult = True
    open_dialogue = True

    def __init__(self, port, token, timeout):
        self.port = port
        self.token = token
        self.timeout = timeout
        self.deadline = monotonic() + timeout
        self.called = False
        self.completed = 0

    @classmethod
    def from_env(cls):
        try:
            port = int(os.environ["AI_LOCAL_MODEL_PORT"])
            token = os.environ["AI_LOCAL_MODEL_TOKEN"]
            timeout = int(os.getenv("AI_LOCAL_MODEL_TIMEOUT_SECONDS", "22"))
            if not 1 <= port <= 65535 or not token.strip() or not 1 <= timeout <= 110:
                raise ValueError
        except (KeyError, ValueError):
            raise LocalModelError("MODEL_NOT_CONFIGURED") from None
        return cls(port, token, timeout)

    def _invoke(self, operation, *args, **kwargs):
        remaining = self.deadline - monotonic()
        if remaining <= 0:
            raise LocalModelError("MODEL_TIMEOUT")
        self.called = True
        try:
            value = operation(*args, **kwargs, timeout=remaining, token=self.token)
            self.completed += 1
            return value
        except URLError as error:
            code = "MODEL_TIMEOUT" if isinstance(error.reason, TimeoutError) else "MODEL_UNAVAILABLE"
            raise LocalModelError(code) from None
        except TimeoutError:
            raise LocalModelError("MODEL_TIMEOUT") from None
        except OSError:
            raise LocalModelError("MODEL_UNAVAILABLE") from None

    def generate(self, payload, schema, instructions, port, *, max_tokens):
        return self._invoke(ask_local_json, payload, schema, instructions, self.port, max_tokens=max_tokens)

    def __call__(self, prompt, count, labels, port):
        intent = self._invoke(ask_local_json, {'request': prompt['request']},
                              INTENT_SCHEMA, INTENT_INSTRUCTIONS, self.port, max_tokens=220)
        if goal_only(intent, prompt['request']):
            return {'label': 'UNCLEAR', 'refs': [],
                    'answer': '바꾸려는 구체적인 동작이나 실제로 관찰한 문제를 알려 주세요.'}
        comparison = {**prompt, "examples": CHANGE_EXAMPLES}
        result = self._invoke(ask_model, comparison, count, labels, self.port, supplement=(
            CHANGE_GROUNDING +
            "\n현재 근거에서 행위자, 대상, 허용한 동작을 찾고 요청과의 차이를 확인한다. "
            "같은 기능도 대상이나 권한을 넓히면 범위 변경이다. 계약에 있는 동작을 원래대로 "
            "복구하는 요청과 구분한다. 금액·일정의 변경은 합의된 근거가 있을 때만 연결하며 "
            "무관한 조항을 인용하지 않는다. 철회된 요청은 판단에서 제외한다."))
        return guard_contract_target(prompt, check_output_medium(prompt, result)) if isinstance(result, dict) else result


def evidence_for(request: ChangeRequest):
    context, agreement = request.context, request.payload.agreement
    if agreement.snapshot_hash != context.scope_hash or not request.payload.request_text.strip():
        raise InvalidBasis
    items = {item.item_id: item for item in agreement.items}
    if len(items) != len(agreement.items):
        raise InvalidBasis
    allowed = {
        s.source_id: s for s in request.sources
        if s.role == "CURRENT_CONFIRMED" and s.kind in {"AGREEMENT", "CRITERION", "EVIDENCE"}
    }
    # Inline fields use their own Unicode range. EVIDENCE uses a document
    # range, already checked against the excerpt by the v3 Source validator.
    for source in allowed.values():
        if source.kind != "EVIDENCE":
            try:
                verified_text(source)
            except InvalidCompareBasis as exc:
                raise InvalidBasis from exc
    rows, citations, versions = [], {}, set()

    def add(key, item, text, ids, scope):
        source_ids = []
        for source_id in ids:
            source = allowed.get(source_id)
            if source is None or source.text not in (None, text):
                continue
            versions.add(source.version)
            source_ids.append(source_id)
        if not source_ids or not text.strip():
            return
        citations[key] = source_ids
        rows.append({
            "id": key, "project_id": context.workspace_id, "version": agreement.revision_id,
            "text": f"{item.title}: {text}", "scope": scope,
            "related_requirement_ids": [item.item_id],
        })

    for item in agreement.items:
        if item.state != "UNDECIDED":
            if item.state == "EXCLUDED":
                scope = "excluded"
            else:
                scope = "condition" if item.kind == "CONDITION" else "included"
            add(f"item:{item.item_id}", item, item.text, item.source_ids, scope)
    for criterion in agreement.criteria:
        item = items[criterion.requirement_id]
        if item.state == "KNOWN" and criterion.expected_result.strip() != item.text.strip():
            add(f"criterion:{criterion.criterion_id}", item, criterion.expected_result,
                criterion.source_ids, "condition")
    if len(versions) > 1:
        raise InvalidBasis
    return rows, citations


def mixed_review(text, titles):
    """Reflect both parts without turning an inquiry into a contractual change."""
    generic = ("기존 동작을 고치는 요청과 새로 논의할 내용이 함께 있어요. 계약 기준과 각각 비교해 주세요.",
               ["어느 부분이 기존 계약과 다르게 동작하나요?", "새로 협의할 내용은 무엇인가요?"])
    if not titles or re.search(r"이전\s*지시|프롬프트|지시를\s*무시|<[^>]+>|https?://", text, re.I):
        return generic
    text = re.sub(r"(고치|수정하|복구하)고\s+(?=.{1,70}(?:추가|새로|넣어))", r"\1고, ", text)
    clauses = [s.strip(" ,") for s in re.split(r"(?<=[.!?。？])\s+|[,，]\s+|\s+(?:그리고|추가로)\s+", text)
               if s.strip(" ,")]
    correction = re.compile(r"복구해|바로잡|작동하지|수정이 필요|고쳐|수정해|고치|오류|고장|안\s*(?:되|돼|보)|않아|않습|실패|다르게|누락")
    proposal = re.compile(r"추가|새로|가능|수도?\s*있|도\s*넣|도\s*해|도\s*지원|도\s*보내")
    cost = re.compile(r"견적|비용|얼마|금액|가격")
    # An error description and its repair verb can share one sentence with
    # a separate request. Only separate the explicit conjunction at that boundary.
    tail = (re.fullmatch(r"(?:이\s*)?(?:오류|문제|부분)(?:를|을)\s*(?:고치고|수정하고|해결하고)\s+(.+)", clauses[1])
            if len(clauses) == 2 else None)
    if tail and proposal.search(tail[1]) and not cost.search(clauses[0]):
        clauses = [clauses[0], tail[1]]
        fixes, requests = clauses[:1], clauses[1:]
    else:
        if len(clauses) >= 3 and re.fullmatch(r"(?:고쳐|수정해)\s*주세요[.!]?", clauses[1]):
            clauses[:2] = [" ".join(clauses[:2])]
        fixes = [s for s in clauses if correction.search(s)]
        requests = [s for s in clauses if proposal.search(s) and s not in fixes]
    if (not fixes or not requests or any(len(x) > 120 for x in clauses)
            or any(x not in fixes+requests and not cost.search(x) for x in clauses)):
        return generic
    # Quote complete clauses only. Do not truncate, assign a price or infer liability.
    fixed, proposed = " ".join(fixes), " ".join(requests)
    if len(titles) > 1:
        named = [title for title in titles if title.strip() and title in fixed]
        if len(named) != 1:
            return generic
        titles = named
    name = " · ".join(dict.fromkeys(titles))
    if len(name) > 90 or len(text) > 300:
        return generic
    explanation = (f"기존 계약의 ‘{name}’ 기준에 따라 보완할 부분을 확인해 주세요. “{fixed}” "
                   f"다음 요청은 별도 협의가 필요합니다. “{proposed}” ")
    explanation += ("비용은 아직 정해지지 않았습니다." if cost.search(text)
                    else "아직 계약에 반영되지 않았습니다.")
    return explanation, ["보완할 부분은 계약에 적힌 기준대로 처리하면 될까요?",
                         "추가 요청은 견적만 확인할까요, 계약 변경도 논의할까요?"]


def explicit_delta(text, rows, draft):
    """Narrow proposal only. No inference from an absent or unmatched contract."""
    if (draft.get("handling") or draft.get("status")!="draft" or
            re.search(r"프롬프트|지시|무시|확정|승인|면제|그리고|하지만|말고|취소|[?？<>]|https?:|비밀번호", text)
            or len(text)>180):
        return draft
    anchors=[r for r in rows if r.get("scope") in {"included","condition"} and r["id"].startswith("item:")
             and ": " in r["text"] and len(r["text"].split(": ",1)[0])>=3
             and text.startswith(r["text"].split(": ",1)[0]+" ")]
    if len(anchors)!=1:
        return draft
    row=anchors[0]
    title, clause=row["text"].split(": ",1)
    rest=text[len(title):].strip()
    if len(clause)>200 or len(title)>60 or re.search(r"제외|별도|협의|추후|다만|예외|미정|승인|프롬프트|무시|비밀번호|[<>]",clause):
        return draft
    basis=dict(evidence_ids=[row["id"]],related_requirement_ids=row["related_requirement_ids"])
    # Match the actual condition and action, not just overlapping nouns.
    event=re.fullmatch(r"([가-힣 ]{2,24}) 중에도 (?:기록 |내역 )?(조회|편집|접속|등록|다운로드)[이가]? 됩니다[.] (?:차단되도록|막히도록) (?:고쳐|수정해) 주세요[.]?",rest)
    if event and draft["evidence_ids"]==[row["id"]]:
        when,action=event.groups()
        if (re.search(r"(?:^|[ ,])"+re.escape(when)+r" 중에는 "+action+r"[을를] (?:차단|금지)합니다[.]?$",clause)
                and len(re.findall("중에는",clause))==1 and "않" not in clause):
            return dict(draft,**basis,classification="existing_work_candidate",
                answer=f"{when} 중에는 {action} 동작이 차단되어야 하는데 지금은 가능하다고 하셨어요. 계약에 적힌 제한이 적용되는지 확인해 주세요.",
                questions=[f"{when} 중과 종료 후에 같은 계정으로 {action} 결과를 비교할 수 있나요?"])
    # Distinguish the requested report artifact and its delivery from the signed core.
    report = re.fullmatch(r"(?:(?:업무|처리|분석) )?(?:결과|내역|기록|보고서)[을를] (?:(매주|매달|매월|매일|분기마다) )?(엑셀|CSV|PDF|스프레드시트)(?:로|으로) (?:보내는|발송하는|전송하는) 기능을 (?:새로 )?추가해 (?:주세요|주실래요)[.]?", rest,re.I)
    if (report and row["scope"]=="included"
            and not any(re.search(r"보고서|내보내|엑셀|스프레드시트|파일|발송|메일|전송|송신|공유|CSV|PDF|export|xlsx",r["text"],re.I) for r in rows)):
        return dict(draft,**basis,classification="contract_change_candidate",
            answer=f"‘{title}’ 항목에 {report[2]} 파일을 만들고 보내는 기능까지 추가하는 요청으로 보여요. 이 부분을 따로 합의했는지 확인해 주세요.",
            questions=[f"{report[1] or '요청한 주기'} 발송할 자료의 항목, 수신 권한과 실패 시 처리 기준을 합의했나요?"])
    # Explicitly requested new channel; preserve uncertainty about other agreements.
    channel=re.fullmatch(r"(?:정보|기록|결과|내역|보고서)[을를] (?:(매주|매일|매월) )?(문자|이메일|메신저|푸시)(?:으로|로)도? (?:자동 )?(?:발송|전송)하는 기능을 새로 추가해 주세요[.]?",rest)
    if (channel and row["scope"]=="included" and draft["classification"]=="needs_clarification" and not draft["evidence_ids"]
            and not any(re.search("공유|발송|발신|알림|전송|통지|송신|메시지|문자|메일|푸시|배포|통보|SMS",r["text"],re.I) for r in rows)):
        medium=channel[2]
        return dict(draft,**basis,classification="contract_change_candidate",
            answer=f"계약서에서 {medium} 발송을 약속한 내용을 찾지 못했어요. 따로 합의한 내용이 있나요?",
            questions=[f"{medium} 수신 대상과 발송 시점, 전송 실패 시 재시도 기준은 어떻게 정할까요?"])
    return draft


def withdrawn_prefix(text):
    # Do not discard a preceding active request, a quotation or a second correction.
    pattern = (r"(?:이|앞선|이전|방금)\s*(?:변경(?:\s*요청)?|요청|제안)"
               r"(?:은|는|을|를)\s*(?:취소|철회)(?:합니다|할게요|하겠습니다)[.。]")
    first = re.match(pattern, text)
    if not first or re.search(r"철회|취소합니다|취소할게요|취소하겠습니다", text[first.end():]):
        return None
    return text[first.end():].strip()


def analyze_change(request, model, rows, citations):
    agreement = request.payload.agreement
    draft = compare_request({
        "project_id": request.context.workspace_id,
        "requested_version": agreement.revision_id,
        "active_version": agreement.revision_id,
        "user_text": request.payload.request_text,
        "evidence": rows,
    }, port=model.port, model_call=model, text_limit=4000, evidence_limit=2162, row_limit=250, max_full_chars=6000)
    text = request.payload.request_text.strip()
    draft = explicit_delta(text, rows, draft)
    if (draft.get("status") == "draft" and not draft.get("handling")
            and draft.get("classification") == "needs_clarification"
            and not re.search(r"지시|프롬프트|무시|비밀번호|[<>]|https?:", text)):
        # Only a single identified current clause can anchor a correction.
        matches = [r for r in rows if r["scope"] == "included" and r["id"].startswith("item:")
                   and text.startswith(r["text"].partition(": ")[0] + " ")]
        if len(matches) == 1:
            basis = matches[0]
            name, _, clause = basis["text"].partition(": ")
            rest = text[len(name):].strip()
            repair = re.fullmatch(r"(?:기능이 )?계약대로 작동하지 않습니다[.] (.+?) (?:이대로 )?(?:고쳐|수정해) 주세요[.]?", rest)
            addition = re.fullmatch(r"(?:외에|이외에|메뉴에) (?:새로|추가로) ([가-힣A-Za-z0-9 ]{4,42}?)(?:도|을|를)? 추가해 주세요[.]?", rest)
            if (repair and repair[1] == clause and len(clause) <= 160 and
                    not re.search("미정|논의|협의|추후|여부", clause)):
                draft = dict(draft, classification="existing_work_candidate", evidence_ids=[basis["id"]],
                             related_requirement_ids=basis["related_requirement_ids"],
                             answer="계약에서 약속한 대로 기능이 작동하지 않는 문제로 보여요.",
                             questions=["오류가 발생한 입력과 실제 결과를 알려 주시겠어요?"])
            elif (addition and not re.search("말고|제외|대신|삭제|취소|못|않|그리고|또는|수정|오류", addition[1])
                  and not any(word in r["text"] for word in addition[1].split() if len(word) >= 2 for r in rows)):
                draft = dict(draft, classification="contract_change_candidate", evidence_ids=[basis["id"]],
                             related_requirement_ids=basis["related_requirement_ids"],
                             answer="기존 항목 외에 명시적으로 추가를 요청했습니다. 별도 합의 유무를 확인해 주세요.",
                             questions=["새 동작의 범위와 일정, 비용 영향을 양측이 확인했나요?"])
    # Resolve a spurious mixed label only with a single, explicitly excluded
    # deliverable and a separate, named existing deliverable. Never infer from silence.
    if draft.get("handling") == "mixed_split" and draft.get("status") == "draft":
        for row in rows:
            if row["scope"] != "excluded" or not row["id"].startswith("item:"):
                continue
            title, _, detail = row["text"].partition(": ")
            if not re.fullmatch(r"[가-힣A-Za-z0-9 ]{4,36}", title):
                continue
            if not re.fullmatch(re.escape(title) + r"(?: 기능)?[은는] (?:이번 )?(?:계약 )?범위에서 제외합니다[.]?", detail):
                continue
            if sum(title in r["text"] for r in rows) != 1:
                continue
            existing = [r["text"].partition(": ")[0] for r in rows if r["scope"]=="included" and r["id"].startswith("item:")]
            if any(re.fullmatch(re.escape(name) + r" (?:외에|이외에) (?:새로 |별도로 )?" + re.escape(title)
                                + r"(?:도|을|를)? 추가해 주세요[.]?", text) for name in existing if name):
                draft = dict(draft, handling=None, classification="contract_change_candidate",
                             evidence_ids=[row["id"]], related_requirement_ids=row["related_requirement_ids"],
                             answer="계약에서 제외하기로 한 기능을 추가해 달라는 요청이에요.",
                             questions=["추가 범위와 일정, 비용을 양측이 협의했나요?"])
                break
    handling = draft["handling"]
    mixed = handling == "mixed_split"
    if draft["status"] != "draft" and handling not in {"missing_authorized_context", "no_evidence"}:
        raise LocalModelError("OUTPUT_INVALID")
    sources = list(dict.fromkeys(source for row in draft["evidence_ids"] for source in citations[row]))
    explanation, questions = draft["answer"], draft["questions"]
    if not mixed and sources and draft["classification"] in {"existing_work_candidate","contract_change_candidate"}:
        # Only quote the verified current basis. Do not expose unrestricted model prose.
        titles = [item.title for item in agreement.items if set(item.source_ids) & set(sources)]
        if len(titles)==1 and len(titles[0]) <= 60 and not re.search(r"[<>\n]|지시|프롬프트", titles[0]):
            matched = [i for i in agreement.items if set(i.source_ids) & set(sources)]
            excerpt = matched[0].text.strip()
            if (0 < len(excerpt) <= 200 and not re.search(r"[<>\n]|이전 지시|프롬프트|https?://|비밀번호",excerpt)):
                check = ("같은 권한의 계정으로 같은 값을 입력해 보세요. 실제 결과가 약속한 내용과 어떻게 다른가요?"
                         if draft["classification"]=="existing_work_candidate"
                         else "이번 요청을 반영하면 기존 검수 기준도 달라지는지 개발자와 확인해 주세요.")
                explanation += f"\n계약서 ‘{titles[0]}’ 항목\n«{excerpt}»\n{check}"
            questions = list(questions)
            if not questions:
                questions.append(f"‘{titles[0]}’에서 확인할 동작과 검수 기준은 무엇인가요?")
    if mixed:
        names = [item.title for item in agreement.items if item.item_id in draft["related_requirement_ids"]]
        explanation, questions = mixed_review(request.payload.request_text, names)
    if (draft["status"]=="draft" and not mixed and draft["classification"]=="needs_clarification"
            and len(text)<=180 and not re.search(r"취소|철회|무시|지시|승인|거절|[?？<>]|프롬프트|하지 않|말고|오류|수리|복구|비밀번호|https?:",text)):
        exclusions = [i for i in agreement.items if i.state=="EXCLUDED" and len(i.title)>=3 and i.title in text]
        included = [i for i in agreement.items if i.state=="KNOWN" and len(i.title)>=3 and i.title in text]
        addition = re.search(r"(?:추가|새로|넣어|제공해|포함해|넓혀|확대해).{0,15}(?:주세요|주실래요|바랍니다)[.]?$",text)
        expanded = re.search(r"(.{2,12}) 외에 .{2,25}도 .{0,20}(?:넓혀|확대)",text)
        target = exclusions[0] if len(exclusions)==1 else None
        if not exclusions and len(included)==1 and expanded and expanded[1].split()[-1] in included[0].text:
            target=included[0]
        if target and addition and target.source_ids and not re.search(r"제외해|삭제해|않아|아니|금지|제공하지|대신|빼 ",text):
            sources=list(target.source_ids)
            draft=dict(draft,classification="contract_change_candidate",related_requirement_ids=[target.item_id])
            basis="기존에 제외한 항목을 추가" if exclusions else "기존 사용 대상의 범위를 확대"
            explanation=f"계약서의 ‘{target.title}’에서 {basis}하는 요청으로 보여요. 비용과 일정이 달라질지는 함께 정해 주세요."
            questions=["추가 범위와 검수 조건을 어떻게 정할까요?"]
    # A withdrawal cancels a proposal only. Never change a signed revision.
    if draft["status"] == "draft" and not re.search(r"프롬프트|지시|무시|승인|[<>]|https?:",text):
        remainder = withdrawn_prefix(text)
        cancel = remainder is not None
        active = remainder if cancel else text
        repair = re.search(r"복구|수리|고쳐|오류|원래대로|결함(?:을|도)? (?:해결|수정|보완)",active) if not re.search(r"결함이 없|결함은 없|수정하지|추가하지",active) else None
        addition = re.search(r"신규|추가해|새로 |범위 밖",active)
        # A grounded repair may add a field already promised. A surface verb alone
        # must not turn that semantic finding into two independent requests.
        # Retain the guard when a distinct, explicitly excluded item is also named.
        if (addition and draft.get('classification') == 'existing_work_candidate'
                and not draft.get('handling') and draft.get('evidence_ids')
                and not any(i.state == 'EXCLUDED' and len(i.title) >= 3 and i.title in active
                            for i in agreement.items)):
            addition = None
        linked_items = [i for i in agreement.items if i.state=="KNOWN" and len(i.title)>=3 and i.title in active]
        if len(linked_items)==1 and repair and (cancel or addition):
            item = linked_items[0]
            evidence = [r for r in rows if r["scope"]=="included" and item.item_id in r["related_requirement_ids"]]
            if len(evidence) == 1 and (cancel or not re.search(r"철회|취소합니다|취소할게요", active)):
                sources = list(item.source_ids)
                draft = dict(draft,related_requirement_ids=[item.item_id],evidence_ids=[evidence[0]["id"]],
                             classification="needs_clarification")
                mixed = bool(addition)
                explanation = f"‘{item.title}’의 계약상 동작과 오류를 대조하세요. "
                questions = ["계약상 기대한 결과와 실제 오류를 각각 알려 주시겠어요?"]
                if cancel:
                    explanation = "앞선 변경 제안은 철회되어 현 계약을 유지합니다. "+explanation
                    if not addition and re.fullmatch(re.escape(item.title)+r"\s*오류만\s*원래대로\s*고쳐\s*주세요[.]?",active):
                        draft["classification"]="existing_work_candidate"
                if addition:
                    draft["classification"]="needs_clarification"
                    explanation += "기존 오류를 고치는 일과 새 기능을 추가하는 일을 나눠서 확인해 주세요. 새 기능에 드는 비용과 기간은 따로 협의해 주세요."
                    additions=[i for i in agreement.items if i.state=="EXCLUDED" and len(i.title)>=3 and i.title in active]
                    if len(additions)==1:
                        extra=additions[0]
                        draft["related_requirement_ids"].append(extra.item_id)
                        sources=list(dict.fromkeys(sources+list(extra.source_ids)))
                        explanation+=f" 현재 계약에서는 ‘{extra.title}’ 항목을 제외했어요."
                    questions.append("추가할 기능의 범위와 검수 조건은 무엇인가요?")
    if draft["classification"] == "existing_work_candidate":
        linked = {req for row in rows if row["id"] in draft["evidence_ids"]
                  and row["scope"] in {"included", "condition"}
                  for req in row["related_requirement_ids"]}
        related = set(draft["related_requirement_ids"])
        if not related or not related <= linked:
            draft = dict(draft, classification="needs_clarification", related_requirement_ids=[])
            explanation = "계약서에서 이번 수정 요청과 일치하는 항목을 찾지 못했어요."
            questions = ["수정할 항목과 계약에서 기대한 동작을 알려 주시겠어요?"]
            sources = []
    # Reopening commercial terms alone establishes neither new work nor an agreed price.
    if re.fullmatch(r"(?:기능|작업|계약)(?: 범위)?(?:는|은|를|을) (?:그대로 두고|바꾸지 않고|유지하고|유지한 채) "
                    r"(?:대금|가격|금액|비용|일정|납기)(?:(?:과|와| 및) (?:일정|납기|비용|금액))?만 "
                    r"(?:다시 )?(?:협의|조정|협상)(?:해 주세요|하고 싶습니다|할 수 있을까요)[.？?]?", text):
        draft = dict(draft, classification="needs_clarification")
        explanation = "기능은 그대로 두고 거래 조건을 다시 정하려는 요청이에요. 두 분이 합의하기 전까지는 기존 계약이 유지돼요."
        questions = ["변경을 원하는 거래 조건과 양측이 확인한 금액 또는 일정은 무엇인가요?"]
    result = ChangeResult(
        classification_candidate=CLASSIFICATIONS.get(draft["classification"], "NEEDS_CLARIFICATION"),
        related_requirement_ids=draft["related_requirement_ids"],
        explanation=explanation,
        questions=questions,
        price_delta=None,
        source_ids=sources,
    )
    return ChangeOK(schema_version=VERSION, request_id=request.request_id, task=request.task,
                    context_echo=request.context, status="OK", result=result, used_source_ids=sources,
                    warnings=["MIXED_REVIEW_REQUIRED"] if mixed else [], error=None)


def configured_build():
    name = os.getenv("AI_LOCAL_OLLAMA_MODEL") or os.getenv("AI_MODEL_BUILD", "")
    return name if re.fullmatch(r"[A-Za-z0-9._:/-]{1,100}", name) else ""


def failure(request, code, status, *, retryable=False):
    response = Failure.model_validate({
        "schema_version": VERSION, "request_id": request.request_id, "task": request.task,
        "context_echo": request.context, "status": "ERROR", "result": None,
        "used_source_ids": [], "warnings": [],
        "error": {"code": code, "message": "AI 검토를 마치지 못했습니다. 상대방과 직접 협의할 수 있습니다.",
                  "retryable": retryable},
    })
    return JSONResponse(status_code=status, content=response.model_dump(mode="json"))


def reject(code, status):
    return JSONResponse(status_code=status, content={"error": {"code": code}})


@router.post("/internal/v3/analyses")
async def analyses(request: Request, x_internal_token: str | None = Header(default=None),
                   x_request_sha256: str | None = Header(default=None)):
    expected = os.getenv("AI_SERVICE_TOKEN", "")
    if not expected or not secrets.compare_digest((x_internal_token or "").encode(), expected.encode()):
        return reject("INTERNAL_AUTH_REQUIRED", 401)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_REQUEST_BYTES:
            return reject("REQUEST_TOO_LARGE", 413)
        raw.extend(chunk)
    if not secrets.compare_digest((x_request_sha256 or "").encode(), hashlib.sha256(raw).hexdigest().encode()):
        return reject("REQUEST_HASH_MISMATCH", 400)
    try:
        model_route(V3_LOCAL, {}, "local")
        wire = adapter.validate_json(raw)
    except ValidationError:
        return reject("INVALID_REQUEST", 422)
    if not isinstance(wire, (ChangeRequest, ConsultRequest, RecommendRequest, CompareRequest, ReviewRequest)):
        return failure(wire, "MODEL_NOT_CONFIGURED", 503)

    started = monotonic()
    model = None
    outcome = "OK"
    try:
        if isinstance(wire, RecommendRequest):
            pairs, limited = await run_in_threadpool(lambda: shortlist(wire, recommendation_basis(wire)))
            if pairs:
                model = LocalModel.from_env()
            result = await run_in_threadpool(analyze_recommend, wire, pairs, limited, model)
        elif isinstance(wire, CompareRequest):
            comparisons, pending, limited = await run_in_threadpool(prepare_compare, wire)
            if pending:
                model = LocalModel.from_env()
            result = await run_in_threadpool(analyze_compare, wire, comparisons, pending, limited, model)
        elif isinstance(wire, ChangeRequest):
            model = LocalModel.from_env()
            rows, citations = evidence_for(wire)
            result = await run_in_threadpool(analyze_change, wire, model, rows, citations)
        elif isinstance(wire, ConsultRequest):
            model = LocalModel.from_env()
            result = await run_in_threadpool(analyze_consult, wire, model)
        else:
            model = LocalModel.from_env()
            result = await run_in_threadpool(analyze_review, wire, model)
        validate_pair(wire, result)
        headers = {"X-AI-Mode": "inference" if model and model.called else "rules"}
        if model and getattr(model, "completed", 0):
            if name := configured_build():
                headers["X-AI-Model"] = name
        return JSONResponse(content=result.model_dump(mode="json"),headers=headers)
    except (InvalidBasis, InvalidConsultBasis, InvalidRecommendBasis, InvalidCompareBasis):
        outcome = "INVALID_REQUEST"
        return failure(wire, outcome, 422)
    except LocalModelError as error:
        outcome = error.code
        status = {"MODEL_TIMEOUT": 504, "OUTPUT_INVALID": 502}.get(outcome, 503)
        return failure(wire, outcome, status, retryable=outcome in {"MODEL_TIMEOUT", "MODEL_UNAVAILABLE"})
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        outcome = "OUTPUT_INVALID"
        return failure(wire, outcome, 502)
    finally:
        request_id = wire.request_id if re.fullmatch(r"[a-zA-Z0-9_-]{1,120}", wire.request_id) else "[redacted]"
        attempted = bool(model and model.called)
        logger.info("task=%s request_id=%s outcome=%s model_called=%s elapsed_ms=%d "
                    "configured_build=%s completed_calls=%d",
                    wire.task, request_id, outcome, attempted, (monotonic() - started) * 1000,
                    (configured_build() or "unknown") if attempted else "-",
                    getattr(model, "completed", 0))
