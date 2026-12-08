"""Document native draft invitations without inventing a posting/application basis."""
from pathlib import Path
import json,copy,re,html
P=Path(__file__).resolve().parents[1];A=P/'docs/service-design-v3/API';d=json.loads((A/'openapi.json').read_text());s=d['components']['schemas'];ref=lambda n:{'$ref':'#/components/schemas/'+n};obj=lambda p,req=None:{'type':'object','properties':p,'required':list(p) if req is None else req,'additionalProperties':False};ident={'type':'string','pattern':'^[1-9][0-9]{0,18}$'};ver={'type':'integer','minimum':0};sha={'type':'string','pattern':'^[a-f0-9]{64}$'};dt={'type':'string','format':'date-time'};nullable=lambda x:{'anyOf':[x,{'type':'null'}]};txt=lambda n:{'type':'string','minLength':1,'maxLength':n}
s['DirectInvitationInput']=obj({'developerLoginId':txt(100),'expectedDraftVersion':{'type':'integer','minimum':1},'scopeHash':sha,'expiresAt':nullable(dt)},['developerLoginId','expectedDraftVersion','scopeHash']);s['DirectInvitationDecision']=obj({'snapshotHash':sha})
s['DirectInvitationView']=obj({'invitationId':ident,'kind':{'const':'DIRECT'},'senderId':ident,'recipientId':ident,'draftId':ident,'draftVersion':ver,'status':{'type':'string','enum':['PENDING','ACCEPTED','DECLINED','CANCELED','EXPIRED']},'expiresAt':dt,'snapshotHash':sha,'basisCurrent':{'type':'boolean'},'workspaceId':nullable(ident),'stateEpoch':nullable(ver),'draftSnapshot':ref('DraftView')})
s['DirectInvitationPage']=obj({'items':{'type':'array','items':ref('DirectInvitationView')},'nextCursor':nullable(ident)})
s['DirectContractItem']=obj({'draftItemId':txt(120),'text':txt(2000),'scopeType':{'type':'string','enum':['INCLUDED','EXCLUDED','DEFERRED']}})
s['DirectContractSave']=obj({'expectedEpoch':{'type':'integer','minimum':1},'expectedDraftVersion':nullable(ver),'amountWon':{'type':'integer','minimum':1,'maximum':999999999999999},'durationDays':{'type':'integer','minimum':1,'maximum':36500},'items':{'type':'array','minItems':1,'maxItems':50,'items':ref('DirectContractItem')}},['expectedEpoch','amountWon','durationDays','items'])
for name in ['AgreementSupplement','ContractDraftCreate']:
 for field in ['expectedApplicationVersion','postingRevisionId','applicationRevisionId']:
  if field in s[name]['required']:s[name]['required'].remove(field)
  current=s[name]['properties'][field]
  if 'anyOf' not in current:s[name]['properties'][field]=nullable(current)
 s[name]['description']='공고·지원서 경로는 기존 expectedApplicationVersion/postingRevisionId/applicationRevisionId가 모두 필수. 직접 초대 경로는 세 필드를 생략하고 expectedEpoch로 잠금 검사. 초대 원문은 수락 시 고정됩니다. ContractDraftCreate는 직접 초대에서 복사 용도만 허용하고 첫 저장은 direct-contract-draft 사용.'
# Direct rooms have no public application answer or posting item.
s['ContractDraftItem']['properties']['postingItemId']=nullable(ident)
s['ContractDraftItem']['properties']['originalAnswerState']={'type':'string','enum':['INCLUDED','EXCLUDED','DISCUSS','UNANSWERED',''],'description':'직접 초대는 공개 지원서 답변이 없으므로 빈 문자열. terms.basisFormat으로 직접 초대 여부를 판단하고 원본 지원서 상태 표시는 생략합니다.'}
# Actual DTO returns null public-basis IDs for native direct rooms.
for name,value in s.items():
 if 'properties' in value and {'baseAmountWon','applicationVersion','stateEpoch'}<=set(value['properties']):
  for field in ['postingRevisionId','applicationRevisionId']:
   if 'anyOf' not in value['properties'][field]:value['properties'][field]=nullable(value['properties'][field])
