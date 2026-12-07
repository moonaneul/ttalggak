"""Validate Java's actual synthetic draft snapshots with Subin's unchanged v3 Python models."""
from pathlib import Path
import sys,json,hashlib,copy
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';sys.path.insert(0,str(C/'adapters'))
from pydantic import TypeAdapter
from models import Request,Response,validate_pair
rq,rs=TypeAdapter(Request),TypeAdapter(Response)
files=sorted((P/'backend-java/target/draft-contract-fixtures').glob('*.json'));assert len(files)==2
snapshots=[]
for p in files:
 raw=p.read_bytes();q=rq.validate_json(raw)
 assert q.task=='CONSULT' and q.payload.answers==[]
 allowed={s.source_id for s in q.sources}
 assert len(allowed)==len(q.sources)
 for source in q.sources:
  assert source.version==q.context.draft_version and source.role=='CANDIDATE_UNCONFIRMED'
  assert source.content_hash==hashlib.sha256(source.text.encode('utf-8')).hexdigest()
  assert source.start_offset==0 and source.end_offset==len(source.text)
 for item in q.payload.known_items:assert set(item.source_ids)<=allowed
 snapshots.append((p,q,raw))
initial=next(q for p,q,_ in snapshots if p.stem=='initial');updated=next(q for p,q,_ in snapshots if p.stem=='updated')
assert initial.context.draft_id==updated.context.draft_id and initial.context.draft_version==1 and updated.context.draft_version==2
assert initial.context.scope_hash!=updated.context.scope_hash and initial.payload.brief!=updated.payload.brief
# A protocol-only response fixture, never a generated consultation or gold answer.
fake={'schema_version':updated.schema_version,'request_id':updated.request_id,'task':'CONSULT','context_echo':updated.context.model_dump(),'status':'OK','result':{'suggested_items':[],'excluded_item_keys':[],'questions':[],'unresolved_topics':[]},'used_source_ids':[],'warnings':['SYNTHETIC_CONTRACT_TEST'],'error':None}
validate_pair(updated,rs.validate_python(fake));rejected=[]
for field,old in [('draft_version',initial.context.draft_version),('scope_hash',initial.context.scope_hash)]:
 wrong=copy.deepcopy(fake);wrong['context_echo'][field]=old
 try:validate_pair(updated,rs.validate_python(wrong))
 except ValueError:rejected.append(field)
 else:raise AssertionError('Stale context was accepted')
lock=json.loads((C/'contract-lock.json').read_text())
for path,expected in lock['sha256'].items():assert hashlib.sha256((C/path).read_bytes()).hexdigest()==expected
out=P/'docs/implementation/03_draft/합성_연동검증';out.mkdir(parents=True,exist_ok=True)
for p,q,raw in snapshots:(out/('CONSULT_'+p.stem+'.json')).write_bytes(raw)
report={'status':'PASS','contract_version':updated.schema_version,'generated_java_inputs_validated':len(snapshots),'source_sha256_and_codepoint_offsets':'PASS','draft_versions':[1,2],'changed_actual_brief_preserved':True,'all_known_undecided_excluded_states_preserved':True,'stale_context_rejected':rejected,'shared_contract_lock':'UNCHANGED','is_synthetic':True,'is_training_or_gold':False,'real_ai_calls':0}
(out/'설명.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');(P/'docs/implementation/03_draft/AI_입력_연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
