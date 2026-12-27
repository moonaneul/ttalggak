"""Native development smoke using clearly labelled synthetic accounts; retains audit history."""
from pathlib import Path
from smoke_profile import publish_profile
import json,urllib.request,http.cookiejar,time,secrets,uuid
from datetime import datetime,timedelta,timezone
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1];m=LocalMySQL();db='ddalkkak_dev_v3';owner=None;dev=None;draft_id=None;posting_id=None;workspace_id=None;events=[]
password=secrets.token_urlsafe(28);prefix='qa_'+uuid.uuid4().hex[:10]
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
 draft=call(client,'POST','/drafts',{'title':'SYNTH_CHANGE_'+prefix,'brief':'합성 검증용 메뉴·예약 웹사이트 의뢰입니다.','items':[{'kind':'FEATURE','audience':'CUSTOMER','title':'메뉴 소개','text':'메뉴와 가격을 표시합니다.','state':'KNOWN'},{'kind':'CONDITION','audience':'OWNER','title':'예약 간격','text':'','state':'UNDECIDED'}],'budgetMode':'NEGOTIABLE','budgetAmountWon':None,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None},write=True)['data'];draft_id=int(draft['draftId'])
 posting=call(client,'POST','/postings',{'draftId':str(draft_id),'expectedDraftVersion':1,'recruitDeadline':(datetime.now(timezone.utc)+timedelta(days=10)).isoformat(),'confirmPublicContent':True},write=True)['data'];posting_id=int(posting['postingId']);pid=str(posting_id)
 proposal={'postingRevisionId':posting['postingRevisionId'],'quoteAmountWon':3000000,'durationDays':21,'availableStartDate':None,'answers':[{'itemId':posting['items'][0]['itemId'],'state':'INCLUDED','text':'메뉴와 가격 화면을 구현합니다.'}],'workPlan':'합성 실행 확인용 개발 계획입니다.','additionalCosts':'문자·서버 비용 별도.'}
 application=call(developer,'POST','/postings/'+pid+'/applications',proposal,write=True)['data'];aid=application['applicationId'];assert application['answers'][1]['state']=='UNANSWERED'
 basis={'postingRevisionId':posting['postingRevisionId'],'applicationRevisionId':application['applicationRevisionId']}
 question=call(client,'POST','/applications/'+aid+'/clarifications',{**basis,'expectedApplicationVersion':1,'itemId':posting['items'][1]['itemId'],'question':'예약 간격을 30분으로 정할 수 있나요?'},write=True)['data'];thread=question['thread']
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
 assert ai_result['status']=='FAILED' and ai_result['error']['code'] in ['MODEL_UNAVAILABLE','MODEL_NOT_CONFIGURED','AI_SERVICE_NOT_CONFIGURED']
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
 assert m.must_sql('SELECT snapshot_hash FROM agreement_revisions WHERE id='+initial_confirmed['revisionId'],database=db)==initial_confirmed['snapshotHash']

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
 job=call(client,'POST','/inspections/'+first['inspectionId']+'/guides',{'expectedVersion':first['rowVersion'],'expectedEpoch':current_epoch(),'revisionId':base['revisionId'],'deliveryId':first['deliveryId'],'expectedEvidenceEpoch':0,'allowAiUse':True,'consentVersion':'review-guide-dev-v1'},write=True)['data']
 for _ in range(180):
  guide_result=call(client,'GET','/ai-runs/'+job['aiRunId'])['data']
  if guide_result['status'] in ['FAILED','SUCCEEDED','STALE']:break
  time.sleep(.2)
 else:raise AssertionError('Review guide worker did not finish')
 assert guide_result['status']=='FAILED' and guide_result['error']['code'] in ['MODEL_UNAVAILABLE','MODEL_NOT_CONFIGURED','AI_SERVICE_NOT_CONFIGURED']
 failed=observe(first,True)
 fixed=call(client,'POST','/inspections/'+first['inspectionId']+'/changes-request',{'expectedVersion':failed['rowVersion'],'expectedEpoch':current_epoch(),'criterionIds':[failed['criteria'][0]['criterionId']],'message':'합성 확인: 계약대로 수정해 주세요.'},write=True)['data']
 fix=fixed['correctionRequests'][0]
 second=start_review(create_delivery(first['deliveryId'],[{'criterionId':fix['criterionId'],'workRequestId':fix['workRequestId'],'correctionText':'계약 조건대로 수정했습니다.','verificationText':'동일한 검수 기준으로 확인했습니다.','evidenceArtifactIndex':0}]))
 assert all(c['result']=='UNCHECKED' for c in second['criteria']) and second['revisionId']==base['revisionId']
 assert second['delivery']['corrections'][0]['originInspectionId']==first['inspectionId']
 passed=observe(second)
 accepted=call(client,'POST','/inspections/'+second['inspectionId']+'/accept',{'expectedVersion':passed['rowVersion'],'expectedEpoch':current_epoch(),'confirmAcceptance':True},write=True)['data']
 assert accepted['status']=='ACCEPTED' and call(client,'GET',wp)['data']['phase']=='REVIEW_ACCEPTED'
 amount_after=current_agreement()['contract']['amountWon'];assert amount_after==amount_before and current_agreement()['snapshotHash']==base['snapshotHash']
 history=call(client,'GET',wp+'/inspections')['data']['items'];assert len(history)==2 and {i['status'] for i in history}=={'ACCEPTED','CHANGES_REQUESTED'}
 assert call(developer,'GET','/inspections/'+accepted['inspectionId'])['data']==accepted

 # The same accepted delivery and final contract become the settlement basis.
 settlement=call(client,'POST',wp+'/settlement',{'revisionId':base['revisionId'],'deliveryId':accepted['deliveryId'],'inspectionId':accepted['inspectionId'],'expectedAgreementHash':base['snapshotHash'],'expectedDeliveryHash':accepted['delivery']['deliveryHash'],'expectedInspectionVersion':accepted['rowVersion'],'expectedEpoch':current_epoch()},write=True)['data']
 def finance_proof(s):return {'expectedVersion':s['rowVersion'],'expectedEpoch':s['stateEpoch'],'basisHash':s['basisHash']}
 paid=call(client,'POST','/settlements/'+settlement['settlementId']+'/payments',{**finance_proof(settlement),'amountWon':amount_before,'paidOn':datetime.now(timezone(timedelta(hours=9))).date().isoformat(),'methodMemo':'합성 실행 검증 · 실제 송금 없음'},write=True)['data']
 assert paid['receivedTotalWon']==0 and paid['pendingTotalWon']==amount_before
 payment=paid['payments'][-1]
 received=call(developer,'POST','/payment-records/'+payment['paymentRecordId']+'/receipt',{**finance_proof(paid),'expectedPaymentVersion':payment['rowVersion'],'decision':'CONFIRM'},write=True)['data']
 assert received['receivedTotalWon']==amount_before and received['remainingWon']==0
 settled=call(client,'POST','/settlements/'+settlement['settlementId']+'/complete',{**finance_proof(received),'confirmComplete':True},write=True)['data']
 completion=call(client,'POST',wp+'/completion',{**finance_proof(settled),'confirmComplete':True},write=True)['data']
 assert completion==call(developer,'GET',wp+'/completion')['data']
 summary=completion['summary'];assert summary['finalAgreement']['snapshotHash']==base['snapshotHash'] and summary['settlement']['agreedTotalWon']==amount_before and summary['settlement']['receivedTotalWon']==amount_before
 assert len(summary['contracts'])==3 and len(summary['inspections'])==2 and len(summary['deliveries'])==2 and summary['automaticCorrectionFeeWon']==0
 assert call(client,'GET',wp)['data']['phase']=='CLOSED_NORMAL'
 old_inspection=call(client,'GET','/inspections/'+first['inspectionId'])['data'];assert old_inspection['reviewDeadlineAt']==first['reviewDeadlineAt']
 assert call(client,'GET','/deliveries/'+accepted['deliveryId'])['data']['basisCurrent']
 call(client,'DELETE','/ai-runs/'+job['aiRunId']+'/consent',write=True)
 call(client,'DELETE','/ai-runs/'+change_run+'/consent',write=True)
 profile.update(expectedRowVersion=public_profile['rowVersion'],matchingOptIn=False,isPublic=False,availableForNewWork=False);call(developer,'PUT','/members/me/profile',profile,write=True)
 call(client,'DELETE','/sessions/current',write=True);call(developer,'DELETE','/sessions/current',write=True)
 report={'status':'PASS','phase':'10','database':db,'classification':'SYNTHETIC_RUNTIME_SMOKE','http_events':events,'real_model_configured':False,'actual_model_calls':0,'ai_change_failure_visible':ai_result['error']['code'],'confirmed_amounts':[3007000,3207000,3257000],'confirmed_duration_days':[23,26,28],'confirmed_versions':[1,2,3],'each_change_uses_latest_confirmed_base':True,'same_full_change_contract_dual_consent':True,'original_contract_hash_preserved':True,'synthetic_owner_id':owner,'synthetic_developer_id':dev,'synthetic_posting_id':posting_id,'synthetic_workspace_id':workspace_id,'settlement_completion':{'settlement_id':settlement['settlementId'],'payment_record_id':payment['paymentRecordId'],'completion_snapshot_hash':completion['snapshotHash'],'agreed_total_won':amount_before,'received_total_won':received['receivedTotalWon'],'contract_history_count':len(summary['contracts']),'inspection_history_count':len(summary['inspections']),'same_summary_for_both_parties':True,'actual_bank_transfers':0},'delivery_review':{'confirmed_revision_id':base['revisionId'],'contract_amount_before':amount_before,'contract_amount_after':amount_after,'inspection_ids':[first['inspectionId'],second['inspectionId']],'delivery_ids':[first['deliveryId'],second['deliveryId']],'same_final_contract_hash':True,'redelivery_observations_reset':True,'final_phase':'CLOSED_NORMAL','ai_guide_failure_visible':guide_result['error']['code']},'cleanup':'SYNTHETIC_ACCOUNTS_WITHDRAWN_WORKSPACE_MEMBERS_ARCHIVED_CONFIRMED_HISTORY_RETAINED'}