routes=[('post','/drafts/{draftId}/direct-invitations','아는 개발자에게 의뢰 초안 직접 초대','DirectInvitationInput','DirectInvitationView','201','의뢰자 본인. 정확한 개발자 로그인 ID·현재 초안 버전/해시. 기본48시간·미래 기한 직접 지정 가능. 비공개 프로필/AI 추천 동의 없이도 일반 회원끼리 초대 가능. 의뢰당 대기 초대1개. 공개 공고·지원서 생성 없음.'),('get','/invitations/{invitationId}','직접 초대와 원문 확인',None,'DirectInvitationView','200','초대 발신자·수신자만. 초대 당시 전체 의뢰·해시·기한·현재 유효 여부·수락 후 작업 공간 ID. 초안 변경/보관/공고 등록 시 이전 초대는 수락 불가. 만료 자동 승낙 없음.'),('get','/members/me/invitations','내 직접 초대 보낸함·받은함',None,'DirectInvitationPage','200','box=RECEIVED(기본)/SENT. cursor 양수, limit1~50. 공고 지원 요청 보관함은 /members/me/support-invitations로 별도 조회.'),('post','/invitations/{invitationId}/accept','직접 초대 수락·계약 협의 시작','DirectInvitationDecision','DirectInvitationView','200','초대받은 개발자·최신 유효 초안과 초대 원문 해시·미래 기한 확인. 작업 공간 NEGOTIATING/epoch1·양측 역할 생성. 원본 초안 잠금. 수락은 계약 확정이 아니며 공고·지원서·선정 요청을 만들지 않음.'),('post','/invitations/{invitationId}/decline','직접 초대 거절','DirectInvitationDecision','DirectInvitationView','200','초대받은 개발자만 유효 대기 초대 거절. 계약 협의 공간 생성 없음.'),('post','/invitations/{invitationId}/cancel','보낸 직접 초대 취소','DirectInvitationDecision','DirectInvitationView','200','발신 의뢰자만 유효 대기 초대 취소. 이미 수락한 초대 취소로 계약 공간을 지우지 않음.'),('put','/workspaces/{workspaceId}/direct-contract-draft','직접 초대 계약 초안 저장·조건 편집','DirectContractSave','ContractDraftView','200','직접 초대 계약의 의뢰자만. 초대 원문의 모든 항목을 고유 draftItemId로 포함/제외/미정 정리. 명시적 제안 금액·기간 전체 교체, 금액 누적 없음. 편집 시 기존 검수·지급 세부 조건 재보완 필요. 제출 후 변경은 기존 copy API로 새 초안 작성·이전 동의 무효. 양측 동일 계약본 동의 후 기존 변경/납품/검수/정산/완료 API 사용.')]
# Resolve canonical current contract draft schema from existing response.
response=d['paths']['/api/v1/workspaces/{workspaceId}/revisions/{revisionId}']['get']['responses']['200']['content']['application/json']['schema'];draft_schema=response['properties']['data']['$ref'].split('/')[-1]
routes=[tuple(draft_schema if v=='ContractDraftView' else v for v in row) for row in routes]
base=copy.deepcopy(d['paths']['/api/v1/postings/{postingId}/applications']['post'])
for method,short,title,inp,out,code,desc in routes:
 path='/api/v1'+short;o=copy.deepcopy(base);o.update(operationId=method+'_'+path.replace('/','_').replace('{','').replace('}',''),summary=title,description=desc,**{'x-implementation-status':'IMPLEMENTED_DIRECT_INVITATION_12','x-contract-level':'V3_TYPED','x-requirements':['FR-25']});o['security']=[{'SessionCookie':[]}] if method=='get' else [{'SessionCookie':[],'CsrfHeader':[]}];o['parameters']=[{'name':n,'in':'path','required':True,'schema':ident} for n in re.findall(r'{(\w+)}',path)];o.pop('requestBody',None)
 if method=='get' and short=='/members/me/invitations':o['parameters'] += [{'name':'box','in':'query','schema':{'type':'string','enum':['SENT','RECEIVED'],'default':'RECEIVED'}},{'name':'cursor','in':'query','schema':{'type':'integer','minimum':1}},{'name':'limit','in':'query','schema':{'type':'integer','minimum':1,'maximum':50,'default':20}}]
 if inp:o['requestBody']={'required':True,'content':{'application/json':{'schema':ref(inp)}}}
 if method!='get':o['parameters'].append({'name':'Idempotency-Key','in':'header','required':True,'schema':{'type':'string','pattern':'^[A-Za-z0-9._:-]{1,100}$'}})
 o['responses']={k:v for k,v in base['responses'].items() if k not in ['200','201','202']};o['responses'][code]={'description':'처리 완료','content':{'application/json':{'schema':obj({'data':ref(out),'meta':obj({'requestId':{'type':'string'}})})}}};d['paths'].setdefault(path,{})[method]=o
