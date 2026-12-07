"""Check persisted synthetic Java request/result against the unchanged peer Python contract."""
from pathlib import Path
import json,hashlib,sys,copy
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';sys.path.insert(0,str(C/'adapters'))
from pydantic import TypeAdapter
from models import Request,Response,validate_pair
F=P/'backend-java/target/consultation-contract-fixtures';raw=(F/'request.json').read_bytes();response=(F/'response.json').read_bytes()
q=TypeAdapter(Request).validate_json(raw);r=TypeAdapter(Response).validate_json(response);validate_pair(q,r)
assert q.task=='CONSULT' and r.status=='OK'
for source in q.sources:
 assert source.content_hash==hashlib.sha256(source.text.encode()).hexdigest()
 assert source.end_offset-source.start_offset==len(source.text)
wrong=json.loads(response);wrong['context_echo']['draft_version']+=1
try:validate_pair(q,TypeAdapter(Response).validate_python(wrong))
except ValueError:pass
else:raise AssertionError('Stale context accepted')
answered_raw=(F/'answered_request.json').read_bytes();answered_response=(F/'answered_response.json').read_bytes()
aq=TypeAdapter(Request).validate_json(answered_raw);ar=TypeAdapter(Response).validate_json(answered_response);validate_pair(aq,ar)
assert aq.context.draft_version==2 and len(aq.payload.answers)==2
assert {a.question_id:a.answer_text for a in aq.payload.answers}=={'q-1':'30분 간격 😀','q-2':'예약금 없음'}
for source in aq.sources:
 assert source.content_hash==hashlib.sha256(source.text.encode()).hexdigest()
 assert source.end_offset-source.start_offset==len(source.text)
assert sum(s.source_id.startswith('answer-') for s in aq.sources)==2
lock=json.loads((C/'contract-lock.json').read_text())
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
out=P/'docs/implementation/03_consultation/합성_연동검증';out.mkdir(parents=True,exist_ok=True)
(out/'CONSULT_request.json').write_bytes(raw);(out/'CONSULT_response.json').write_bytes(response)
(out/'CONSULT_answered_request.json').write_bytes(answered_raw);(out/'CONSULT_answered_response.json').write_bytes(answered_response)
report={'status':'PASS','contract_version':q.schema_version,'persisted_java_request_response_pair':True,'validated_pairs':2,'saved_answers_and_question_sources_included':True,'source_hash_and_unicode_offsets':'PASS','stale_context_rejected':True,'shared_contract_lock':'UNCHANGED','classification':'SYNTHETIC_INTEGRATION_TEST','is_training_or_gold':False,'real_ai_calls':0}
(out/'설명.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');(out.parent/'AI_연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