finally:
 if workspace_id is not None:
  assert m.must_sql('SELECT COUNT(*) FROM workspace_members WHERE workspace_id='+str(workspace_id)+' AND member_id='+str(owner),database=db)=='1'
  m.must_sql("UPDATE workspace_members SET archived_at=UTC_TIMESTAMP(6) WHERE workspace_id="+str(workspace_id)+";UPDATE selection_offers SET released_at=UTC_TIMESTAMP(6) WHERE id=(SELECT source_offer_id FROM workspaces WHERE id="+str(workspace_id)+")",database=db)
 if owner is not None:
  assert m.must_sql('SELECT login_id FROM members WHERE id='+str(owner),database=db)==prefix+'o'
  m.must_sql("START TRANSACTION;UPDATE postings SET is_restricted=1,status='CANCELED' WHERE owner_id="+str(owner)+";UPDATE invitations SET status='CANCELED',row_version=row_version+1 WHERE sender_id="+str(owner)+" AND status='PENDING';UPDATE project_drafts SET archived_at=UTC_TIMESTAMP(6),row_version=row_version+1 WHERE owner_id="+str(owner)+" AND archived_at IS NULL;UPDATE members SET status='WITHDRAWN',withdrawn_at=UTC_TIMESTAMP(6),auth_version=auth_version+1,nickname='SYNTH_"+str(owner)+"_계약확정확인' WHERE id="+str(owner)+";COMMIT;",database=db)
 if dev is not None:
  assert m.must_sql('SELECT login_id FROM members WHERE id='+str(dev),database=db)==prefix+'d'
  m.must_sql("START TRANSACTION;UPDATE applications SET status='CLOSED' WHERE applicant_id="+str(dev)+";UPDATE developer_profiles SET is_public=0,matching_opt_in=0,available_for_new_work=0,row_version=row_version+1 WHERE member_id="+str(dev)+";UPDATE members SET status='WITHDRAWN',withdrawn_at=UTC_TIMESTAMP(6),auth_version=auth_version+1,nickname='SYNTH_"+str(dev)+"_선택반영확인' WHERE id="+str(dev)+";COMMIT;",database=db)
after={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in legacy};assert before==after
report.update(legacy_table_count=len(legacy),legacy_row_counts_preserved=True,legacy_database_modified=False)
(P/'docs/implementation/10_integration/실행확인.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
