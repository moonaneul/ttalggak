"""Shared v3 checks for recommendations/comparisons around immutable recruitment revisions."""
from pathlib import Path
import hashlib,json,sys
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';F=P/'backend-java/target/lifecycle-contract-fixtures';O=P/'docs/implementation/11_recruitment/합성_연동검증';sys.path.insert(0,str(C/'adapters'))
from models import Request,Response,validate_pair
from pydantic import TypeAdapter
pairs={}
for name in ['RECOMMEND_before','RECOMMEND_after','COMPARE_before','COMPARE_after','COMPARE_invalidated_by_posting']:
 q=TypeAdapter(Request).validate_json((F/(name+'_request.json')).read_bytes());r=TypeAdapter(Response).validate_json((F/(name+'_response.json')).read_bytes());validate_pair(q,r)
 assert r.status=='OK'
 for source in q.sources:
  if source.text is not None:
   assert source.content_hash==hashlib.sha256(source.text.encode()).hexdigest()
   if source.start_offset is not None:assert source.end_offset-source.start_offset==len(source.text)
 pairs[name]=(q,r)
a=pairs['RECOMMEND_before'][0];b=pairs['RECOMMEND_after'][0]
assert a.context.posting_revision_id!=b.context.posting_revision_id and a.context.scope_hash==b.context.scope_hash
before=pairs['COMPARE_before'][0];after=pairs['COMPARE_after'][0]
assert before.context.posting_revision_id!=after.context.posting_revision_id and before.context.application_revision_id!=after.context.application_revision_id
assert {a.item_id for a in after.payload.answers}=={i.item_id for i in after.payload.posting.items}
lock=json.loads((C/'contract-lock.json').read_text())
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
O.mkdir(parents=True,exist_ok=True)
for name in pairs:
 for side in ['request','response']:(O/(name+'_'+side+'.json')).write_bytes((F/(name+'_'+side+'.json')).read_bytes())
report={'status':'PASS','classification':'SYNTHETIC_HTTP_INTEGRATION_NOT_TRAINING_OR_GOLD','request_response_pairs':len(pairs),'shared_ai_contract':'UNCHANGED v3.0.0','shared_contract_lock':'UNCHANGED','reopened_same_content_new_posting_context':True,'new_application_revision_uses_latest_posting_context':True,'source_hash_unicode_offsets':'PASS','real_model_calls':0}
(O/'설명.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');(O.parent/'AI_연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
