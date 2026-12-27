"""Check the native direct-project lineage across AI wire bytes and immutable completion history."""
from pathlib import Path
import json,hashlib,sys
from datetime import datetime,timezone
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';O=P/'docs/implementation/13_direct_integration';F=O/'합성_연동검증';sys.path.insert(0,str(C/'adapters'))
from models import Request,Response,validate_pair
from pydantic import TypeAdapter
load=lambda p:json.loads(p.read_text());canonical=lambda x:hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
flow=load(O/'전체흐름_검증.json');assert flow['status']=='PASS' and flow['entry_route']=='DIRECT' and flow['no_manufactured_posting_or_application'];by_task={}
for e in flow['ai_exchanges']:
 q=TypeAdapter(Request).validate_json((F/(e['stem']+'_request.json')).read_bytes());r=TypeAdapter(Response).validate_json((F/(e['stem']+'_response.json')).read_bytes());validate_pair(q,r);assert r.status=='OK' and q.request_id==e['request_id']
 for src in q.sources:
  assert src.content_hash==hashlib.sha256(src.text.encode()).hexdigest() and src.end_offset-src.start_offset==len(src.text)
 by_task.setdefault(q.task,[]).append((q.model_dump(mode='json'),r.model_dump(mode='json')))
assert {k:len(v) for k,v in by_task.items()}=={'CONSULT':2,'CHANGE':1,'REVIEW_GUIDE':2}
invite=load(F/'direct_invitation.json');initial=load(F/'initial_confirmed_contract.json');snapshot=invite['draftSnapshot'];assert canonical(snapshot)==invite['snapshotHash']
selected=by_task['CONSULT'][-1][1]['result']['suggested_items'][0];origin=next(i for i in snapshot['items'] if i['title']==selected['title']);assert origin['text']==selected['text'] and '30분' in origin['text']
assert any(json.loads(i['detailsJson']).get('draftItemId')==origin['itemId'] and i['description']==origin['text'] for i in initial['contract']['items'])
done=load(F/'completion.json');s=done['summary'];assert canonical(s)==done['snapshotHash'];final=s['finalAgreement'];finance=s['settlement'];assert canonical(final['contract'])==final['snapshotHash']
for c in s['contracts']:
 assert canonical(c['contract'])==c['snapshotHash'] and len(c['decisions'])==2 and {d['action'] for d in c['decisions']}=={'SUBMIT','ACCEPT'} and all(d['snapshotHash']==c['snapshotHash'] for d in c['decisions'])
 assert c['contract']['terms']['invitationId']==invite['invitationId'] and c['contract']['terms']['invitationSnapshotHash']==invite['snapshotHash']
first=s['contracts'][0]
assert all(first[k]==initial[k] for k in ['contract','versionNo','revisionId','snapshotHash'])
def decision_key(d):
 instant=datetime.fromisoformat(d['createdAt'].replace('Z','+00:00'))
 if instant.tzinfo is None:instant=instant.replace(tzinfo=timezone.utc)
 return str(d['actorId']),d['action'],d['snapshotHash'],instant
assert sorted(map(decision_key,first['decisions']))==sorted(map(decision_key,initial['decisions']))
change=by_task['CHANGE'][0][0];assert change['context']['agreement_revision_id']==initial['revisionId'] and change['context']['scope_hash']==initial['snapshotHash']
for q,r in by_task['REVIEW_GUIDE']:
 assert q['context']['workspace_id']==invite['workspaceId'] and q['context']['posting_revision_id'] is None and q['context']['application_revision_id'] is None
 assert q['context']['agreement_revision_id']==final['revisionId'] and q['context']['scope_hash']==final['snapshotHash'] and q['payload']['agreement']['total_amount_won']==final['contract']['amountWon']
 assert r['result']['execution_status']=='NOT_EXECUTED' and r['result']['overall_acceptance']=='NOT_DECIDED'
 assert {c['criterion_id']:c['expected_result'] for c in q['payload']['agreement']['criteria']}=={c['criterion_id']:c['expected_result'] for c in r['result']['guide_items']}
last=by_task['REVIEW_GUIDE'][-1][0];assert last['context']['delivery_id']==s['finalDeliveryId']==finance['deliveryId'] and last['payload']['delivery']['corrections']
assert finance['revisionId']==final['revisionId'] and finance['inspectionId']==s['acceptedInspectionId'] and finance['receivedTotalWon']==finance['agreedTotalWon']==final['contract']['amountWon']==3257000
assert finance['unresolvedDisputes']==finance['pendingTotalWon']==finance['remainingWon']==0
assert len(finance['payments'])==2 and finance['payments'][0]['status']=='DISPUTED' and finance['payments'][1]['status']=='CONFIRMED' and finance['payments'][1]['supersedesRecordId']==finance['payments'][0]['paymentRecordId']
assert s['automaticCorrectionFeeWon']==0 and len(s['inspections'])==2 and len(s['contracts'])==3 and all(i['revisionId']==final['revisionId'] for i in s['inspections'])
assert any(r['kind']=='CHANGE' for r in s['requests']) and all(r['status']=='DONE' for r in s['requests'] if r['kind']=='CHANGE')
assert any(r['kind']=='CORRECTION' and r['status']=='DONE' for r in s['requests']) and {o['result'] for o in s['observations']}=={'PASS','FAIL'}
lock=load(C/'contract-lock.json')
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
report={'status':'PASS','classification':'SYNTHETIC_NOT_TRAINING_OR_GOLD','request_response_pairs':5,'tasks':list(by_task),'consultation_to_direct_invitation_contract':'PASS','immutable_invitation_snapshot_to_all_contract_versions':'PASS','latest_contract_to_change_guide_settlement_completion':'PASS','same_final_criteria_on_reinspection':'PASS','correction_automatic_fee_won':0,'same_final_amount_won':3257000,'payment_dispute_replacement_without_double_count':'PASS','completion_shape_and_hash':'PASS','shared_contract_lock':'UNCHANGED','shared_ai_contract':'UNCHANGED v3.0.0','real_model_calls':0,'actual_bank_transfers':0}
(O/'AI_전체연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
