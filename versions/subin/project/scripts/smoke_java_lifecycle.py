"""Current Mac server smoke; synthetic users, immutable business/audit history retained."""
from pathlib import Path
import json,urllib.request,urllib.error,http.cookiejar,secrets,uuid
from datetime import datetime,timedelta,timezone
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1];m=LocalMySQL();db='ddalkkak_dev_v3';prefix='lf_'+uuid.uuid4().hex[:10];password=secrets.token_urlsafe(28);users=[];posting_id=None;draft_id=None;events=[]
def browser():return {'http':urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())),'csrf':None}
def call(b,method,path,body=None,key=None,write=False,expect=None):
 headers={'Content-Type':'application/json'}
 if write:headers.update({'X-CSRF-TOKEN':b['csrf'],'Idempotency-Key':key or uuid.uuid4().hex})
 req=urllib.request.Request('http://127.0.0.1:8080/api/v1'+path,data=None if body is None else json.dumps(body,ensure_ascii=False).encode(),headers=headers,method=method)
 try:
  with b['http'].open(req,timeout=10) as r:
   data=json.load(r);events.append({'method':method,'path':path,'status':r.status});assert expect is None;return data.get('data',data)
 except urllib.error.HTTPError as e:
  result=json.load(e);assert e.code==expect,(method,path,e.code,result.get('error'));events.append({'method':method,'path':path,'status':e.code,'code':result['error']['code']});return result
