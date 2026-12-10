"""Shared v3 contract. No model calls, database access, or business state changes."""
from __future__ import annotations
from enum import Enum
from typing import Annotated, Literal, Union
import hashlib
from pydantic import BaseModel,ConfigDict,Field,model_validator
VERSION='java-ai-handoff-v3.0.0'
ID=Annotated[str,Field(min_length=1,max_length=120)]
SHA=Annotated[str,Field(pattern=r'^[a-f0-9]{64}$')]
Money=Annotated[int,Field(ge=0,le=999999999999999)]
class Strict(BaseModel):model_config=ConfigDict(extra='forbid',strict=True)
class Context(Strict):
 draft_id:ID|None
 draft_version:Annotated[int,Field(ge=0)]|None
 posting_revision_id:ID|None
 application_revision_id:ID|None
 workspace_id:ID|None
 agreement_revision_id:ID|None
 work_request_id:ID|None
 delivery_id:ID|None
 state_epoch:Annotated[int,Field(ge=0)]|None
 evidence_epoch:Annotated[int,Field(ge=0)]|None
 scope_hash:SHA
class Source(Strict):
 source_id:ID
 kind:Literal['DRAFT','POSTING','APPLICATION','PROFILE','AGREEMENT','CRITERION','DELIVERY','EVIDENCE']
 role:Literal['CURRENT_CONFIRMED','CANDIDATE_UNCONFIRMED','HISTORICAL_REFERENCE','ADVISORY_ONLY']
 version:Annotated[int,Field(ge=0)]
 content_hash:SHA
 text:Annotated[str,Field(max_length=4000)]|None
 document_id:ID|None
 start_offset:Annotated[int,Field(ge=0)]|None
 end_offset:Annotated[int,Field(ge=0)]|None
 @model_validator(mode='after')
 def chunk(self):
  if self.kind=='EVIDENCE':
   if self.text is None or self.document_id is None or self.start_offset is None or self.end_offset is None:raise ValueError('Evidence text, document, offsets required')
   if self.end_offset-self.start_offset!=len(self.text):raise ValueError('Offsets are Unicode code points')
   if hashlib.sha256(self.text.encode()).hexdigest()!=self.content_hash:raise ValueError('Evidence hash mismatch')
  return self
class Item(Strict):
 item_id:ID
 item_key:ID
 kind:Literal['FEATURE','CONDITION']
 title:Annotated[str,Field(min_length=1,max_length=160)]
 text:Annotated[str,Field(max_length=2000)]
 state:Literal['KNOWN','UNDECIDED','EXCLUDED']
 source_ids:list[ID]
class Criterion(Strict):
 criterion_id:ID
 requirement_id:ID
 expected_result:Annotated[str,Field(min_length=1,max_length=2000)]
 source_ids:list[ID]
class Scope(Strict):
 revision_id:ID
 snapshot_hash:SHA
 items:Annotated[list[Item],Field(max_length=100)]
class Agreement(Scope):
 total_amount_won:Money
 criteria:Annotated[list[Criterion],Field(max_length=150)]
class Answer(Strict):
 item_id:ID
 state:Literal['INCLUDED','EXCLUDED','DISCUSS','UNANSWERED']
 text:Annotated[str,Field(max_length=2000)]|None
class Experience(Strict):
 experience_id:ID
 title:str
 implemented_features:Annotated[list[str],Field(max_length=30)]
 source_id:ID
class Candidate(Strict):
 member_id:ID
 profile_revision:int
 skills:list[str]
 experiences:list[Experience]
class Correction(Strict):
 criterion_id:ID
 observed_problem:str
 corrected_work:str
 evidence_source_ids:list[ID]
class Delivery(Strict):
 delivery_id:ID
 previous_delivery_id:ID|None
 evidence_epoch:Annotated[int,Field(ge=0)]
 corrections:list[Correction]
class QuestionAnswer(Strict):
 question_id:ID
 answer_text:Annotated[str,Field(max_length=2000)]
class ConsultPayload(Strict):
 brief:Annotated[str,Field(min_length=1,max_length=4000)]
 known_items:list[Item]
 answers:list[QuestionAnswer]
class RecommendPayload(Strict):
 posting:Scope
 candidates:Annotated[list[Candidate],Field(max_length=50)]
class ComparePayload(Strict):
 posting:Scope
 application_revision_id:ID
 answers:list[Answer]
class ChangePayload(Strict):
 agreement:Agreement
 request_text:Annotated[str,Field(min_length=1,max_length=4000)]
class ReviewPayload(Strict):
 agreement:Agreement
 delivery:Delivery
