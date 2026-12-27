"""Trace immutable completion/financial proofs and preserve the shared AI v3 contract."""
from pathlib import Path
import json,hashlib,sys
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';F=P/'backend-java/target/settlement-contract-fixtures'
load=lambda p:json.loads(p.read_text());sha=lambda x:hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
done=load(F/'completion.json');confirmed=load(F/'confirmed-agreement.json');summary=done['summary'];a=summary['finalAgreement'];s=summary['settlement']
assert sha(summary)==done['snapshotHash'] and sha(a['contract'])==a['snapshotHash']==confirmed['snapshotHash']
assert a['revisionId']==s['revisionId'] and s['inspectionId']==summary['acceptedInspectionId'] and s['deliveryId']==summary['finalDeliveryId']
assert a['contract']['amountWon']==s['agreedTotalWon']==s['receivedTotalWon']==3210000 and s['pendingTotalWon']==s['remainingWon']==s['unresolvedDisputes']==0
assert summary['phase']=='CLOSED_NORMAL' and summary['automaticCorrectionFeeWon']==0 and summary['aiContractVersion']=='java-ai-handoff-v3.0.0'
assert len(summary['contracts'])==2 and len(summary['deliveries'])==len(summary['inspections'])==2
for revision in summary['contracts']:
 assert sha(revision['contract'])==revision['snapshotHash']
 assert {x['action'] for x in revision['decisions']}=={'SUBMIT','ACCEPT'} and len({x['actorId'] for x in revision['decisions']})==2 and all(x['snapshotHash']==revision['snapshotHash'] for x in revision['decisions'])
assert any(i['status']=='CHANGES_REQUESTED' for i in summary['inspections']) and any(i['status']=='ACCEPTED' for i in summary['inspections'])
assert any(r['kind']=='CORRECTION' and r['status']=='DONE' for r in summary['requests'])
assert any(o['result']=='FAIL' for o in summary['observations'])
assert s['receivedTotalWon']==sum(p['amountWon'] for p in s['payments'] if p['status']=='CONFIRMED')
assert all(p['agreementHash']==a['snapshotHash'] and p['receiptDecision']=='CONFIRM' and p['receiptActorId']==a['contract']['parties']['developerId'] for p in s['payments'])
# Shared sources remain unchanged. Existing persisted guide exchanges still validate with peer models.
sys.path.insert(0,str(C/'adapters'));from models import Request,Response,validate_pair
from pydantic import TypeAdapter
for name in ['REVIEW_GUIDE','REVIEW_GUIDE_redelivery']:
 folder=P/'docs/implementation/08_delivery/합성_연동검증';q=TypeAdapter(Request).validate_json((folder/(name+'_request.json')).read_bytes());r=TypeAdapter(Response).validate_json((folder/(name+'_response.json')).read_bytes());validate_pair(q,r)
lock=load(C/'contract-lock.json')
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
out=P/'docs/implementation/09_settlement/합성_연동검증';out.mkdir(parents=True,exist_ok=True)
for name in ['completion.json','confirmed-agreement.json']:(out/name).write_bytes((F/name).read_bytes())
report={'status':'PASS','classification':'SYNTHETIC_DB_INTEGRATION_TEST','is_training_or_gold':False,'shared_ai_contract':'UNCHANGED java-ai-handoff-v3.0.0','shared_contract_lock':'UNCHANGED','review_guide_request_response_pairs_validated':2,'completion_full_snapshot_hash':'PASS','contract_dual_consent_history':'PASS','same_final_agreement_delivery_inspection_basis':'PASS','contract_total_equals_developer_confirmed_receipts':True,'correction_and_reinspection_history_preserved':True,'automatic_correction_fee_won':0,'actual_bank_transfers':0,'real_model_calls':0}
(out/'설명.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');(out.parent/'완료_AI규격검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
