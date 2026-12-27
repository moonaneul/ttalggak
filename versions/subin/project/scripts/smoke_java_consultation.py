"""Local consultation smoke. Only synthetic input; audit records are retained."""
from pathlib import Path
import json,sys,urllib.request,http.cookiejar,time,secrets,uuid
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1];m=LocalMySQL();db='ddalkkak_dev_v3';owner=None;draft_id=None;events=[];csrf=None
prefix='cs_'+uuid.uuid4().hex[:12];password=secrets.token_urlsafe(24)
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def call(method,path,body=None,key=None,version=None,write=False):
 headers={'Content-Type':'application/json'}
 if write:headers['X-CSRF-TOKEN']=csrf;headers['Idempotency-Key']=key or uuid.uuid4().hex
 if version:headers['If-Match']=version
 req=urllib.request.Request('http://127.0.0.1:8080/api/v1'+path,data=json.dumps(body,ensure_ascii=False).encode() if body is not None else None,headers=headers,method=method)
 with client.open(req,timeout=10) as response:
  data=json.load(response);events.append({'method':method,'path':path,'status':response.status});return data
legacy_names=m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(m.database)+' ORDER BY table_name').splitlines()
assert all(n.replace('_','').isalnum() for n in legacy_names)
legacy_counts={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in legacy_names}
try:
 for _ in range(50):
  try:assert call('GET','/health')['status']=='UP';break
  except Exception:time.sleep(.3)
 else:raise RuntimeError('Backend did not start')
 reg=call('GET','/registration-policy')['data'];csrf=call('GET','/csrf')['data']['token']
 owner=int(call('POST','/members',{'loginId':prefix,'nickname':prefix,'password':password,'termsVersion':reg['terms']['version'],'privacyVersion':reg['privacy']['version']},write=True)['data']['memberId'])
 call('POST','/sessions',{'loginId':prefix,'password':password},write=True);csrf=call('GET','/csrf')['data']['token']
 body={'title':'합성 실행확인 · AI 상담','brief':'합성 검증용 메뉴 소개 웹사이트 의뢰입니다.','items':[],'budgetMode':'NEGOTIABLE','budgetAmountWon':None,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None}
 draft=call('POST','/drafts',body,write=True)['data'];draft_id=int(draft['draftId'])
 policy=call('GET','/ai-consultation-policy')['data'];key=uuid.uuid4().hex
 request={'expectedVersion':draft['rowVersion'],'allowAiUse':True,'consentVersion':policy['version']}
 job=call('POST',f'/drafts/{draft_id}/consultations',request,key=key,write=True)['data'];run=int(job['aiRunId'])
 assert call('POST',f'/drafts/{draft_id}/consultations',request,key=key,write=True)['data']==job
 for _ in range(200):
  result=call('GET',f'/ai-runs/{run}')['data']
  if result['status'] in ['SUCCEEDED','FAILED','STALE']:break
  time.sleep(.2)
 else:raise AssertionError('Worker did not finish')
 assert result['status']=='FAILED' and result['error']['code'] in ['MODEL_UNAVAILABLE','MODEL_NOT_CONFIGURED','AI_SERVICE_NOT_CONFIGURED'] and result['result'] is None
 # A failed result cannot be answered or applied; neither route may mutate the draft.
 import urllib.error
 for path,body in [(f'/drafts/{draft_id}/consultation-answers',{'expectedDraftVersion':1,'aiRunId':str(run),'answers':[{'questionId':'q-1','answerText':'합성 답변'}]}),(f'/drafts/{draft_id}/consultation-results/apply',{'expectedDraftVersion':1,'aiRunId':str(run),'selectedItems':[{'itemId':'ai-proposed-item','audience':'CUSTOMER'}]})]:
  try:call('POST',path,body,write=True)
  except urllib.error.HTTPError as ex:
   error=json.load(ex);assert ex.code==409 and error['error']['code']=='AI_NOT_READY'
  else:raise AssertionError('Failed result was accepted')
 current=call('GET',f'/drafts/{draft_id}')['data'];assert current['rowVersion']==1 and current['consultationAnswers']==[]
 row=json.loads(m.must_sql("SELECT JSON_OBJECT('hash',request_hash,'key',request_object_key) FROM ai_request_snapshots WHERE ai_run_id="+str(run),database=db))
 import hashlib
 raw=(P/'storage/ai-requests'/row['key']).read_bytes();assert hashlib.sha256(raw).hexdigest()==row['hash']
 call('DELETE',f'/ai-runs/{run}/consent',write=True)
 call('DELETE',f'/drafts/{draft_id}',version='"1"',write=True)
 call('DELETE','/sessions/current',write=True)
 report={'status':'PASS','base_url':'http://127.0.0.1:8080','database':db,'http_events':events,'classification':'SYNTHETIC_RUNTIME_SMOKE','ai_status':result['status'],'ai_error':result['error']['code'],'request_snapshot_hash_verified':True,'failed_result_answer_and_apply_blocked':True,'phase':'03C','duplicate_start_saved_once':True,'actual_model_calls':0,'real_model_configured':False,'synthetic_member_id':owner,'synthetic_draft_id':draft_id,'synthetic_ai_run_id':run,'cleanup':'DRAFT_ARCHIVED_ACCOUNT_WITHDRAWN'}

finally:
 if owner is not None:
  assert int(m.must_sql('SELECT COUNT(*) FROM members WHERE id='+str(owner)+' AND login_id='+m.quote(prefix),database=db))==1
  # Retain append-only consent/idempotency histories; never bypass audit protections.
  m.must_sql("START TRANSACTION;UPDATE project_drafts SET archived_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE owner_id="+str(owner)+" AND archived_at IS NULL;UPDATE members SET status='WITHDRAWN',withdrawn_at=UTC_TIMESTAMP(6),auth_version=auth_version+1,nickname='SYNTH_"+str(owner)+"_상담확인' WHERE id="+str(owner)+";COMMIT;",database=db)
  assert m.must_sql('SELECT status FROM members WHERE id='+str(owner),database=db)=='WITHDRAWN'
after={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in legacy_names};assert after==legacy_counts
report.update(legacy_database_modified=False,legacy_table_count=len(legacy_names),legacy_row_counts_preserved=True)
(P/'docs/implementation/03_consultation/실행확인.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
