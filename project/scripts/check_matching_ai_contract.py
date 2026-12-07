"""Persisted recommendation wire + actual submission answer types; synthetic only."""
from pathlib import Path
import json,hashlib,sys
P=Path(__file__).resolve().parents[1];C=P/'contracts/v3';F=P/'backend-java/target/matching-contract-fixtures';sys.path.insert(0,str(C/'adapters'))
from pydantic import TypeAdapter
from models import Request,Response,Answer,validate_pair
q=TypeAdapter(Request).validate_json((F/'RECOMMEND_request.json').read_bytes());r=TypeAdapter(Response).validate_json((F/'RECOMMEND_response.json').read_bytes());validate_pair(q,r)
assert q.task=='RECOMMEND' and r.status=='OK' and len(r.result.candidates)==1
for source in q.sources:
 assert source.content_hash==hashlib.sha256(source.text.encode()).hexdigest()
 assert source.end_offset-source.start_offset==len(source.text)
app=json.loads((F/'application.json').read_text());answers=[{'item_id':x['itemId'],'state':x['state'],'text':x['text']} for x in app['answers']];TypeAdapter(list[Answer]).validate_python(answers)
assert answers[1]['state']=='UNANSWERED' and answers[1]['text'] is None
assert app['quoteAmountWon']==3000000 and app['route']=='DIRECT_APPLICATION'
lock=json.loads((C/'contract-lock.json').read_text())
for name,digest in lock['sha256'].items():assert hashlib.sha256((C/name).read_bytes()).hexdigest()==digest
out=P/'docs/implementation/04_matching/합성_연동검증';out.mkdir(parents=True,exist_ok=True)
for name in ['RECOMMEND_request.json','RECOMMEND_response.json','application.json']:(out/name).write_bytes((F/name).read_bytes())
(out/'AI_지원답변.json').write_text(json.dumps(answers,ensure_ascii=False,indent=2)+'\n')
report={'status':'PASS','version':q.schema_version,'persisted_recommendation_request_response_pair':True,'actual_submission_answers_v3_valid':True,'missing_answers_stay_unanswered':True,'source_sha256_and_unicode_offsets':'PASS','shared_contract_lock':'UNCHANGED','classification':'SYNTHETIC_INTEGRATION_TEST','is_training_or_gold':False,'real_ai_calls':0}
(out/'설명.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');(out.parent/'AI_매칭연동검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
