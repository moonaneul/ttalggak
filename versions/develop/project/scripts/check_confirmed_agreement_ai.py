"""Real Java DB confirmation fixture projected to the unchanged peer v3 Agreement model; synthetic only."""
from pathlib import Path
import json,hashlib,sys
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';F=P/'backend-java/target/agreement-contract-fixtures';sys.path.insert(0,str(C/'adapters'))
from models import Agreement,Source
from pydantic import TypeAdapter
confirmed=json.loads((F/'confirmed-agreement.json').read_text());basis=json.loads((F/'confirmed-ai-basis.json').read_text())
a=TypeAdapter(Agreement).validate_python(basis['agreement']);sources=TypeAdapter(list[Source]).validate_python(basis['sources'])
assert a.revision_id==confirmed['revisionId'] and a.snapshot_hash==confirmed['snapshotHash']
assert a.total_amount_won==confirmed['contract']['amountWon']==3010000
assert confirmed['contract']['durationDays']==23
canonical=json.dumps(confirmed['contract'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode();assert hashlib.sha256(canonical).hexdigest()==confirmed['snapshotHash']
receipts=confirmed['decisions'];assert len(receipts)==2 and {r['action'] for r in receipts}=={'SUBMIT','ACCEPT'} and len({r['actorId'] for r in receipts})==2 and all(r['snapshotHash']==a.snapshot_hash for r in receipts)
source_ids={s.source_id for s in sources};item_ids={i.item_id for i in a.items};assert all(set(i.source_ids)<=source_ids for i in a.items);assert all(set(c.source_ids)<=source_ids and c.requirement_id in item_ids for c in a.criteria)
for s in sources:
 assert s.role=='CURRENT_CONFIRMED' and s.version==confirmed['versionNo']
 assert s.content_hash==hashlib.sha256(s.text.encode()).hexdigest() and s.end_offset-s.start_offset==len(s.text)
assert len(sources)<=100
lock=json.loads((C/'contract-lock.json').read_text())
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
out=P/'docs/implementation/06_agreement/합성_연동검증';out.mkdir(parents=True,exist_ok=True)
for name in ['confirmed-agreement.json','confirmed-ai-basis.json']:(out/name).write_bytes((F/name).read_bytes())
r={'status':'PASS','classification':'SYNTHETIC_DB_INTEGRATION_TEST','is_training_or_gold':False,'contract_version':'java-ai-handoff-v3.0.0','shared_contract_lock':'UNCHANGED','confirmed_full_snapshot_sha256':'PASS','two_distinct_actors_same_snapshot_hash':True,'amount_and_duration_from_latest_selected_terms':True,'pydantic_confirmed_agreement_and_sources':'PASS','criterion_requirement_origin_links':'PASS','source_hash_and_unicode_offsets':'PASS','new_model_calls':0}
(out/'설명.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');(out.parent/'AI_확정계약_연동검증.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps(r,ensure_ascii=False))
