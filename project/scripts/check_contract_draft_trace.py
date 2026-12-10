"""Check selected contract facts and origins; unchanged shared AI v3; synthetic only."""
from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';F=P/'backend-java/target/contract-draft-fixtures/selected-draft.json'
d=json.loads(F.read_text());assert d['status']=='DRAFT' and d['basisCurrent']
assert d['postingRevisionId']==d['terms']['postingRevisionId'] and d['applicationRevisionId']==d['terms']['applicationRevisionId']
assert d['applicationVersion']==d['terms']['applicationVersion']
assert d['totalAmountWon']==d['baseAmountWon']+sum(i['additionalAmountWon'] for i in d['items'])
assert d['durationDays']==d['baseDurationDays']+sum(i['additionalDays'] for i in d['items'])
assert len({i['postingItemId'] for i in d['items']})==len(d['items'])
selected=[i for i in d['items'] if i['replyId'] is not None];assert len(selected)==1
assert selected[0]['originalAnswerState']=='UNANSWERED' and selected[0]['scopeType']=='INCLUDED' and selected[0]['threadId']
assert d['terms']['basisFormat']=='proposal-contract-draft-v1' and len(d['snapshotHash'])==64
lock=json.loads((C/'contract-lock.json').read_text())
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
out=P/'docs/implementation/05_contract_draft/합성_출처검증';out.mkdir(parents=True,exist_ok=True);(out/F.name).write_bytes(F.read_bytes())
r={'status':'PASS','classification':'SYNTHETIC_INTEGRATION_TEST','is_training_or_gold':False,'shared_contract_lock':'UNCHANGED','contract_version':'java-ai-handoff-v3.0.0','posting_application_version_trace':True,'selected_reply_and_posting_item_origins_preserved':True,'total_is_base_plus_unique_selected_deltas':True,'duration_is_base_plus_unique_selected_deltas':True,'original_unanswered_not_overwritten':True,'draft_not_current_confirmed_agreement':True,'new_ai_model_calls':0}
(out/'설명.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');(out.parent/'AI_출처연동검증.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps(r,ensure_ascii=False))
