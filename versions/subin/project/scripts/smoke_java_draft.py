"""Local development smoke. Creates a labelled synthetic account/draft and archives/withdraws it."""
from pathlib import Path
import json,sys,urllib.request,http.cookiejar,time,secrets,uuid
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1];m=LocalMySQL();db='ddalkkak_dev_v3';owner=None;draft_id=None;events=[];csrf=None
prefix='ds_'+uuid.uuid4().hex[:12];password=secrets.token_urlsafe(24)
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
 key=uuid.uuid4().hex
 body={'title':'합성 실행확인 · 의뢰 초안','brief':'합성 검증용 메뉴·예약 웹 의뢰입니다. 😀','items':[{'kind':'FEATURE','audience':'CUSTOMER','title':'메뉴 소개','text':'메뉴와 가격을 표시','state':'KNOWN'}],'budgetMode':'NEGOTIABLE','budgetAmountWon':None,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None}
 draft=call('POST','/drafts',body,key=key,write=True)['data'];draft_id=int(draft['draftId']);assert draft['rowVersion']==1
 assert call('POST','/drafts',body,key=key,write=True)['data']==draft
 add={'expectedVersion':1,'item':{'kind':'CONDITION','audience':'CUSTOMER','title':'예약 취소','text':'방문 2시간 전까지 직접 취소','state':'KNOWN'}}
 added=call('POST',f'/drafts/{draft_id}/items',add,write=True)['data'];assert added['rowVersion']==2;item_id=added['items'][1]['itemId'];original_key=added['items'][1]['itemKey']
 edit={'expectedVersion':2,'item':{'kind':'CONDITION','audience':'CUSTOMER','title':'예약 취소','text':'방문 3시간 전까지 직접 취소','state':'KNOWN'}}
 edited=call('PATCH',f'/drafts/{draft_id}/items/{item_id}',edit,write=True)['data'];assert edited['rowVersion']==3 and edited['items'][1]['itemKey']==original_key and edited['scopeHash']!=draft['scopeHash']
 assert call('GET',f'/drafts/{draft_id}')['data']==edited
 archived=call('DELETE',f'/drafts/{draft_id}',version='"3"',write=True)['data'];assert archived['archived'] and archived['rowVersion']==4
 call('DELETE','/sessions/current',write=True)
 report={'status':'PASS','base_url':'http://127.0.0.1:8080','profiles':['db','v3'],'database':db,'http_events':events,'draft_versions_observed':[1,2,3,4],'item_id_and_key_preserved':True,'changed_scope_hash_observed':True,'duplicate_create_saved_once':True,'actual_ai_calls':0,'synthetic_member_id':owner,'synthetic_draft_id':draft_id,'classification':'SYNTHETIC_RUNTIME_SMOKE','cleanup':'DRAFT_ARCHIVED_ACCOUNT_WITHDRAWN'}
finally:
 if owner is not None:
  assert int(m.must_sql('SELECT COUNT(*) FROM members WHERE id='+str(owner)+' AND login_id='+m.quote(prefix),database=db))==1
  # Retain append-only consent/idempotency histories; never bypass audit protections.
  m.must_sql("START TRANSACTION;UPDATE project_drafts SET archived_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE owner_id="+str(owner)+" AND archived_at IS NULL;UPDATE members SET status='WITHDRAWN',withdrawn_at=UTC_TIMESTAMP(6),auth_version=auth_version+1,nickname='SYNTH_"+str(owner)+"_초안확인' WHERE id="+str(owner)+";COMMIT;",database=db)
  assert m.must_sql('SELECT status FROM members WHERE id='+str(owner),database=db)=='WITHDRAWN'
after={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in legacy_names};assert after==legacy_counts
report.update(legacy_database_modified=False,legacy_table_count=len(legacy_names),legacy_row_counts_preserved=True)
(P/'docs/implementation/03_draft/실행확인.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
