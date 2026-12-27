"""One synthetic project via public or direct entry into the shared contract-to-completion HTTP flow."""
import json,urllib.request,http.cookiejar,time,secrets,uuid
from datetime import datetime,timedelta,timezone

def run(base_url,fixture_dir,entry="PUBLIC",dashboard=False):
 assert entry in ("PUBLIC","DIRECT")
 password=secrets.token_urlsafe(28);prefix='e2_'+uuid.uuid4().hex[:10];events=[];negative_checks=[];owner=dev=draft_id=posting_id=workspace_id=None;dashboard_checks=[]
 def browser():return {'http':urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())),'csrf':None}
 def call(b,method,path,body=None,key=None,write=False,expected_status=None):
  headers={'Content-Type':'application/json'}
  if write:headers.update({'X-CSRF-TOKEN':b['csrf'],'Idempotency-Key':key or uuid.uuid4().hex})
  request=urllib.request.Request(base_url+'/api/v1'+path,data=None if body is None else json.dumps(body,ensure_ascii=False).encode(),headers=headers,method=method)
  try:
   with b['http'].open(request,timeout=10) as response:
    result=json.load(response);assert expected_status is None,'Expected rejection did not happen';events.append({'method':method,'path':path,'status':response.status});return result
  except urllib.error.HTTPError as ex:
   error=json.load(ex)
   if expected_status==ex.code:
    negative_checks.append({'method':method,'path':path,'status':ex.code,'code':error.get('error',{}).get('code')});return error
   raise AssertionError(str((method,path,ex.code,error.get('error')))) from None
 client=browser();developer=browser()
 for _ in range(80):
  try:assert call(client,'GET','/health')['status']=='UP';break
  except Exception:time.sleep(.25)
 else:raise RuntimeError('Backend did not start')
 call(client,'GET','/members/me',expected_status=401)
 reg=call(client,'GET','/registration-policy')['data']
 def register(b,suffix):
  b['csrf']=call(b,'GET','/csrf')['data']['token'];name=prefix+suffix
  ident=int(call(b,'POST','/members',{'loginId':name,'nickname':name,'password':password,'termsVersion':reg['terms']['version'],'privacyVersion':reg['privacy']['version']},write=True)['data']['memberId'])
  call(b,'POST','/sessions',{'loginId':name,'password':password},write=True);b['csrf']=call(b,'GET','/csrf')['data']['token'];return ident
 owner=register(client,'o');dev=register(developer,'d');outsider=browser();register(outsider,'x')
 call(client,'POST','/drafts',{},expected_status=403)
 def set_profile(method, url, data=None):
     return call(developer,method,url,data,write=True)['data'] if data else call(developer,method,url)['data']
 skill=next(x for x in set_profile('GET','/skills?q=Java&limit=5')['items'] if x['name']=='Java')
 profile={'headline':'합성 검증 · 메뉴 예약 개발자','bio':'합성 실행 확인용 데이터입니다.','field':'WEB','skills':[{'skillId':skill['skillId']}],'matchingOptIn':False,'isPublic':False,'availableForNewWork':True,'expectedRowVersion':0,'consentVersion':set_profile('GET','/developer-profile-policy')['version']}
 saved=set_profile('PUT','/members/me/profile',profile)
 set_profile('POST','/members/me/experiences',{'expectedVersion':saved['rowVersion'],'title':'메뉴 안내','roleName':'개발자','summary':'메뉴와 가격을 안내하는 화면을 개발했습니다.','startMonth':'2026-01','endMonth':None,'ongoing':True,'portfolioUrl':None})
 profile.update(expectedRowVersion=set_profile('GET','/members/me/profile')['rowVersion'],isPublic=True,matchingOptIn=True)
 published=set_profile('PUT','/members/me/profile',profile)
 draft=call(client,'POST','/drafts',{'title':'SYNTH_CHANGE_'+prefix,'brief':'합성 검증용 메뉴·예약 웹사이트 의뢰입니다.','items':[{'kind':'FEATURE','audience':'CUSTOMER','title':'메뉴 소개','text':'메뉴와 가격을 표시합니다.','state':'KNOWN'},{'kind':'CONDITION','audience':'OWNER','title':'예약 간격','text':'','state':'UNDECIDED'}],'budgetMode':'NEGOTIABLE','budgetAmountWon':None,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None},write=True)['data'];draft_id=int(draft['draftId'])
 call(developer,'GET','/drafts/'+str(draft_id),expected_status=404)
 def wait_job(b,run):
  for _ in range(160):
   result=call(b,'GET','/ai-runs/'+run)['data']
   if result['status'] in ['SUCCEEDED','FAILED','STALE']:
    assert result['status']=='SUCCEEDED',result;return result
   time.sleep(.1)
  raise AssertionError('AI job did not finish')
 def dashboard_checkpoint(stage,client_code=None,developer_code=None,closed=False):
  if not dashboard:return
  before=call(client,'GET','/workspaces/'+str(workspace_id))['data']
  for b,side,code in [(client,'CLIENT',client_code),(developer,'DEVELOPER',developer_code)]:
   projects=call(b,'GET','/members/me/workspaces')['data'];mine=[p for p in projects['items'] if p['workspaceId']==str(workspace_id)]
   assert len(mine)==1 and mine[0]['mySide']==side
   page=call(b,'GET','/members/me/tasks?workspaceId='+str(workspace_id))['data']
   if closed:assert page['items']==[] and mine[0]['nextAction']['code']=='VIEW_HISTORY'
   else:
    assert len(page['items'])==1 and page['items'][0]['workspaceId']==str(workspace_id) and page['items'][0]['mySide']==side
    if code is not None:assert code in [a['code'] for a in page['items'][0]['myTasks']],(stage,side,page)
    other=developer_code if side=='CLIENT' else client_code
    if other is not None:assert other in [a['code'] for a in page['items'][0]['waitingForOther']],(stage,side,page)
   fixture_dir.mkdir(parents=True,exist_ok=True)
   if not closed and side=='CLIENT':
    (fixture_dir/'DashboardProjects.json').write_text(json.dumps(projects,ensure_ascii=False,indent=2)+'\n')
    (fixture_dir/'DashboardTasks.json').write_text(json.dumps(page,ensure_ascii=False,indent=2)+'\n')
  assert call(client,'GET','/workspaces/'+str(workspace_id))['data']['stateEpoch']==before['stateEpoch']
  assert call(outsider,'GET','/members/me/workspaces')['data']['items']==[]
  assert call(outsider,'GET','/members/me/tasks')['data']['items']==[]
  dashboard_checks.append({'stage':stage,'client_action':client_code,'developer_action':developer_code,'closed':closed,'own_scope_only':True,'read_did_not_advance_epoch':True})
 consult=call(client,'POST','/drafts/'+str(draft_id)+'/consultations',{'expectedVersion':draft['rowVersion'],'allowAiUse':True,'consentVersion':'consult-dev-v1'},write=True)['data'];first_consult=wait_job(client,consult['aiRunId'])
 draft=call(client,'POST','/drafts/'+str(draft_id)+'/consultation-answers',{'expectedDraftVersion':draft['rowVersion'],'aiRunId':consult['aiRunId'],'answers':[{'questionId':'q-slot','answerText':'30분 간격으로 예약받습니다.'}]},write=True)['data']
 assert call(client,'GET','/ai-runs/'+consult['aiRunId'])['data']['status']=='STALE'
 call(client,'POST','/drafts/'+str(draft_id)+'/consultation-results/apply',{'expectedDraftVersion':draft['rowVersion'],'aiRunId':consult['aiRunId'],'selectedItems':[{'itemId':'e2e-booking','audience':'CUSTOMER'}]},write=True,expected_status=409)
 consult=call(client,'POST','/drafts/'+str(draft_id)+'/consultations',{'expectedVersion':draft['rowVersion'],'allowAiUse':True,'consentVersion':'consult-dev-v1'},write=True)['data'];consulted=wait_job(client,consult['aiRunId'])
 assert '30분' in consulted['result']['suggested_items'][0]['text']
 applied=call(client,'POST','/drafts/'+str(draft_id)+'/consultation-results/apply',{'expectedDraftVersion':draft['rowVersion'],'aiRunId':consult['aiRunId'],'selectedItems':[{'itemId':'e2e-booking','audience':'CUSTOMER'}]},write=True)['data'];draft=applied['draft']
 assert any('30분' in i['text'] and i['title']=='휴대폰 예약 접수' for i in draft['items'])
 if entry=="PUBLIC":
  posting=call(client,'POST','/postings',{'draftId':str(draft_id),'expectedDraftVersion':draft['rowVersion'],'recruitDeadline':(datetime.now(timezone.utc)+timedelta(days=10)).isoformat(),'confirmPublicContent':True},write=True)['data'];posting_id=int(posting['postingId']);pid=str(posting_id)
  assert any(i['title']=='휴대폰 예약 접수' and '30분' in i['text'] for i in posting['items'])
  assert set(posting['matchingRoutes'])=={'DIRECT_APPLICATION','AI_RECOMMENDATION_INVITE','DIRECT_INVITE'}
  assert call(developer,'GET','/postings/'+pid)['data']==posting
  recommend=call(client,'POST','/postings/'+pid+'/recommendations',{'expectedVersion':posting['rowVersion'],'allowAiUse':True,'consentVersion':'recommend-dev-v1'},write=True)['data'];wait_job(client,recommend['aiRunId'])
  recommended=call(client,'GET','/postings/'+pid+'/recommendations')['data'];assert len(recommended['developers'])==1 and recommended['developers'][0]['memberId']==str(dev)
  invitation=call(client,'POST','/postings/'+pid+'/support-invitations',{'postingRevisionId':posting['postingRevisionId'],'recipientId':str(dev),'message':'합성 통합 검증: 이 공고에 지원해 주세요.','aiRunId':recommend['aiRunId']},write=True)['data'];assert invitation['responseHours']==48
  proposal={'postingRevisionId':posting['postingRevisionId'],'quoteAmountWon':3000000,'durationDays':21,'availableStartDate':None,'invitationId':invitation['invitationId'],'answers':[{'itemId':i['itemId'],'state':'INCLUDED','text':i['text']} for i in posting['items'] if i['kind']=='FEATURE'],'workPlan':'합성 실행 확인용 개발 계획입니다.','additionalCosts':'문자·서버 비용 별도.'}
  application=call(developer,'POST','/postings/'+pid+'/applications',proposal,write=True)['data'];aid=application['applicationId'];assert application['answers'][1]['state']=='UNANSWERED'
  basis={'postingRevisionId':posting['postingRevisionId'],'applicationRevisionId':application['applicationRevisionId']}
  assert application['route']=='AI_RECOMMENDATION_INVITE'
  comparison=call(client,'POST','/applications/'+aid+'/analyses',{**basis,'expectedVersion':application['rowVersion'],'allowAiUse':True,'consentVersion':'compare-dev-v1'},write=True)['data'];compared=wait_job(client,comparison['aiRunId'])
  assert any(f['status']=='NEEDS_CONFIRMATION' and f['item_id']==posting['items'][1]['itemId'] for f in compared['result']['findings'])
  question=call(client,'POST','/applications/'+aid+'/clarifications',{**basis,'expectedApplicationVersion':1,'itemId':posting['items'][1]['itemId'],'question':'예약 간격을 30분으로 정할 수 있나요?','aiRunId':comparison['aiRunId']},write=True)['data'];thread=question['thread']
  reply={'expectedVersion':thread['rowVersion'],'expectedApplicationVersion':1,**basis,'answer':'30분 간격으로 가능합니다.','proposedTerm':'예약 시간은 30분 간격','additionalAmountWon':10000,'additionalDays':2}
  detail=call(developer,'POST','/clarifications/'+thread['threadId']+'/replies',reply,write=True)['data'];assert detail['thread']['currentApplicationVersion']==2
  assert detail['thread']['latestReply']['additionalAmountWon']==10000
  assert call(client,'GET','/clarifications/'+thread['threadId'])['data']==detail
  current=call(client,'GET','/applications/'+aid)['data'];assert current['quoteAmountWon']==3000000 and current['answers'][1]['state']=='UNANSWERED' and current['applicationRevisionId']==application['applicationRevisionId']
  assert len(call(client,'GET','/applications/'+aid+'/clarifications')['data']['items'])==1
  offer=call(client,'POST','/postings/'+pid+'/selection-offers',{'applicationId':aid,**basis,'expectedApplicationVersion':2,'expectedPostingVersion':posting['rowVersion'],'expiresAt':(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()},write=True)['data']
  accepted=call(developer,'POST','/selection-offers/'+offer['offerId']+'/accept',{**basis,'expectedApplicationVersion':2},write=True)['data'];workspace_id=int(accepted['workspaceId']);wp='/workspaces/'+str(workspace_id)
  current=call(client,'GET','/applications/'+aid)['data'];draft=call(client,'POST',wp+'/revisions',{**basis,'expectedApplicationVersion':current['rowVersion'],'expectedEpoch':1},write=True)['data']
  def selected(t):return {'replyId':t['latestReply']['replyId'],'expectedThreadVersion':t['rowVersion'],'finalText':'예약 간격30분·사장님 승인','scopeType':'INCLUDED'}
  def apply_set(d,choices,k=None):
   current=call(client,'GET','/applications/'+aid)['data'];body={**basis,'candidateRevisionId':d['revisionId'],'expectedDraftVersion':d['rowVersion'],'expectedEpoch':d['stateEpoch'],'expectedApplicationVersion':current['rowVersion'],'selections':choices};return call(client,'POST',wp+'/clarification-applications',body,key=k,write=True)['data']
  chosen=apply_set(draft,[selected(detail['thread'])]);assert chosen['totalAmountWon']==3010000 and chosen['durationDays']==23
  again=apply_set(chosen,[selected(detail['thread'])]);assert again['totalAmountWon']==3010000
  current=call(client,'GET','/applications/'+aid)['data'];reply.update(expectedVersion=detail['thread']['rowVersion'],expectedApplicationVersion=current['rowVersion'],answer='추가 금액을5천원·기간1일로 다시 제안합니다.',proposedTerm='예약 간격30분·사장님 승인',additionalAmountWon=5000,additionalDays=1)
  detail=call(developer,'POST','/clarifications/'+thread['threadId']+'/replies',reply,write=True)['data'];assert not call(client,'GET',wp+'/revisions/'+draft['revisionId'])['data']['basisCurrent']
  replaced=apply_set(again,[selected(detail['thread'])]);assert replaced['totalAmountWon']==3005000 and replaced['durationDays']==22
  cleared=apply_set(replaced,[]);assert cleared['totalAmountWon']==3000000 and cleared['durationDays']==21
  assert call(developer,'GET',wp+'/revisions/'+draft['revisionId'])['data']==cleared
  assert call(client,'GET','/applications/'+aid)['data']['quoteAmountWon']==3000000
  final_draft=apply_set(cleared,[selected(detail['thread'])])
  def complete_contract(d):
   current=call(client,'GET','/applications/'+aid)['data'];body={**basis,'expectedDraftVersion':d['rowVersion'],'expectedEpoch':d['stateEpoch'],'expectedApplicationVersion':current['rowVersion'],'taxType':'INCLUDED','startMode':'AGREED_START','startDate':None,'reviewDays':3,'recheckDays':2,'reviewStartRule':'SUBMISSION','explicitReviewDate':None,'paymentClause':'검수 완료 후 계약 총액 지급 기록','paymentDueDate':None,'additionalCosts':'문자·서버 비용 별도 협의','sourceCodeClause':'소스코드와 운영 안내 전달','defectSupportClause':'납품 오류30일 수정','cancellationClause':'중도 종료 시 진행 범위와 지급액 별도 합의','criteria':[{'requirementId':i['requirementId'],'inspectorType':'CLIENT','method':'검수용 사이트에서 기능을 실행합니다.','expectedResult':i['text'],'environmentNote':'테스트 PC와 휴대폰'} for i in d['items'] if i['scopeType']=='INCLUDED']}
   return call(client,'PATCH',wp+'/revisions/'+d['revisionId'],body,write=True)['data']
  def prepare_submit(d):
   p=call(client,'POST',wp+'/proposals',{'candidateRevisionId':d['revisionId'],'expectedDraftVersion':d['rowVersion'],'expectedEpoch':d['stateEpoch'],'expectedPreviewHash':d['snapshotHash']},write=True)['data'];return call(client,'POST','/proposals/'+p['proposalId']+'/submit',{'expectedCandidateRevisionId':p['revisionId'],'expectedCandidateRowVersion':p['candidateRowVersion'],'expectedEpoch':p['stateEpoch'],'expectedPreviewHash':p['snapshotHash'],'confirmAgreement':True,'expiresAt':(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()},write=True)['data']
  first_proposal=prepare_submit(complete_contract(final_draft));assert first_proposal['contract']['amountWon']==3005000
  current=call(client,'GET','/applications/'+aid)['data'];reply.update(expectedVersion=detail['thread']['rowVersion'],expectedApplicationVersion=current['rowVersion'],answer='조건을 보완해 추가7천원·2일로 제안합니다.',additionalAmountWon=7000,additionalDays=2)
  detail=call(developer,'POST','/clarifications/'+thread['threadId']+'/replies',reply,write=True)['data'];old=call(client,'GET','/proposals/'+first_proposal['proposalId'])['data'];assert old['status']=='STALE' and len(old['decisions'])==1
  current=call(client,'GET','/applications/'+aid)['data'];copied=call(client,'POST',wp+'/revisions/'+first_proposal['revisionId']+'/copy',{**basis,'expectedApplicationVersion':current['rowVersion'],'expectedEpoch':old['stateEpoch']},write=True)['data']
  newest=complete_contract(apply_set(copied,[selected(detail['thread'])]));pending=prepare_submit(newest);view=call(developer,'GET','/proposals/'+pending['proposalId'])['data'];assert view['snapshotHash']==pending['snapshotHash'] and view['contract']==pending['contract']
  accepted_contract=call(developer,'POST','/proposals/'+pending['proposalId']+'/accept',{'snapshotHash':view['snapshotHash'],'expectedEpoch':view['stateEpoch'],'confirmAgreement':True},write=True)['data'];assert accepted_contract['status']=='APPROVED'
  confirmed=call(client,'GET',wp+'/agreement')['data'];assert confirmed['contract']['amountWon']==3007000 and confirmed['contract']['durationDays']==23 and confirmed['versionNo']==1
  assert len(confirmed['decisions'])==2 and {x['action'] for x in confirmed['decisions']}=={'SUBMIT','ACCEPT'} and all(x['snapshotHash']==confirmed['snapshotHash'] for x in confirmed['decisions'])
  assert confirmed==call(developer,'GET',wp+'/agreement')['data'] and confirmed['revisionId']!=first_proposal['revisionId']
 else:
  invitation=call(client,'POST','/drafts/'+str(draft_id)+'/direct-invitations',{'developerLoginId':prefix+'d','expectedDraftVersion':draft['rowVersion'],'scopeHash':draft['scopeHash']},write=True)['data']
  assert invitation['kind']=='DIRECT' and invitation['status']=='PENDING' and invitation['draftSnapshot']==draft
  ip='/invitations/'+invitation['invitationId'];invite_proof={'snapshotHash':invitation['snapshotHash']}
  call(outsider,'GET',ip,expected_status=404)
  call(client,'POST',ip+'/accept',invite_proof,write=True,expected_status=403)
  call(developer,'POST',ip+'/accept',{'snapshotHash':'0'*64},write=True,expected_status=409)
  key=uuid.uuid4().hex;accepted=call(developer,'POST',ip+'/accept',invite_proof,key=key,write=True)['data']
  assert accepted==call(developer,'POST',ip+'/accept',invite_proof,key=key,write=True)['data']
  workspace_id=int(accepted['workspaceId']);wp='/workspaces/'+str(workspace_id)
  assert call(client,'GET',wp)['data']['phase']=='NEGOTIATING'
  def save_direct(amount,existing=None):
   body={'expectedEpoch':call(client,'GET',wp)['data']['stateEpoch'],'amountWon':amount,'durationDays':23,'items':[{'draftItemId':i['itemId'],'text':i['text'] if i['text'].strip() else '예약 간격30분·사장님 승인','scopeType':'EXCLUDED' if i['state']=='EXCLUDED' else 'INCLUDED'} for i in draft['items']]}
   if existing is not None:body['expectedDraftVersion']=existing['rowVersion']
   return call(client,'PUT',wp+'/direct-contract-draft',body,write=True)['data']
  first=save_direct(3010000);again=save_direct(3010000,first)
  assert again['totalAmountWon']==3010000 and again['durationDays']==23 and again['postingRevisionId'] is None and again['applicationRevisionId'] is None
  changed=save_direct(3005000,again);assert changed['totalAmountWon']==3005000
  def complete_contract(d):
   return call(client,'PATCH',wp+'/revisions/'+d['revisionId'],{'expectedDraftVersion':d['rowVersion'],'expectedEpoch':d['stateEpoch'],'taxType':'INCLUDED','startMode':'AGREED_START','reviewDays':3,'recheckDays':2,'reviewStartRule':'SUBMISSION','paymentClause':'검수 후 외부 지급 기록','additionalCosts':'문자·서버 비용 별도 합의','sourceCodeClause':'소스·운영 안내 인수','defectSupportClause':'오류30일 수정','cancellationClause':'진행 범위 별도 합의','criteria':[{'requirementId':i['requirementId'],'inspectorType':'CLIENT','method':'검수용 웹에서 직접 실행','expectedResult':i['text'],'environmentNote':'테스트 PC와 휴대폰'} for i in d['items'] if i['scopeType']=='INCLUDED']},write=True)['data']
  def prepare_submit(d):
   p=call(client,'POST',wp+'/proposals',{'candidateRevisionId':d['revisionId'],'expectedDraftVersion':d['rowVersion'],'expectedEpoch':d['stateEpoch'],'expectedPreviewHash':d['snapshotHash']},write=True)['data']
   return call(client,'POST','/proposals/'+p['proposalId']+'/submit',{'expectedCandidateRevisionId':p['revisionId'],'expectedCandidateRowVersion':p['candidateRowVersion'],'expectedEpoch':p['stateEpoch'],'expectedPreviewHash':p['snapshotHash'],'confirmAgreement':True,'expiresAt':(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()},write=True)['data']
  first_proposal=prepare_submit(complete_contract(changed))
  copied=call(client,'POST',wp+'/revisions/'+first_proposal['revisionId']+'/copy',{'expectedEpoch':first_proposal['stateEpoch']},write=True)['data']
  call(developer,'POST','/proposals/'+first_proposal['proposalId']+'/accept',{'snapshotHash':first_proposal['snapshotHash'],'expectedEpoch':first_proposal['stateEpoch'],'confirmAgreement':True},write=True,expected_status=409)
  newest=complete_contract(save_direct(3007000,copied));pending=prepare_submit(newest)
  view=call(developer,'GET','/proposals/'+pending['proposalId'])['data'];assert view['contract']==pending['contract'] and view['snapshotHash']==pending['snapshotHash']
  call(client,'POST','/proposals/'+pending['proposalId']+'/accept',{'snapshotHash':pending['snapshotHash'],'expectedEpoch':pending['stateEpoch'],'confirmAgreement':True},write=True,expected_status=403)
  approved=call(developer,'POST','/proposals/'+pending['proposalId']+'/accept',{'snapshotHash':view['snapshotHash'],'expectedEpoch':view['stateEpoch'],'confirmAgreement':True},write=True)['data'];assert approved['status']=='APPROVED'
  confirmed=call(client,'GET',wp+'/agreement')['data'];assert confirmed==call(developer,'GET',wp+'/agreement')['data']
  assert confirmed['contract']['amountWon']==3007000 and confirmed['contract']['durationDays']==23 and confirmed['versionNo']==1
  assert len(confirmed['decisions'])==2 and all(x['snapshotHash']==confirmed['snapshotHash'] for x in confirmed['decisions'])
  assert confirmed['contract']['terms']['invitationSnapshotHash']==invitation['snapshotHash'] and confirmed['contract']['terms']['draftVersion']==invitation['draftVersion']
  original_by_id={i['itemId']:i for i in draft['items']}
  for item in confirmed['contract']['items']:
   assert item['postingItemId'] is None
   original=original_by_id[json.loads(item['detailsJson'])['draftItemId']]
   if original['state']=='KNOWN':assert item['description']==original['text']
  assert call(developer,'GET',ip)['data']['draftSnapshot']==draft
  fixture_dir.mkdir(parents=True,exist_ok=True)
  for name,value in [('direct_invitation',accepted),('initial_confirmed_contract',confirmed)]:
   (fixture_dir/(name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
 dashboard_checkpoint('INITIAL_CONFIRMED',developer_code='DEVELOP_AND_DELIVER')
 initial_confirmed=confirmed
 def current_agreement():return call(client,'GET',wp+'/agreement')['data']
 def current_epoch():return call(client,'GET',wp)['data']['stateEpoch']
 def additional_request(base,text):return call(client,'POST',wp+'/work-requests',{'baseRevisionId':base['revisionId'],'expectedEpoch':current_epoch(),'description':text,'targetRequirementIds':[str(base['contract']['items'][0]['requirementId'])]},write=True)['data']
 change_request=additional_request(confirmed,'예약 전날 확정 손님에게 자동 알림을 보내 주세요.')
 comparison=call(client,'POST','/work-requests/'+change_request['workRequestId']+'/analyses',{'expectedVersion':change_request['rowVersion'],'expectedEpoch':current_epoch(),'baseRevisionId':confirmed['revisionId'],'allowAiUse':True,'consentVersion':'change-dev-v1'},write=True)['data'];change_run=comparison['aiRunId']
 for _ in range(180):
  ai_result=call(client,'GET','/ai-runs/'+change_run)['data']
  if ai_result['status'] in ['FAILED','SUCCEEDED','STALE']:break
  time.sleep(.2)
 else:raise AssertionError('Change worker did not finish')
 assert ai_result['status']=='SUCCEEDED' and ai_result['result']['price_delta'] is None
 def change_plan(base,r,amount,days,title):
  draft=call(developer,'POST','/work-requests/'+r['workRequestId']+'/change-drafts',{'baseRevisionId':base['revisionId'],'expectedEpoch':current_epoch(),'expectedRequestVersion':r['rowVersion'],'requestKind':'CHANGE','classificationReason':'기존 계약에 없는 추가 기능을 별도 합의합니다.','amountDeltaWon':amount,'durationDeltaDays':days,'patches':[{'title':title,'text':title+' 기능을 추가합니다.','kind':'FUNCTION','scopeType':'INCLUDED','criteria':[{'inspectorType':'CLIENT','method':'검수용 사이트에서 기능을 실행합니다.','expectedResult':title+' 기능이 계약대로 동작합니다.','environmentNote':'검수용 사이트와 테스트 계정'}]}]},write=True)['data']
  pending=call(developer,'POST','/proposals/'+draft['proposalId']+'/submit',{'expectedCandidateRevisionId':draft['revisionId'],'expectedCandidateRowVersion':draft['candidateRowVersion'],'expectedEpoch':draft['stateEpoch'],'expectedPreviewHash':draft['snapshotHash'],'confirmAgreement':True,'expiresAt':(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()},write=True)['data']
  reviewed=call(client,'GET','/proposals/'+pending['proposalId'])['data'];assert reviewed['contract']==pending['contract'] and reviewed['snapshotHash']==pending['snapshotHash']
  approved=call(client,'POST','/proposals/'+pending['proposalId']+'/accept',{'snapshotHash':reviewed['snapshotHash'],'expectedEpoch':reviewed['stateEpoch'],'confirmAgreement':True},write=True)['data'];assert approved['status']=='APPROVED'
  return current_agreement()
 second_contract=change_plan(confirmed,change_request,200000,3,'예약 전날 자동 알림');assert second_contract['versionNo']==2 and second_contract['contract']['amountWon']==3207000 and second_contract['contract']['durationDays']==26
 second_request=additional_request(second_contract,'예약 당일 사장님에게 확인 알림을 추가해 주세요.')
 third_contract=change_plan(second_contract,second_request,50000,2,'사장님 예약 확인 알림');assert third_contract['versionNo']==3 and third_contract['contract']['amountWon']==3257000 and third_contract['contract']['durationDays']==28
 assert len(third_contract['decisions'])==2 and all(x['snapshotHash']==third_contract['snapshotHash'] for x in third_contract['decisions'])
 assert current_agreement()['versionNo']==3

 dashboard_checkpoint('CHANGED_CONTRACT',developer_code='DEVELOP_AND_DELIVER')
 # Carry the latest changed contract through a failed inspection and a new delivery.
 base=third_contract;amount_before=base['contract']['amountWon'];criteria=base['contract']['criteria']
 def create_delivery(previous=None,fixes=None):
  return call(developer,'POST',wp+'/deliveries',{'revisionId':base['revisionId'],'expectedEpoch':current_epoch(),'previousDeliveryId':previous,'releaseRef':'SYNTH-'+uuid.uuid4().hex[:8],'notes':'합성 실행 확인 · 실제 납품 사이트가 아닙니다.','artifacts':[{'label':'합성 검수 링크','url':'https://example.com/synthetic-review'}],'checks':[{'criterionId':str(c['id']),'result':'PASS','evidence':'합성 자체 확인 증빙'} for c in criteria],'corrections':fixes or []},write=True)['data']
 def proof(d):return {'revisionId':base['revisionId'],'expectedEpoch':current_epoch(),'expectedDeliveryHash':d['deliveryHash']}
 def start_review(d):
  submitted=call(developer,'POST','/deliveries/'+d['deliveryId']+'/submit',proof(d),write=True)['data']
  return call(developer,'POST','/deliveries/'+d['deliveryId']+'/request-review',proof(submitted),write=True)['data']
 def observe(i,bad=False):
  return call(client,'POST','/inspections/'+i['inspectionId']+'/observations',{'expectedVersion':i['rowVersion'],'expectedEpoch':current_epoch(),'observations':[{'criterionId':c['criterionId'],'result':'FAIL' if bad and n==0 else 'PASS','actualResult':'합성 확인: 계약 예상 결과와 다름' if bad and n==0 else '합성 확인: 계약 예상 결과와 같음','evidenceArtifactIds':[]} for n,c in enumerate(i['criteria'])]},write=True)['data']
 first=start_review(create_delivery());assert all(c['result']=='UNCHECKED' for c in first['criteria'])
 dashboard_checkpoint('INSPECTION_OPEN',client_code='INSPECT_DELIVERY')
 job=call(client,'POST','/inspections/'+first['inspectionId']+'/guides',{'expectedVersion':first['rowVersion'],'expectedEpoch':current_epoch(),'revisionId':base['revisionId'],'deliveryId':first['deliveryId'],'expectedEvidenceEpoch':0,'allowAiUse':True,'consentVersion':'review-guide-dev-v1'},write=True)['data']
 for _ in range(180):
  guide_result=call(client,'GET','/ai-runs/'+job['aiRunId'])['data']
  if guide_result['status'] in ['FAILED','SUCCEEDED','STALE']:break
  time.sleep(.2)
 else:raise AssertionError('Review guide worker did not finish')
 assert guide_result['status']=='SUCCEEDED' and guide_result['result']['overall_acceptance']=='NOT_DECIDED'
 failed=observe(first,True)
 dashboard_checkpoint('INSPECTION_FAILED',client_code='REQUEST_CORRECTION')
 fixed=call(client,'POST','/inspections/'+first['inspectionId']+'/changes-request',{'expectedVersion':failed['rowVersion'],'expectedEpoch':current_epoch(),'criterionIds':[failed['criteria'][0]['criterionId']],'message':'합성 확인: 계약대로 수정해 주세요.'},write=True)['data']
 dashboard_checkpoint('CORRECTION_REQUESTED',developer_code='REDELIVER')
 fix=fixed['correctionRequests'][0]
 second=start_review(create_delivery(first['deliveryId'],[{'criterionId':fix['criterionId'],'workRequestId':fix['workRequestId'],'correctionText':'계약 조건대로 수정했습니다.','verificationText':'동일한 검수 기준으로 확인했습니다.','evidenceArtifactIndex':0}]))
 assert all(c['result']=='UNCHECKED' for c in second['criteria']) and second['revisionId']==base['revisionId']
 assert second['delivery']['corrections'][0]['originInspectionId']==first['inspectionId']
 dashboard_checkpoint('REINSPECTION_OPEN',client_code='INSPECT_DELIVERY')
 job2=call(client,'POST','/inspections/'+second['inspectionId']+'/guides',{'expectedVersion':second['rowVersion'],'expectedEpoch':current_epoch(),'revisionId':base['revisionId'],'deliveryId':second['deliveryId'],'expectedEvidenceEpoch':0,'allowAiUse':True,'consentVersion':'review-guide-dev-v1'},write=True)['data'];guide2=wait_job(client,job2['aiRunId']);assert guide2['result']['execution_status']=='NOT_EXECUTED'
 passed=observe(second)
 accepted=call(client,'POST','/inspections/'+second['inspectionId']+'/accept',{'expectedVersion':passed['rowVersion'],'expectedEpoch':current_epoch(),'confirmAcceptance':True},write=True)['data']
 assert accepted['status']=='ACCEPTED' and call(client,'GET',wp)['data']['phase']=='REVIEW_ACCEPTED'
 dashboard_checkpoint('INSPECTION_ACCEPTED',client_code='START_SETTLEMENT')
 amount_after=current_agreement()['contract']['amountWon'];assert amount_after==amount_before and current_agreement()['snapshotHash']==base['snapshotHash']
 history=call(client,'GET',wp+'/inspections')['data']['items'];assert len(history)==2 and {i['status'] for i in history}=={'ACCEPTED','CHANGES_REQUESTED'}
 assert call(developer,'GET','/inspections/'+accepted['inspectionId'])['data']==accepted

 # The same accepted delivery and final contract become the settlement basis.
 settlement=call(client,'POST',wp+'/settlement',{'revisionId':base['revisionId'],'deliveryId':accepted['deliveryId'],'inspectionId':accepted['inspectionId'],'expectedAgreementHash':base['snapshotHash'],'expectedDeliveryHash':accepted['delivery']['deliveryHash'],'expectedInspectionVersion':accepted['rowVersion'],'expectedEpoch':current_epoch()},write=True)['data']
 dashboard_checkpoint('SETTLEMENT_OPEN',client_code='RECORD_PAYMENT')
 def finance_proof(s):return {'expectedVersion':s['rowVersion'],'expectedEpoch':s['stateEpoch'],'basisHash':s['basisHash']}
 call(client,'POST','/settlements/'+settlement['settlementId']+'/complete',{**finance_proof(settlement),'confirmComplete':True},write=True,expected_status=409)
 call(developer,'POST','/settlements/'+settlement['settlementId']+'/payments',{**finance_proof(settlement),'amountWon':amount_before,'paidOn':datetime.now(timezone(timedelta(hours=9))).date().isoformat(),'methodMemo':'합성 잘못된 역할 검사'},write=True,expected_status=403)
 call(client,'POST','/settlements/'+settlement['settlementId']+'/payments',{**finance_proof(settlement),'amountWon':amount_before+1,'paidOn':datetime.now(timezone(timedelta(hours=9))).date().isoformat(),'methodMemo':'합성 금액 초과 검사'},write=True,expected_status=400)
 paid=call(client,'POST','/settlements/'+settlement['settlementId']+'/payments',{**finance_proof(settlement),'amountWon':amount_before,'paidOn':datetime.now(timezone(timedelta(hours=9))).date().isoformat(),'methodMemo':'합성 실행 검증 · 실제 송금 없음'},write=True)['data']
 assert paid['receivedTotalWon']==0 and paid['pendingTotalWon']==amount_before
 dashboard_checkpoint('PAYMENT_RECORDED',developer_code='CONFIRM_RECEIPT')
 payment=paid['payments'][-1]
 disputed=call(developer,'POST','/payment-records/'+payment['paymentRecordId']+'/receipt',{**finance_proof(paid),'expectedPaymentVersion':payment['rowVersion'],'decision':'DISPUTE','reason':'합성 검증: 지급 날짜를 다시 확인해 주세요.'},write=True)['data'];assert disputed['receivedTotalWon']==0
 dashboard_checkpoint('PAYMENT_DISPUTED',client_code='CORRECT_PAYMENT')
 paid=call(client,'POST','/settlements/'+settlement['settlementId']+'/payments',{**finance_proof(disputed),'amountWon':amount_before,'paidOn':datetime.now(timezone(timedelta(hours=9))).date().isoformat(),'methodMemo':'합성 검증 · 지급 날짜 보완','supersedesRecordId':payment['paymentRecordId']},write=True)['data'];payment=paid['payments'][-1]
 dashboard_checkpoint('PAYMENT_REPLACED',developer_code='CONFIRM_RECEIPT')
 received=call(developer,'POST','/payment-records/'+payment['paymentRecordId']+'/receipt',{**finance_proof(paid),'expectedPaymentVersion':payment['rowVersion'],'decision':'CONFIRM'},write=True)['data']
 assert received['receivedTotalWon']==amount_before and received['remainingWon']==0
 dashboard_checkpoint('RECEIPT_CONFIRMED',client_code='COMPLETE_SETTLEMENT')
 settled=call(client,'POST','/settlements/'+settlement['settlementId']+'/complete',{**finance_proof(received),'confirmComplete':True},write=True)['data']
 dashboard_checkpoint('SETTLEMENT_COMPLETE',client_code='COMPLETE_PROJECT')
 completion=call(client,'POST',wp+'/completion',{**finance_proof(settled),'confirmComplete':True},write=True)['data']
 dashboard_checkpoint('PROJECT_COMPLETE',closed=True)
 assert completion==call(developer,'GET',wp+'/completion')['data']
 summary=completion['summary'];assert summary['finalAgreement']['snapshotHash']==base['snapshotHash'] and summary['settlement']['agreedTotalWon']==amount_before and summary['settlement']['receivedTotalWon']==amount_before
 assert len(summary['contracts'])==3 and len(summary['inspections'])==2 and len(summary['deliveries'])==2 and summary['automaticCorrectionFeeWon']==0
 assert summary['contracts'][0]['snapshotHash']==initial_confirmed['snapshotHash']
 assert any(r['kind']=='CHANGE' for r in summary['requests']) and all(r['status']=='DONE' for r in summary['requests'] if r['kind']=='CHANGE')
 assert any(r['kind']=='CORRECTION' and r['status']=='DONE' for r in summary['requests'])
 history=call(client,'GET',wp+'/inspections')['data']['items'];historical=next(i for i in history if i['inspectionId']==first['inspectionId']);assert historical['reviewDeadlineAt']==first['reviewDeadlineAt'],'HISTORICAL_INSPECTION_DEADLINE_CHANGED'
 assert call(client,'GET','/deliveries/'+accepted['deliveryId'])['data']['basisCurrent'],'COMPLETED_CURRENT_DELIVERY_MARKED_STALE'
 assert call(client,'GET',wp)['data']['phase']=='CLOSED_NORMAL'
 call(outsider,'GET',wp+'/completion',expected_status=404)
 call(client,'POST',wp+'/completion',{**finance_proof(settled),'confirmComplete':True},write=True,expected_status=409)
 call(client,'DELETE','/ai-runs/'+job['aiRunId']+'/consent',write=True)
 call(client,'DELETE','/ai-runs/'+change_run+'/consent',write=True)
 profile.update(expectedRowVersion=published['rowVersion'],matchingOptIn=False,isPublic=False,availableForNewWork=False);call(developer,'PUT','/members/me/profile',profile,write=True)
 call(client,'DELETE','/sessions/current',write=True);call(developer,'DELETE','/sessions/current',write=True)
 call(client,'GET',wp+'/completion',expected_status=401)
 report={'negative_checks':negative_checks,'status':'PASS','phase':'13' if entry=='DIRECT' else '10','database':'isolated ddalkkak_auth_test','classification':'SYNTHETIC_RUNTIME_SMOKE','http_events':events,'real_model_configured':False,'actual_model_calls':0,'ai_change_status':ai_result['status'],'confirmed_amounts':[3007000,3207000,3257000],'confirmed_duration_days':[23,26,28],'confirmed_versions':[1,2,3],'each_change_uses_latest_confirmed_base':True,'same_full_change_contract_dual_consent':True,'original_contract_hash_preserved':True,'synthetic_owner_id':owner,'synthetic_developer_id':dev,'synthetic_posting_id':posting_id,'synthetic_workspace_id':workspace_id,'settlement_completion':{'settlement_id':settlement['settlementId'],'payment_record_id':payment['paymentRecordId'],'completion_snapshot_hash':completion['snapshotHash'],'agreed_total_won':amount_before,'received_total_won':received['receivedTotalWon'],'contract_history_count':len(summary['contracts']),'inspection_history_count':len(summary['inspections']),'same_summary_for_both_parties':True,'actual_bank_transfers':0},'delivery_review':{'confirmed_revision_id':base['revisionId'],'contract_amount_before':amount_before,'contract_amount_after':amount_after,'inspection_ids':[first['inspectionId'],second['inspectionId']],'delivery_ids':[first['deliveryId'],second['deliveryId']],'same_final_contract_hash':True,'redelivery_observations_reset':True,'final_phase':'CLOSED_NORMAL','ai_guide_status':guide_result['status']},'cleanup':'ISOLATED_DATABASE_DISCARDED_BY_RUNNER'}
 fixture_dir.mkdir(parents=True,exist_ok=True);(fixture_dir/'completion.json').write_text(json.dumps(completion,ensure_ascii=False,indent=2)+'\n');report['http_event_count']=len(events);report['dashboard_checkpoints']=dashboard_checks;report['entry_route']=entry;report['consultation_to_posting_lineage']=entry=='PUBLIC';report['recommendation_invitation_application_lineage']=entry=='PUBLIC';report['comparison_clarification_contract_lineage']=entry=='PUBLIC';report['consultation_to_direct_invitation_contract_lineage']=entry=='DIRECT';return report
