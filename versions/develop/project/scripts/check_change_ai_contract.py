"""Validate persisted CHANGE exchange and version-two confirmed agreement; synthetic only."""
from pathlib import Path
import json,hashlib,sys
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';F=P/'backend-java/target/change-contract-fixtures';sys.path.insert(0,str(C/'adapters'))
from models import Request,Response,Agreement,Source,validate_pair
from pydantic import TypeAdapter
q=TypeAdapter(Request).validate_json((F/'CHANGE_request.json').read_bytes());r=TypeAdapter(Response).validate_json((F/'CHANGE_response.json').read_bytes());validate_pair(q,r);assert q.task=='CHANGE' and r.status=='OK' and r.result.price_delta is None
assert q.context.scope_hash==q.payload.agreement.snapshot_hash and q.context.agreement_revision_id==q.payload.agreement.revision_id
for source in q.sources:
 assert source.content_hash==hashlib.sha256(source.text.encode()).hexdigest() and source.end_offset-source.start_offset==len(source.text)
changed=json.loads((F/'changed-agreement.json').read_text());basis=json.loads((F/'changed-ai-basis.json').read_text());agreement=TypeAdapter(Agreement).validate_python(basis['agreement']);sources=TypeAdapter(list[Source]).validate_python(basis['sources'])
assert changed['versionNo']==2 and agreement.total_amount_won==changed['contract']['amountWon']==3210000 and changed['contract']['durationDays']==26
assert agreement.snapshot_hash==changed['snapshotHash'] and agreement.revision_id==changed['revisionId']
assert hashlib.sha256(json.dumps(changed['contract'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()==changed['snapshotHash']
assert len(changed['decisions'])==2 and {x['action'] for x in changed['decisions']}=={'SUBMIT','ACCEPT'} and len({x['actorId'] for x in changed['decisions']})==2 and all(x['snapshotHash']==changed['snapshotHash'] for x in changed['decisions'])
assert all(x.role=='CURRENT_CONFIRMED' and x.version==2 for x in sources)
assert any(i['postingItemId'] is None for i in changed['contract']['items'])
lock=json.loads((C/'contract-lock.json').read_text())
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
latest=TypeAdapter(Request).validate_json((F/'CHANGE_latest_request.json').read_bytes());latest_response=TypeAdapter(Response).validate_json((F/'CHANGE_latest_response.json').read_bytes());validate_pair(latest,latest_response);assert latest.payload.agreement.total_amount_won==3210000 and latest.context.agreement_revision_id==latest.payload.agreement.revision_id
out=P/'docs/implementation/07_change/합성_연동검증';out.mkdir(parents=True,exist_ok=True)
for name in ['CHANGE_request.json','CHANGE_response.json','changed-agreement.json','changed-ai-basis.json','CHANGE_latest_request.json','CHANGE_latest_response.json']:(out/name).write_bytes((F/name).read_bytes())
report={'status':'PASS','classification':'SYNTHETIC_DB_INTEGRATION_TEST','is_training_or_gold':False,'contract_version':q.schema_version,'shared_contract_lock':'UNCHANGED','persisted_change_request_response_pairs':2,'latest_version_two_change_request_validated':True,'current_confirmed_agreement_context':'PASS','ai_price_delta_always_null':True,'source_sha256_unicode_offsets':'PASS','changed_contract_version':2,'same_full_contract_hash_dual_consent':True,'changed_agreement_v3_projection':'PASS','new_requirement_origins_preserved':True,'real_model_calls':0}
(out/'설명.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');(out.parent/'AI_변경연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
