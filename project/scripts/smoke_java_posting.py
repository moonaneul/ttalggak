"""Local development smoke. Creates a labelled synthetic account/draft and archives/withdraws it."""
from pathlib import Path
import json,sys,urllib.request,http.cookiejar,time,secrets,uuid
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1];m=LocalMySQL();db='ddalkkak_dev_v3';owner=None;draft_id=None;events=[];csrf=None
prefix='ps_'+uuid.uuid4().hex[:12];password=secrets.token_urlsafe(24)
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
 marker='SYNTH_POSTING_'+uuid.uuid4().hex
 body={'title':marker,'brief':'합성 검증용 메뉴·예약 웹사이트입니다.','items':[{'kind':'FEATURE','audience':'CUSTOMER','title':'메뉴 소개','text':'메뉴와 가격을 표시합니다.','state':'KNOWN'},{'kind':'CONDITION','audience':'OWNER','title':'예약 간격','text':'','state':'UNDECIDED'}],'budgetMode':'NEGOTIABLE','budgetAmountWon':None,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None}
 draft=call('POST','/drafts',body,write=True)['data'];draft_id=int(draft['draftId'])
 from datetime import datetime,timedelta,timezone
 request={'draftId':str(draft_id),'expectedDraftVersion':1,'recruitDeadline':(datetime.now(timezone(timedelta(hours=9)))+timedelta(days=3)).isoformat(),'confirmPublicContent':True};key=uuid.uuid4().hex
 posted=call('POST','/postings',request,key=key,write=True)['data'];posting_id=int(posted['postingId']);assert posted['items'][1]['state']=='UNDECIDED'
 assert call('POST','/postings',request,key=key,write=True)['data']==posted
 assert call('GET',f'/postings/{posting_id}')['data']==posted
 assert call('GET','/postings?q='+marker)['data']['items'][0]['postingId']==str(posting_id)
 assert call('GET','/members/me/postings')['data']['items'][0]['postingId']==str(posting_id)
 assert call('GET',f'/drafts/{draft_id}')['data']['editable'] is False
 import urllib.error
 try:call('POST','/postings',request,write=True)
 except urllib.error.HTTPError as ex:assert ex.code==409 and json.load(ex)['error']['code']=='DRAFT_NOT_EDITABLE'
 else:raise AssertionError('Draft was published twice')
 assert m.must_sql('SELECT COUNT(*) FROM posting_items WHERE posting_revision_id='+posted['postingRevisionId'],database=db)=='2'
 assert m.must_sql('SELECT COUNT(*) FROM applications WHERE posting_id='+str(posting_id),database=db)=='0'
 call('DELETE','/sessions/current',write=True)
 report={'status':'PASS','phase':'04A','base_url':'http://127.0.0.1:8080','database':db,'http_events':events,'classification':'SYNTHETIC_RUNTIME_SMOKE','conditions_preserved':True,'duplicate_publish_saved_once':True,'public_search_and_detail':'PASS','source_draft_no_longer_editable':True,'matching_routes':posted['matchingRoutes'],'applications_auto_created':False,'actual_ai_calls':0,'synthetic_member_id':owner,'synthetic_draft_id':draft_id,'synthetic_posting_id':posting_id,'cleanup':'POSTING_RESTRICTED_CANCELED_DRAFT_ARCHIVED_ACCOUNT_WITHDRAWN'}

finally:
 if owner is not None:
  assert int(m.must_sql('SELECT COUNT(*) FROM members WHERE id='+str(owner)+' AND login_id='+m.quote(prefix),database=db))==1
  # Retain append-only consent/idempotency histories; never bypass audit protections.
  m.must_sql("START TRANSACTION;UPDATE postings SET is_restricted=1,status='CANCELED' WHERE owner_id="+str(owner)+";UPDATE project_drafts SET archived_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE owner_id="+str(owner)+" AND archived_at IS NULL;UPDATE members SET status='WITHDRAWN',withdrawn_at=UTC_TIMESTAMP(6),auth_version=auth_version+1,nickname='SYNTH_"+str(owner)+"_공고확인' WHERE id="+str(owner)+";COMMIT;",database=db)
  assert m.must_sql('SELECT status FROM members WHERE id='+str(owner),database=db)=='WITHDRAWN'
after={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in legacy_names};assert after==legacy_counts
report.update(legacy_database_modified=False,legacy_table_count=len(legacy_names),legacy_row_counts_preserved=True)
(P/'docs/implementation/04_posting/실행확인.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
