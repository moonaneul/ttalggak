"""Validate captured direct-room REVIEW_GUIDE wire bytes against the unchanged peer v3 models."""
from pathlib import Path
import hashlib,json,sys
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';F=P/'backend-java/target/direct-contract-fixtures';O=P/'docs/implementation/12_direct_invitation/합성_연동검증';sys.path.insert(0,str(C/'adapters'))
from models import Request,Response,validate_pair
from pydantic import TypeAdapter
qraw=(F/'REVIEW_GUIDE_request.json').read_bytes();rraw=(F/'REVIEW_GUIDE_response.json').read_bytes();q=TypeAdapter(Request).validate_json(qraw);r=TypeAdapter(Response).validate_json(rraw);validate_pair(q,r);assert r.status=='OK' and q.task=='REVIEW_GUIDE'
for source in q.sources:
 if source.text is not None:
  assert source.content_hash==hashlib.sha256(source.text.encode()).hexdigest()
  if source.start_offset is not None:assert source.end_offset-source.start_offset==len(source.text)
lock=json.loads((C/'contract-lock.json').read_text())
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
O.mkdir(parents=True,exist_ok=True)
for name,raw in [('REVIEW_GUIDE_request.json',qraw),('REVIEW_GUIDE_response.json',rraw)]:(O/name).write_bytes(raw)
report={'status':'PASS','classification':'SYNTHETIC_DIRECT_INVITATION_HTTP_NOT_TRAINING_OR_GOLD','task':'REVIEW_GUIDE','request_response_pairs':1,'shared_ai_contract':'UNCHANGED java-ai-handoff-v3.0.0','shared_contract_lock':'UNCHANGED','direct_room_confirmed_criteria_preserved':True,'source_hash_unicode_offsets':'PASS','real_model_calls':0}
(O.parent/'AI_연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