completion=d['paths']['/api/v1/workspaces/{workspaceId}/completion']['post']
completion_note='프로젝트 완료 시 양측이 승인한 변경 계약의 진행 중 요청을 DONE으로 정리하고 동일 상태를 완료 스냅샷에 보존합니다. 미합의 요청은 자동 승인하지 않습니다.'
if completion_note not in completion.get('description',''):completion['description']=completion.get('description','')+' '+completion_note
completion['x-verification']='DIRECT_AND_PUBLIC_FULL_FLOW_13'
(A/'openapi.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
cat=json.loads((A/'API_목록과_권한.json').read_text())
for method,short,title,inp,out,code,desc in routes:
 path='/api/v1'+short;row=next((x for x in cat['endpoints'] if x['path']==path and x['method']==method.upper()),None)
 if row is None:row={'method':method.upper(),'path':path};cat['endpoints'].append(row)
 row.update(summary=title,preconditions=desc,request={'schema':inp},response={'schema':out},implementation_status='IMPLEMENTED_DIRECT_INVITATION_12',idempotency_required=method!='get',transaction=True)
cat['total']=len(cat['endpoints']);(A/'API_목록과_권한.json').write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n')
ex=json.loads((A/'API_요청예시.json').read_text());ex=[x for x in ex if x.get('implementation_step')!='12'];examples={'DirectInvitationInput':{'developerLoginId':'synthetic_developer','expectedDraftVersion':3,'scopeHash':'a'*64},'DirectInvitationDecision':{'snapshotHash':'b'*64},'DirectContractSave':{'expectedEpoch':1,'amountWon':3000000,'durationDays':21,'items':[{'draftItemId':'00000000-0000-4000-8000-000000000001','text':'메뉴와 가격 표시','scopeType':'INCLUDED'}]}}
for name,body in examples.items():
 route=next(x for x in routes if x[3]==name);ex.append({'implementation_step':'12','is_synthetic':True,'method':route[0].upper(),'path':'/api/v1'+route[1],'body_schema':name,'body':body})
(A/'API_요청예시.json').write_text(json.dumps(ex,ensure_ascii=False,indent=2)+'\n')
tracepath=P/'docs/service-design-v3/요구사항_DB_API_추적표.json';trace=json.loads(tracepath.read_text())
for row in trace:
 if row['requirement_id']=='FR-25':
  row['implementation_status']='IMPLEMENTED_NEW_AGREEMENT_DIRECT_12';row['scope_note']='이번 구현: 의뢰자→개발자 직접 초대 후 신규 계약 협의. 기존 계약 등록 REGISTER_EXISTING 및 개발자 발신 초대는 후속.';row['tables']=sorted(set(row['tables'])|{'direct_invitation_bases'});row['apis']=[{'method':m.upper(),'path':p,'contract_level':o.get('x-contract-level','V3_TYPED')} for p,ops in d['paths'].items() for m,o in ops.items() if 'FR-25' in o.get('x-requirements',[])]
tracepath.write_text(json.dumps(trace,ensure_ascii=False,indent=2)+'\n')
p=P/'docs/planning-v2/requirements/요구사항명세서.json';req=json.loads(p.read_text())
for row in req['requirements']:
 if row['id']=='FR-25':row['implementation_status']='IMPLEMENTED_NEW_AGREEMENT_DIRECT_12';row['implementation_note']='의뢰 초안에서 정확한 개발자 로그인 ID로 초대, 기본48시간, 수락 시 계약 협의 공간 생성. 초대 원문 고정·최신 초안 검사·양측 같은 계약본 동의. 기존 공고 지원 경로 유지.'
p.write_text(json.dumps(req,ensure_ascii=False,indent=2)+'\n')
# Render a readable entry page; machine-readable schemas remain the authoritative reference.
e=html.escape;parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><title>딸깍 API 명세</title><style>body{font:15px/1.7 sans-serif;max-width:1100px;margin:30px auto;color:#24364f}article{padding:20px;border-bottom:1px solid #dce4f1}h1,h2{color:#244ec6}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5fb;padding:16px}</style><h1>딸깍 API 명세</h1><p>직접 초대 → 계약 협의 → 변경·납품·검수·정산·완료</p><a href="../../implementation/12_direct_invitation/API_사용법.txt">직접 초대 연결 방법</a> · <a href="openapi.json">OpenAPI</a>']
for path,ops in d['paths'].items():
 for method,o in ops.items():
  name=o.get('requestBody',{}).get('content',{}).get('application/json',{}).get('schema',{}).get('$ref','').split('/')[-1];parts.append('<article><small>'+e(o.get('x-implementation-status','설계'))+'</small><h2>'+e(o.get('summary',''))+'</h2><b>'+e(method.upper()+' '+path)+'</b><p>'+e(o.get('description',''))+'</p><details><summary>입력·응답</summary><pre>'+e(json.dumps({'input':s.get(name),'responses':o['responses']},ensure_ascii=False,indent=2))+'</pre></details></article>')
(A/'API명세서.html').write_text(''.join(parts)+'</html>');print({'direct_operations':len(routes),'total':cat['total']})
