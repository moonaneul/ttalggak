"""Validate persisted review-guide exchanges against the unchanged shared v3 contract."""
from pathlib import Path
import json,hashlib,sys
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';F=P/'backend-java/target/delivery-contract-fixtures';sys.path.insert(0,str(C/'adapters'))
from models import Request,Response,validate_pair
from pydantic import TypeAdapter
out=P/'docs/implementation/08_delivery/합성_연동검증';out.mkdir(parents=True,exist_ok=True)
for stem in ['REVIEW_GUIDE','REVIEW_GUIDE_redelivery']:
 q=TypeAdapter(Request).validate_json((F/(stem+'_request.json')).read_bytes());r=TypeAdapter(Response).validate_json((F/(stem+'_response.json')).read_bytes());validate_pair(q,r)
 assert q.task=='REVIEW_GUIDE' and r.status=='OK' and r.result.execution_status=='NOT_EXECUTED' and r.result.overall_acceptance=='NOT_DECIDED'
 assert q.context.agreement_revision_id==q.payload.agreement.revision_id and q.context.delivery_id==q.payload.delivery.delivery_id and q.context.scope_hash==q.payload.agreement.snapshot_hash
 assert q.payload.agreement.total_amount_won==3210000
 criteria={c.criterion_id:c for c in q.payload.agreement.criteria};assert set(criteria)=={g.criterion_id for g in r.result.guide_items}
 for g in r.result.guide_items:
  c=criteria[g.criterion_id];assert g.expected_result==c.expected_result and g.requirement_id==c.requirement_id and set(c.source_ids)<=set(g.source_ids)
 for source in q.sources:assert source.content_hash==hashlib.sha256(source.text.encode()).hexdigest() and source.end_offset-source.start_offset==len(source.text)
 if stem.endswith('redelivery'):assert q.payload.delivery.previous_delivery_id and q.payload.delivery.corrections
 for side in ['request','response']:(out/(stem+'_'+side+'.json')).write_bytes((F/(stem+'_'+side+'.json')).read_bytes())
lock=json.loads((C/'contract-lock.json').read_text())
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
report={'status':'PASS','classification':'SYNTHETIC_DB_INTEGRATION_TEST','is_training_or_gold':False,'contract_version':'java-ai-handoff-v3.0.0','shared_contract_lock':'UNCHANGED','persisted_request_response_pairs':2,'latest_changed_contract_amount_won':3210000,'criterion_expected_result_and_sources_exact':True,'redelivery_correction_history_included':True,'source_sha256_unicode_offsets':'PASS','ai_execution':'NOT_EXECUTED','ai_acceptance':'NOT_DECIDED','real_model_calls':0}
(out/'설명.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');(out.parent/'AI_검수연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
