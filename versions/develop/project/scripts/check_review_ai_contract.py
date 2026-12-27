"""Validate Java persisted COMPARE wire with peer's unchanged Pydantic v3 contract."""
from pathlib import Path
import json,hashlib,sys
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';F=P/'backend-java/target/review-contract-fixtures';sys.path.insert(0,str(C/'adapters'))
from pydantic import TypeAdapter
from models import Request,Response,validate_pair
out=P/'docs/implementation/05_review/합성_연동검증';out.mkdir(parents=True,exist_ok=True);pairs=[]
for stem in ['COMPARE','COMPARE_clarified']:
 q=TypeAdapter(Request).validate_json((F/(stem+'_request.json')).read_bytes());r=TypeAdapter(Response).validate_json((F/(stem+'_response.json')).read_bytes());validate_pair(q,r)
 assert q.task=='COMPARE' and r.status=='OK'
 for source in q.sources:
  assert source.content_hash==hashlib.sha256(source.text.encode()).hexdigest()
  assert source.end_offset-source.start_offset==len(source.text)
 raw=json.loads((F/(stem+'_request.json')).read_text());assert raw['payload']['answers'][1]['state']=='UNANSWERED';assert raw['payload']['answers'][1]['text'] is None
 assert raw['context']['application_revision_id']==raw['payload']['application_revision_id']
 assert 'profileSnapshot' not in json.dumps(raw)
 pairs.append(raw)
 for suffix in ['_request.json','_response.json']:(out/(stem+suffix)).write_bytes((F/(stem+suffix)).read_bytes())
assert any(s['role']=='ADVISORY_ONLY' for s in pairs[1]['sources'])
assert pairs[0]['context']['scope_hash']!=pairs[1]['context']['scope_hash']
lock=json.loads((C/'contract-lock.json').read_text())
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
report={'status':'PASS','version':pairs[0]['schema_version'],'persisted_compare_request_response_pairs':2,'missing_answers_stay_unanswered':True,'clarifications_advisory_only':True,'scope_hash_tracks_review_basis':True,'private_profile_excluded':True,'source_sha256_and_unicode_offsets':'PASS','shared_contract_lock':'UNCHANGED','classification':'SYNTHETIC_INTEGRATION_TEST','is_training_or_gold':False,'real_ai_calls':0}
(out/'설명.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');(out.parent/'AI_제안검토_연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