class Restrictions(Strict):
 read_only:Literal[True]
 allowlisted_sources_only:Literal[True]
 external_fetch_allowed:Literal[False]
class RequestBase(Strict):
 schema_version:Literal['java-ai-handoff-v3.0.0']
 request_id:ID
 context:Context
 sources:Annotated[list[Source],Field(max_length=100)]
 restrictions:Restrictions
 @model_validator(mode='after')
 def context_matches(self):
  c=self.context;p=self.payload
  if len({s.source_id for s in self.sources})!=len(self.sources):raise ValueError('Duplicate source IDs')
  if self.task=='CONSULT' and (c.draft_id is None or c.draft_version is None):raise ValueError('Draft context required')
  if self.task in ['RECOMMEND','COMPARE'] and c.posting_revision_id!=p.posting.revision_id:raise ValueError('Posting context mismatch')
  if self.task=='COMPARE' and c.application_revision_id!=p.application_revision_id:raise ValueError('Application context mismatch')
  if self.task in ['CHANGE','REVIEW_GUIDE']:
   if c.workspace_id is None or c.state_epoch is None or c.agreement_revision_id!=p.agreement.revision_id:raise ValueError('Agreement context mismatch')
  if self.task=='CHANGE' and c.work_request_id is None:raise ValueError('Work request context required')
  if self.task=='REVIEW_GUIDE' and (c.delivery_id!=p.delivery.delivery_id or c.evidence_epoch!=p.delivery.evidence_epoch):raise ValueError('Delivery evidence context mismatch')
  def refs(v):
   if isinstance(v,dict):
    for k,x in v.items():
     if k in ['source_ids','evidence_source_ids'] and not set(x)<={s.source_id for s in self.sources}:raise ValueError('Unlisted input source')
     if k=='source_id' and x not in {s.source_id for s in self.sources}:raise ValueError('Unlisted profile source')
     refs(x)
   elif isinstance(v,list):
    for x in v:refs(x)
  refs(p.model_dump())
  if self.task in ['RECOMMEND','COMPARE']:
   ids=[i.item_id for i in p.posting.items]
   if len(ids)!=len(set(ids)):raise ValueError('Duplicate posting item')
  if self.task=='COMPARE':
   ids=[a.item_id for a in p.answers]
   if len(ids)!=len(set(ids)) or not set(ids)<={i.item_id for i in p.posting.items}:raise ValueError('Invalid answer item')
  if self.task in ['CHANGE','REVIEW_GUIDE']:
   ids=[c.criterion_id for c in p.agreement.criteria]
   if len(ids)!=len(set(ids)):raise ValueError('Duplicate criterion')
   if any(c.requirement_id not in {i.item_id for i in p.agreement.items} for c in p.agreement.criteria):raise ValueError('Unknown criterion requirement')
  return self
class ConsultRequest(RequestBase):task:Literal['CONSULT'];payload:ConsultPayload
class RecommendRequest(RequestBase):task:Literal['RECOMMEND'];payload:RecommendPayload
class CompareRequest(RequestBase):task:Literal['COMPARE'];payload:ComparePayload
class ChangeRequest(RequestBase):task:Literal['CHANGE'];payload:ChangePayload
class ReviewRequest(RequestBase):task:Literal['REVIEW_GUIDE'];payload:ReviewPayload
Request=Annotated[Union[ConsultRequest,RecommendRequest,CompareRequest,ChangeRequest,ReviewRequest],Field(discriminator='task')]
class Question(Strict):
 question_id:ID
 related_item_ids:list[ID]
 question:str
 reason:str
class ConsultResult(Strict):
 suggested_items:list[Item]
 excluded_item_keys:list[ID]
 questions:list[Question]
 unresolved_topics:list[str]
class Match(Strict):
 member_id:ID
 matched_item_ids:list[ID]
 unverified_item_ids:list[ID]
 reasons:list[str]
 source_ids:list[ID]
class RecommendResult(Strict):
 outcome:Literal['CANDIDATES','NO_CANDIDATES']
 candidates:Annotated[list[Match],Field(max_length=5)]
 @model_validator(mode='after')
 def outcome_matches(self):
  if (self.outcome=='NO_CANDIDATES')!= (len(self.candidates)==0):raise ValueError('Outcome mismatch')
  return self
class Finding(Strict):
 item_id:ID
 status:Literal['INCLUDED','EXCLUDED','NEEDS_CONFIRMATION','CONFLICT']
 explanation:str
 question:str|None
 source_ids:list[ID]
class CompareResult(Strict):findings:list[Finding]
class ChangeResult(Strict):
 classification_candidate:Literal['IN_SCOPE_CORRECTION_CANDIDATE','CONTRACT_CHANGE_CANDIDATE','NEEDS_CLARIFICATION']
 related_requirement_ids:list[ID]
 explanation:str
 questions:list[str]
 price_delta:Literal[None]
 source_ids:list[ID]
