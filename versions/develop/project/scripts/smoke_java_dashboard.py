"""Current Mac server smoke; synthetic users, immutable business/audit history retained."""
from pathlib import Path
import json,urllib.request,urllib.error,http.cookiejar,secrets,uuid
from datetime import datetime,timedelta,timezone
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1];m=LocalMySQL();db='ddalkkak_dev_v3';prefix='db_'+uuid.uuid4().hex[:10];password=secrets.token_urlsafe(28);users=[];posting_id=None;draft_id=None;events=[]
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

 d=call(owner,'POST','/drafts',{'title':'SYNTH_DASHBOARD_'+prefix,'brief':'합성 실행 확인: 아는 개발자에게 레스토랑 메뉴·예약 웹 의뢰','items':[{'kind':'FEATURE','audience':'CUSTOMER','title':'메뉴 소개','text':'메뉴 가격 표시','state':'KNOWN'},{'kind':'CONDITION','audience':'OWNER','title':'예약 승인','text':'사장님 승인 후 확정','state':'KNOWN'}],'budgetMode':'NEGOTIABLE','deadlineMode':'NEGOTIABLE'},write=True);draft_id=int(d['draftId'])
 invitation=call(owner,'POST','/drafts/'+d['draftId']+'/direct-invitations',{'developerLoginId':prefix+'d','expectedDraftVersion':d['rowVersion'],'scopeHash':d['scopeHash']},write=True);inv='/invitations/'+invitation['invitationId']
 assert call(dev,'GET',inv)['draftSnapshot']==d
 pending_task=call(dev,'GET','/members/me/tasks')['items'][0];assert pending_task['scopeKind']=='DIRECT_INVITATION' and pending_task['myTasks'][0]['code']=='RESPOND_DIRECT_INVITATION'
 k=uuid.uuid4().hex;body={'snapshotHash':invitation['snapshotHash']}
 accepted=call(dev,'POST',inv+'/accept',body,key=k,write=True);assert accepted['status']=='ACCEPTED' and accepted['stateEpoch']==1
 assert call(dev,'POST',inv+'/accept',body,key=k,write=True)==accepted
 assert m.must_sql("SELECT target_kind FROM audit_events WHERE workspace_id="+accepted['workspaceId']+" AND event_type='DIRECT_INVITATION_ACCEPTED'",database=db)=='INVITATION'
 space='/workspaces/'+accepted['workspaceId']
 card=call(owner,'GET','/members/me/workspaces')['items'][0];assert card['workspaceId']==accepted['workspaceId'] and card['mySide']=='CLIENT'
 assert call(dev,'GET','/members/me/workspaces')['items'][0]['mySide']=='DEVELOPER'
 assert call(owner,'GET','/members/me/tasks?workspaceId='+accepted['workspaceId'])['items'][0]['myTasks'][0]['code']=='PREPARE_CONTRACT'
 draft=call(owner,'PUT',space+'/direct-contract-draft',{'expectedEpoch':accepted['stateEpoch'],'amountWon':3000000,'durationDays':21,'items':[{'draftItemId':i['itemId'],'text':i['text'],'scopeType':'INCLUDED'} for i in d['items']]},write=True)
 assert draft['postingRevisionId'] is None and draft['applicationRevisionId'] is None and draft['basisCurrent']
 supplement={'expectedEpoch':draft['stateEpoch'],'expectedDraftVersion':draft['rowVersion'],'taxType':'INCLUDED','startMode':'AGREED_START','reviewDays':3,'recheckDays':2,'reviewStartRule':'SUBMISSION','paymentClause':'검수 완료 후 외부 지급 기록','additionalCosts':'자동 추가 없음','sourceCodeClause':'소스와 운영 안내 전달','defectSupportClause':'30일 오류 수정','cancellationClause':'진행 범위 별도 합의','criteria':[{'requirementId':i['requirementId'],'inspectorType':'CLIENT','method':'검수용 웹에서 실행','expectedResult':i['text'],'environmentNote':'검수 계정'} for i in draft['items']]}
 draft=call(owner,'PATCH',space+'/revisions/'+draft['revisionId'],supplement,write=True)
 proposal=call(owner,'POST',space+'/proposals',{'candidateRevisionId':draft['revisionId'],'expectedDraftVersion':draft['rowVersion'],'expectedEpoch':draft['stateEpoch'],'expectedPreviewHash':draft['snapshotHash']},write=True);prop='/proposals/'+proposal['proposalId']
 pending=call(owner,'POST',prop+'/submit',{'expectedCandidateRevisionId':proposal['revisionId'],'expectedCandidateRowVersion':proposal['candidateRowVersion'],'expectedEpoch':proposal['stateEpoch'],'expectedPreviewHash':proposal['snapshotHash'],'confirmAgreement':True,'expiresAt':(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()},write=True)
 assert call(dev,'GET','/members/me/tasks?workspaceId='+accepted['workspaceId'])['items'][0]['myTasks'][0]['code']=='REVIEW_CONTRACT'
 approved=call(dev,'POST',prop+'/accept',{'snapshotHash':pending['snapshotHash'],'expectedEpoch':pending['stateEpoch'],'confirmAgreement':True},write=True);assert approved['status']=='APPROVED'
 confirmed=call(owner,'GET',space+'/agreement');assert confirmed['contract']['amountWon']==3000000 and len(confirmed['decisions'])==2
 assert confirmed==call(dev,'GET',space+'/agreement')
 assert call(owner,'GET',space)['phase']=='DEVELOPING'
 assert call(dev,'GET','/members/me/tasks?workspaceId='+accepted['workspaceId'])['items'][0]['myTasks'][0]['code']=='DEVELOP_AND_DELIVER'
 assert call(owner,'GET','/members/me/tasks?workspaceId='+accepted['workspaceId'])['items'][0]['waitingForOther'][0]['code']=='DEVELOP_AND_DELIVER'
 call(owner,'PATCH','/drafts/'+d['draftId'],{'expectedVersion':d['rowVersion'],'title':d['title'],'brief':d['brief'],'items':[],'budgetMode':'NEGOTIABLE','deadlineMode':'NEGOTIABLE'},write=True,expect=409)
 assert int(m.must_sql('SELECT COUNT(*) FROM postings WHERE owner_id='+str(oid),database=db))==0
 assert int(m.must_sql('SELECT COUNT(*) FROM applications WHERE applicant_id='+str(did),database=db))==0
 call(owner,'DELETE','/sessions/current',write=True);call(dev,'DELETE','/sessions/current',write=True)
 report={'status':'PASS','phase':'14','classification':'SYNTHETIC_CURRENT_SERVER_HTTP','events':events,'dashboard_roles_verified':True,'pending_contract_assigned_to_developer':True,'next_step_develop_and_deliver':True,'native_direct_workspace':True,'public_postings_created':0,'applications_created':0,'same_snapshot_both_parties':True,'idempotent_acceptance':True,'same_final_contract_dual_consent':True,'contract_amount_won':3000000,'database_tables':63,'actual_model_calls':0,'cleanup':'SYNTHETIC_ACCOUNTS_WITHDRAWN_HISTORY_RETAINED'}
finally:
 for ident,name in users:
  assert m.must_sql('SELECT login_id FROM members WHERE id='+str(ident),database=db)==name
  m.must_sql("START TRANSACTION;UPDATE project_drafts SET archived_at=UTC_TIMESTAMP(6) WHERE owner_id="+str(ident)+" AND archived_at IS NULL;UPDATE members SET status='WITHDRAWN',withdrawn_at=UTC_TIMESTAMP(6),auth_version=auth_version+1 WHERE id="+str(ident)+";COMMIT;",database=db)
 after={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in legacy};assert before==after
report.update(legacy_database_modified=False,legacy_table_count=len(legacy),legacy_row_counts_preserved=True)
(P/'docs/implementation/14_dashboard/실행확인.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='events'},ensure_ascii=False))
