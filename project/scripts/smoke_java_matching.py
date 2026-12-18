"""Native development smoke using clearly labelled synthetic accounts; retains audit history."""
from pathlib import Path
from smoke_profile import publish_profile
import json,urllib.request,http.cookiejar,time,secrets,uuid
from datetime import datetime,timedelta,timezone
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1];m=LocalMySQL();db='ddalkkak_dev_v3';owner=None;dev=None;draft_id=None;posting_id=None;events=[]
password=secrets.token_urlsafe(28);prefix='ms_'+uuid.uuid4().hex[:10]
def browser():return {'http':urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())),'csrf':None}
def call(b,method,path,body=None,key=None,write=False):
 headers={'Content-Type':'application/json'}
 if write:headers.update({'X-CSRF-TOKEN':b['csrf'],'Idempotency-Key':key or uuid.uuid4().hex})
 request=urllib.request.Request('http://127.0.0.1:8080/api/v1'+path,data=None if body is None else json.dumps(body,ensure_ascii=False).encode(),headers=headers,method=method)
 with b['http'].open(request,timeout=10) as response:
  result=json.load(response);events.append({'method':method,'path':path,'status':response.status});return result
client=browser();developer=browser()
legacy=m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(m.database)).splitlines();before={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in legacy}
try:
 for _ in range(80):
  try:assert call(client,'GET','/health')['status']=='UP';break
  except Exception:time.sleep(.25)
 else:raise RuntimeError('Backend did not start')
 reg=call(client,'GET','/registration-policy')['data']
 def register(b,suffix):
  b['csrf']=call(b,'GET','/csrf')['data']['token'];name=prefix+suffix
  ident=int(call(b,'POST','/members',{'loginId':name,'nickname':name,'password':password,'termsVersion':reg['terms']['version'],'privacyVersion':reg['privacy']['version']},write=True)['data']['memberId'])
  call(b,'POST','/sessions',{'loginId':name,'password':password},write=True);b['csrf']=call(b,'GET','/csrf')['data']['token'];return ident
 owner=register(client,'o');dev=register(developer,'d')
 profile={'headline':'합성 검증 · 메뉴 예약 개발자','bio':'합성 실행 확인용 데이터입니다.','field':'WEB','skills':[],'matchingOptIn':True,'isPublic':True,'availableForNewWork':True,'expectedRowVersion':0,'consentVersion':'profile-dev-v1'}
 public_profile=publish_profile(lambda method,path,body=None: call(developer,method,path,body,write=method!='GET')['data'],profile)
 draft=call(client,'POST','/drafts',{'title':'SYNTH_MATCHING_'+prefix,'brief':'합성 검증용 메뉴·예약 웹사이트 의뢰입니다.','items':[{'kind':'FEATURE','audience':'CUSTOMER','title':'메뉴 소개','text':'메뉴와 가격을 표시합니다.','state':'KNOWN'},{'kind':'CONDITION','audience':'OWNER','title':'예약 간격','text':'','state':'UNDECIDED'}],'budgetMode':'NEGOTIABLE','budgetAmountWon':None,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None},write=True)['data'];draft_id=int(draft['draftId'])
 posting=call(client,'POST','/postings',{'draftId':str(draft_id),'expectedDraftVersion':1,'recruitDeadline':(datetime.now(timezone.utc)+timedelta(days=10)).isoformat(),'confirmPublicContent':True},write=True)['data'];posting_id=int(posting['postingId']);pid=str(posting_id)
 policy=call(client,'GET','/ai-recommendation-policy')['data'];job=call(client,'POST','/postings/'+pid+'/recommendations',{'expectedVersion':1,'allowAiUse':True,'consentVersion':policy['version']},write=True)['data'];run=job['aiRunId']
 for _ in range(180):
  result=call(client,'GET','/ai-runs/'+run)['data']
  if result['status'] in ['FAILED','SUCCEEDED','STALE']:break
  time.sleep(.2)
 else:raise AssertionError('Recommendation worker did not finish')
 assert result['status']=='FAILED' and result['result'] is None and result['error']['code'] in ['MODEL_UNAVAILABLE','MODEL_NOT_CONFIGURED','AI_SERVICE_NOT_CONFIGURED']
 body={'postingRevisionId':posting['postingRevisionId'],'recipientId':str(dev),'message':'합성 검증용 지원 요청입니다.'};first=call(client,'POST','/postings/'+pid+'/support-invitations',body,write=True)['data'];assert first['responseHours']==48
 adjusted=call(client,'PATCH','/support-invitations/'+first['invitationId'],{'expectedVersion':1,'responseHours':24},write=True)['data'];assert adjusted['rowVersion']==2
 assert call(client,'GET','/postings/'+pid+'/applications')['data']['items']==[]
 assert m.must_sql('SELECT sender_id FROM invitations WHERE id='+first['invitationId'],database=db)==str(owner)
 m.must_sql("UPDATE invitations SET expires_at=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 SECOND) WHERE id="+first['invitationId'],database=db)
 for _ in range(80):
  expired=call(developer,'GET','/support-invitations/'+first['invitationId'])['data']
  if expired['status']=='EXPIRED':break
  time.sleep(.05)
 assert expired['status']=='EXPIRED'
 invitation=call(client,'POST','/postings/'+pid+'/support-invitations',body,write=True)['data'];key=uuid.uuid4().hex
 proposal={'postingRevisionId':posting['postingRevisionId'],'invitationId':invitation['invitationId'],'quoteAmountWon':3000000,'durationDays':21,'availableStartDate':None,'answers':[{'itemId':posting['items'][0]['itemId'],'state':'INCLUDED','text':'메뉴와 가격 화면을 구현합니다.'}],'workPlan':'합성 실행 확인용 개발 계획입니다.','additionalCosts':'문자·서버 비용 별도.'}
 application=call(developer,'POST','/postings/'+pid+'/applications',proposal,key=key,write=True)['data'];assert application['answers'][1]['state']=='UNANSWERED' and application['route']=='DIRECT_INVITE'
 assert call(developer,'POST','/postings/'+pid+'/applications',proposal,key=key,write=True)['data']==application
 assert call(developer,'GET','/support-invitations/'+invitation['invitationId'])['data']['status']=='APPLIED'
 assert len(call(client,'GET','/postings/'+pid+'/applications')['data']['items'])==1
 call(client,'DELETE','/ai-runs/'+run+'/consent',write=True)
 profile.update(expectedRowVersion=public_profile['rowVersion'],matchingOptIn=False,isPublic=False,availableForNewWork=False);call(developer,'PUT','/members/me/profile',profile,write=True)
 call(client,'DELETE','/sessions/current',write=True);call(developer,'DELETE','/sessions/current',write=True)
 report={'status':'PASS','phase':'04B','database':db,'classification':'SYNTHETIC_RUNTIME_SMOKE','http_events':events,'recommendation_failure_visible':result['error']['code'],'real_model_configured':False,'actual_model_calls':0,'default_48h_and_adjustment_verified':True,'expiration_not_acceptance':True,'request_only_application_count':0,'submitted_application_count':1,'invitation_applied_atomically':True,'duplicate_submission_saved_once':True,'missing_answer_preserved':True,'synthetic_owner_id':owner,'synthetic_developer_id':dev,'synthetic_posting_id':posting_id,'cleanup':'SYNTHETIC_ACCOUNTS_WITHDRAWN_POSTING_RESTRICTED_CANCELED_APPLICATION_CLOSED_AUDIT_RETAINED'}