class Guide(Strict):
 criterion_id:ID
 requirement_id:ID
 steps:Annotated[list[str],Field(min_length=1,max_length=12)]
 expected_result:str
 source_ids:list[ID]
class ReviewResult(Strict):
 guide_items:list[Guide]
 missing_environment:list[str]
 execution_status:Literal['NOT_EXECUTED']
 overall_acceptance:Literal['NOT_DECIDED']
class Error(Strict):
 code:Literal['INVALID_REQUEST','INTERNAL_AUTH_REQUIRED','MODEL_NOT_CONFIGURED','MODEL_TIMEOUT','MODEL_UNAVAILABLE','OUTPUT_INVALID','UNSUPPORTED_VERSION']
 message:str
 retryable:bool
class ResponseBase(Strict):
 schema_version:Literal['java-ai-handoff-v3.0.0']
 request_id:ID
 context_echo:Context
 used_source_ids:list[ID]
 warnings:list[str]
class ConsultOK(ResponseBase):task:Literal['CONSULT'];status:Literal['OK'];result:ConsultResult;error:Literal[None]
class RecommendOK(ResponseBase):task:Literal['RECOMMEND'];status:Literal['OK'];result:RecommendResult;error:Literal[None]
class CompareOK(ResponseBase):task:Literal['COMPARE'];status:Literal['OK'];result:CompareResult;error:Literal[None]
class ChangeOK(ResponseBase):task:Literal['CHANGE'];status:Literal['OK'];result:ChangeResult;error:Literal[None]
class ReviewOK(ResponseBase):task:Literal['REVIEW_GUIDE'];status:Literal['OK'];result:ReviewResult;error:Literal[None]
class Failure(ResponseBase):task:Literal['CONSULT','RECOMMEND','COMPARE','CHANGE','REVIEW_GUIDE'];status:Literal['ERROR'];result:Literal[None];error:Error
Response=Union[ConsultOK,RecommendOK,CompareOK,ChangeOK,ReviewOK,Failure]
def validate_pair(request,response):
 """Checks transport pairing and semantic IDs. Java additionally checks current permissions/DB epoch."""
 if (response.request_id,response.task,response.context_echo)!=(request.request_id,request.task,request.context):raise ValueError('Response context is stale or mismatched')
 allowed={s.source_id:s for s in request.sources}
 if not set(response.used_source_ids)<=set(allowed):raise ValueError('Unlisted response source')
 if response.status=='ERROR':return
 result=response.result
 def walk(v):
  if isinstance(v,dict):
   for k,x in v.items():
    if k in ['source_ids','evidence_source_ids'] and not set(x)<=set(response.used_source_ids):raise ValueError('Item cites unreported source')
    walk(x)
  elif isinstance(v,list):
   for x in v:walk(x)
 walk(result.model_dump())
 if request.task=='RECOMMEND':
  ids={c.member_id for c in request.payload.candidates};items={i.item_id for i in request.payload.posting.items if i.state!='EXCLUDED'}
  if len({c.member_id for c in result.candidates})!=len(result.candidates):raise ValueError('Duplicate candidates')
  for c in result.candidates:
   if c.member_id not in ids or not set(c.matched_item_ids+c.unverified_item_ids)<=items:raise ValueError('Invented candidate/item')
 if request.task=='COMPARE':
  items={i.item_id for i in request.payload.posting.items};answers={a.item_id:a for a in request.payload.answers}
  if {x.item_id for x in result.findings}!=items or len(result.findings)!=len(items):raise ValueError('Missing or invented comparison item')
  for f in result.findings:
   if (f.item_id not in answers or answers[f.item_id].state=='UNANSWERED') and f.status=='INCLUDED':raise ValueError('Unanswered condition cannot be included')
 if request.task=='CHANGE' and not set(result.related_requirement_ids)<={i.item_id for i in request.payload.agreement.items}:raise ValueError('Invented requirement')
 if request.task=='REVIEW_GUIDE':
  criteria={c.criterion_id:c for c in request.payload.agreement.criteria}
  if set(criteria)!={g.criterion_id for g in result.guide_items} or len(criteria)!=len(result.guide_items):raise ValueError('Missing/duplicate criterion')
  for g in result.guide_items:
   c=criteria[g.criterion_id]
   if not set(c.source_ids)<=set(g.source_ids):raise ValueError('Missing final criterion source')
   if g.requirement_id!=c.requirement_id or g.expected_result!=c.expected_result:raise ValueError('AI changed the agreed acceptance criterion')
