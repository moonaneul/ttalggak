"""Validate the actual published scope through the unchanged v3 peer model. Synthetic only."""
from pathlib import Path
import json,sys,hashlib
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';sys.path.insert(0,str(C/'adapters'))
from pydantic import TypeAdapter
from models import Request
basis=json.loads((P/'backend-java/target/posting-contract-fixtures/basis.json').read_text())
request={'schema_version':'java-ai-handoff-v3.0.0','request_id':'synthetic-published-scope','task':'RECOMMEND','context':basis['context'],'payload':{'posting':basis['posting'],'candidates':[]},'sources':basis['sources'],'restrictions':{'read_only':True,'allowlisted_sources_only':True,'external_fetch_allowed':False}}
q=TypeAdapter(Request).validate_python(request)
assert q.context.posting_revision_id==q.payload.posting.revision_id
assert q.context.scope_hash==q.payload.posting.snapshot_hash
assert [i.state for i in q.payload.posting.items]==['KNOWN','UNDECIDED','EXCLUDED']
assert len({i.item_id for i in q.payload.posting.items})==3
assert any('2300000' in s.text for s in q.sources) and any('2027-02-01' in s.text for s in q.sources)
for source in q.sources:
 assert source.kind=='POSTING' and source.role=='CANDIDATE_UNCONFIRMED'
 assert source.content_hash==hashlib.sha256(source.text.encode()).hexdigest()
 assert source.end_offset-source.start_offset==len(source.text)
lock=json.loads((C/'contract-lock.json').read_text())
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
out=P/'docs/implementation/04_posting/합성_연동검증';out.mkdir(parents=True,exist_ok=True)
(out/'RECOMMEND_공고범위.json').write_text(json.dumps(request,ensure_ascii=False,indent=2)+'\n')
report={'status':'PASS','version':q.schema_version,'public_posting_scope_validated':True,'states_preserved':['KNOWN','UNDECIDED','EXCLUDED'],'budget_and_deadline_sources_present':True,'shared_contract_lock':'UNCHANGED','classification':'SYNTHETIC_INTEGRATION_TEST','candidate_count':0,'real_ai_calls':0,'actual_recommendation_implemented':False,'is_training_or_gold':False}
(out/'설명.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');(out.parent/'AI_공고연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
