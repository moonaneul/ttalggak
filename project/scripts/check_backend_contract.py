"""Verify one project's five AI tasks through its immutable final completion snapshot."""
from pathlib import Path
import json,hashlib,sys
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';O=P/('docs/implementation/14_dashboard/public' if '--dashboard' in sys.argv else 'docs/implementation/10_integration');F=O/'합성_연동검증';sys.path.insert(0,str(C/'adapters'))
from models import Request,Response,validate_pair
from pydantic import TypeAdapter
load=lambda p:json.loads(p.read_text());canonical=lambda x:hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
flow=load(O/'전체흐름_검증.json');assert flow['status']=='PASS';pairs=[];by_task={}
for e in flow['ai_exchanges']:
 q=TypeAdapter(Request).validate_json((F/(e['stem']+'_request.json')).read_bytes());r=TypeAdapter(Response).validate_json((F/(e['stem']+'_response.json')).read_bytes());validate_pair(q,r)
 assert r.status=='OK' and q.request_id==e['request_id']
 for src in q.sources:assert src.content_hash==hashlib.sha256(src.text.encode()).hexdigest() and src.end_offset-src.start_offset==len(src.text)
 by_task.setdefault(q.task,[]).append((q.model_dump(mode='json'),r.model_dump(mode='json')));pairs.append(e['stem'])
assert set(by_task)=={'CONSULT','RECOMMEND','COMPARE','CHANGE','REVIEW_GUIDE'}
consult=by_task['CONSULT'][-1];assert any('30분' in a['answer_text'] for a in consult[0]['payload']['answers'])
selected=consult[1]['result']['suggested_items'][0]
recommend=by_task['RECOMMEND'][0][0];compare=by_task['COMPARE'][0][0];posting=recommend['payload']['posting'];assert recommend['context']['posting_revision_id']==compare['context']['posting_revision_id']
item=next(i for i in posting['items'] if i['title']==selected['title']);assert item['text']==selected['text'] and any(a['item_id']==item['item_id'] and a['text']==selected['text'] for a in compare['payload']['answers'])
done=load(F/'completion.json');s=done['summary'];assert canonical(s)==done['snapshotHash'];final=s['finalAgreement'];finance=s['settlement'];assert canonical(final['contract'])==final['snapshotHash']
for c in s['contracts']:
 assert canonical(c['contract'])==c['snapshotHash'] and len(c['decisions'])==2 and {d['action'] for d in c['decisions']}=={'SUBMIT','ACCEPT'} and all(d['snapshotHash']==c['snapshotHash'] for d in c['decisions'])
change=by_task['CHANGE'][0][0];assert change['context']['agreement_revision_id']==s['contracts'][0]['revisionId'] and change['context']['scope_hash']==s['contracts'][0]['snapshotHash']
for q,r in by_task['REVIEW_GUIDE']:
 assert q['context']['agreement_revision_id']==final['revisionId'] and q['context']['scope_hash']==final['snapshotHash'] and q['payload']['agreement']['total_amount_won']==final['contract']['amountWon']
 assert r['result']['execution_status']=='NOT_EXECUTED' and r['result']['overall_acceptance']=='NOT_DECIDED'
last=by_task['REVIEW_GUIDE'][-1][0];assert last['context']['delivery_id']==s['finalDeliveryId']==finance['deliveryId'] and last['payload']['delivery']['corrections']
assert finance['revisionId']==final['revisionId'] and finance['inspectionId']==s['acceptedInspectionId'] and finance['receivedTotalWon']==finance['agreedTotalWon']==final['contract']['amountWon']==3257000
assert finance['unresolvedDisputes']==finance['pendingTotalWon']==finance['remainingWon']==0
assert len(finance['payments'])==2 and finance['payments'][0]['status']=='DISPUTED' and finance['payments'][1]['status']=='CONFIRMED' and finance['payments'][1]['supersedesRecordId']==finance['payments'][0]['paymentRecordId']
assert s['automaticCorrectionFeeWon']==0 and len(s['inspections'])==2 and len(s['contracts'])==3
assert all(i['revisionId']==final['revisionId'] for i in s['inspections'])
lock=load(C/'contract-lock.json')
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
report={'status':'PASS','classification':'SYNTHETIC_NOT_TRAINING_OR_GOLD','request_response_pairs':len(pairs),'tasks':list(by_task),'all_five_tasks_share_one_project_lineage':True,'consultation_answer_selected_item_to_posting_application':'PASS','current_agreement_to_change_guide_settlement_completion':'PASS','contract_observation_and_payment_history_hash':'PASS','developer_reconfirmation_not_double_counted':'PASS','completion_shape_and_hash':'PASS','shared_ai_contract':'UNCHANGED v3.0.0','shared_contract_lock':'UNCHANGED','real_model_calls':0,'actual_bank_transfers':0}
(O/'AI_전체연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