legacy=m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(m.database)).splitlines();before={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in legacy}
owner=browser();dev=browser()
try:
 def member(b,suffix):
  b['csrf']=call(b,'GET','/csrf')['token'];pol=call(b,'GET','/registration-policy');name=prefix+suffix
  ident=int(call(b,'POST','/members',{'loginId':name,'nickname':name,'password':password,'termsVersion':pol['terms']['version'],'privacyVersion':pol['privacy']['version']},write=True)['memberId']);users.append((ident,name))
  call(b,'POST','/sessions',{'loginId':name,'password':password},write=True);b['csrf']=call(b,'GET','/csrf')['token'];return ident
 oid=member(owner,'o');did=member(dev,'d')
 call(dev,'PUT','/members/me/profile',{'headline':'합성 변경 검증 프로필','bio':'실행 확인용 합성 자료입니다.','field':'WEB','skills':[],'matchingOptIn':True,'isPublic':True,'availableForNewWork':True,'expectedRowVersion':0,'consentVersion':'profile-dev-v1'},write=True)
 d=call(owner,'POST','/drafts',{'title':'SYNTH_LIFECYCLE_'+prefix,'brief':'합성 실행 확인: 메뉴·예약 웹사이트','items':[{'kind':'FEATURE','audience':'CUSTOMER','title':'메뉴 소개','text':'메뉴 가격 표시','state':'KNOWN'},{'kind':'CONDITION','audience':'OWNER','title':'예약 간격','text':'','state':'UNDECIDED'}],'budgetMode':'NEGOTIABLE','budgetAmountWon':None,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None},write=True);draft_id=int(d['draftId'])
 p=call(owner,'POST','/postings',{'draftId':d['draftId'],'expectedDraftVersion':d['rowVersion'],'recruitDeadline':(datetime.now(timezone.utc)+timedelta(days=10)).isoformat(),'confirmPublicContent':True},write=True);posting_id=int(p['postingId']);path='/postings/'+p['postingId']
 def answers(post):return [{'itemId':post['items'][0]['itemId'],'state':'INCLUDED','text':'메뉴·가격 표시를 구현합니다.'}]
 a=call(dev,'POST',path+'/applications',{'postingRevisionId':p['postingRevisionId'],'quoteAmountWon':3000000,'durationDays':21,'answers':answers(p),'workPlan':'합성 검증 계획','additionalCosts':'별도 합의'},write=True);app='/applications/'+a['applicationId']
 original=p
 edit={'expectedPostingVersion':p['rowVersion'],'basePostingRevisionId':p['postingRevisionId'],'title':p['title']+' 변경','brief':'합성 수정 공고','items':[{k:i[k] for k in ['itemKey','kind','audience','title','text','state']} for i in p['items']],'budgetMode':'NEGOTIABLE','budgetAmountWon':None,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None}
 p=call(owner,'POST',path+'/revisions',edit,write=True);assert p['revisionNo']==2
 current=call(dev,'GET',app);assert current['status']=='RECONFIRM' and current['applicationRevisionId']==a['applicationRevisionId']
 def reapply_body(current,post):return {'expectedApplicationVersion':current['rowVersion'],'baseApplicationRevisionId':current['applicationRevisionId'],'postingRevisionId':post['postingRevisionId'],'confirmCurrentPosting':True,'quoteAmountWon':3100000,'durationDays':23,'availableStartDate':None,'answers':answers(post),'workPlan':'최신 공고 확인 후 제출','additionalCosts':'별도 합의'}
 a2=call(dev,'POST',app+'/revisions',reapply_body(current,p),write=True);assert a2['status']=='SUBMITTED' and a2['postingRevisionId']==p['postingRevisionId'] and a2['quoteAmountWon']==3100000
 proof=lambda post:{'expectedPostingVersion':post['rowVersion'],'basePostingRevisionId':post['postingRevisionId']}
 canceled=call(owner,'POST',path+'/cancel',proof(p),write=True);assert canceled['status']=='CANCELED' and call(dev,'GET',app)['status']=='CLOSED'
 p3=call(owner,'POST',path+'/reopen',{**proof(canceled),'recruitDeadline':(datetime.now(timezone.utc)+timedelta(days=12)).isoformat()},write=True);assert p3['revisionNo']==3 and call(dev,'GET',app)['status']=='RECONFIRM'
 a3=call(dev,'POST',app+'/revisions',reapply_body(call(dev,'GET',app),p3),write=True)
 withdrawn=call(dev,'POST',app+'/withdraw',{'expectedApplicationVersion':a3['rowVersion'],'baseApplicationRevisionId':a3['applicationRevisionId'],'reason':'합성 확인: 참여 일정 변경'},write=True);assert withdrawn['status']=='WITHDRAWN'
 call(dev,'POST',app+'/revisions',reapply_body(withdrawn,p3),write=True,expect=409)
 ph=call(owner,'GET',path+'/revisions');ah=call(owner,'GET',app+'/revisions');assert len(ph['items'])==3 and len(ah['items'])==3
 assert ph['items'][-1]['snapshotHash']==original['snapshotHash'] and ah['items'][-1]['snapshotHash']==a['snapshotHash'] and ah['route']=='DIRECT_APPLICATION'
 call(owner,'DELETE','/sessions/current',write=True);call(dev,'DELETE','/sessions/current',write=True)
 report={'status':'PASS','phase':'11','classification':'SYNTHETIC_CURRENT_SERVER_HTTP','events':events,'posting_revisions':[1,2,3],'application_revision_count':3,'reconfirm_after_edit_and_reopen':True,'original_snapshot_hashes_preserved':True,'terminal_withdrawal':True,'database_tables':62,'actual_model_calls':0,'cleanup':'SYNTHETIC_ACCOUNTS_WITHDRAWN_POSTING_RESTRICTED_HISTORY_RETAINED'}
finally:
 for ident,name in users:
  assert m.must_sql('SELECT login_id FROM members WHERE id='+str(ident),database=db)==name
  m.must_sql("START TRANSACTION;UPDATE postings SET is_restricted=1,status='CANCELED' WHERE owner_id="+str(ident)+";UPDATE project_drafts SET archived_at=UTC_TIMESTAMP(6) WHERE owner_id="+str(ident)+" AND archived_at IS NULL;UPDATE developer_profiles SET is_public=0,matching_opt_in=0,available_for_new_work=0,row_version=row_version+1 WHERE member_id="+str(ident)+";UPDATE members SET status='WITHDRAWN',withdrawn_at=UTC_TIMESTAMP(6),auth_version=auth_version+1 WHERE id="+str(ident)+";COMMIT;",database=db)
 after={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in legacy};assert before==after
report.update(legacy_database_modified=False,legacy_table_count=len(legacy),legacy_row_counts_preserved=True)
(P/'docs/implementation/11_recruitment/실행확인.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='events'},ensure_ascii=False))