finally:
 if owner is not None:
  assert m.must_sql('SELECT login_id FROM members WHERE id='+str(owner),database=db)==prefix+'o'
  m.must_sql("START TRANSACTION;UPDATE postings SET is_restricted=1,status='CANCELED' WHERE owner_id="+str(owner)+";UPDATE invitations SET status='CANCELED',row_version=row_version+1 WHERE sender_id="+str(owner)+" AND status='PENDING';UPDATE project_drafts SET archived_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE owner_id="+str(owner)+" AND archived_at IS NULL;UPDATE members SET status='WITHDRAWN',withdrawn_at=UTC_TIMESTAMP(6),auth_version=auth_version+1,nickname='SYNTH_"+str(owner)+"_매칭확인' WHERE id="+str(owner)+";COMMIT;",database=db)
 if dev is not None:
  assert m.must_sql('SELECT login_id FROM members WHERE id='+str(dev),database=db)==prefix+'d'
  m.must_sql("START TRANSACTION;UPDATE applications SET status='CLOSED' WHERE applicant_id="+str(dev)+";UPDATE developer_profiles SET is_public=0,matching_opt_in=0,available_for_new_work=0,row_version=row_version+1 WHERE member_id="+str(dev)+";UPDATE members SET status='WITHDRAWN',withdrawn_at=UTC_TIMESTAMP(6),auth_version=auth_version+1,nickname='SYNTH_"+str(dev)+"_지원확인' WHERE id="+str(dev)+";COMMIT;",database=db)
after={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in legacy};assert before==after
report.update(legacy_table_count=len(legacy),legacy_row_counts_preserved=True,legacy_database_modified=False)
(P/'docs/implementation/04_matching/실행확인.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
