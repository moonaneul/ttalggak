from pathlib import Path
import json,copy,html,re
P=Path(__file__).resolve().parents[1];A=P/'docs/service-design-v3/API';d=json.loads((A/'openapi.json').read_text());s=d['components']['schemas']
ref=lambda n:{'$ref':'#/components/schemas/'+n}
obj=lambda props,required=None:{'type':'object','properties':props,'required':list(props) if required is None else required,'additionalProperties':False}
ident={'type':'string','pattern':'^[1-9][0-9]{0,18}$'};ver={'type':'integer','minimum':0};txt=lambda n:{'type':'string','minLength':1,'maxLength':n};nullable=lambda v:{'anyOf':[v,{'type':'null'}]};money={'type':'integer','minimum':0,'maximum':999999999999999};days={'type':'integer','minimum':0,'maximum':2147483647}
basis={'expectedApplicationVersion':ver,'postingRevisionId':ident,'applicationRevisionId':ident}
s['SelectionOfferInput']=obj({**basis,'applicationId':ident,'expectedPostingVersion':ver,'expiresAt':{'type':'string','format':'date-time'}})
s['SelectionAccept']=obj(basis)
s['SelectionOfferView']=obj({'offerId':ident,'postingId':ident,'applicationId':ident,'postingRevisionId':ident,'applicationRevisionId':ident,'status':{'enum':['PENDING','ACCEPTED','DECLINED','CANCELED','EXPIRED']},'expiresAt':{'type':'string','format':'date-time'},'workspaceId':nullable(ident),'basisCurrent':{'type':'boolean'},'currentApplicationVersion':ver})
s['ContractDraftCreate']=obj({**basis,'expectedEpoch':ver})
s['ContractConditionSelection']=obj({'replyId':ident,'expectedThreadVersion':ver,'finalText':txt(4000),'scopeType':{'enum':['INCLUDED','EXCLUDED','DEFERRED']}})
s['ClarificationApply']=obj({**basis,'candidateRevisionId':ident,'expectedDraftVersion':ver,'expectedEpoch':ver,'selections':{'type':'array','maxItems':50,'items':ref('ContractConditionSelection')}})
s['ContractDraftItem']=obj({'requirementId':ident,'postingItemId':ident,'title':txt(160),'text':txt(4000),'scopeType':{'enum':['INCLUDED','EXCLUDED','DEFERRED']},'originalAnswerState':{'enum':['INCLUDED','EXCLUDED','DISCUSS','UNANSWERED']},'threadId':nullable(ident),'replyId':nullable(ident),'additionalAmountWon':money,'additionalDays':days})
s['ContractDraftView']=obj({'workspaceId':ident,'revisionId':ident,'status':{'enum':['DRAFT','FROZEN','CONFIRMED']},'rowVersion':ver,'stateEpoch':ver,'postingRevisionId':ident,'applicationRevisionId':ident,'applicationVersion':ver,'basisCurrent':{'type':'boolean'},'baseAmountWon':money,'totalAmountWon':money,'baseDurationDays':days,'durationDays':days,'snapshotHash':{'type':'string','pattern':'^[a-f0-9]{64}$'},'terms':{'type':'object','additionalProperties':True},'items':{'type':'array','items':ref('ContractDraftItem')}})
routes=[('post','/api/v1/postings/{postingId}/selection-offers','개발자 선정 요청','SelectionOfferInput','SelectionOfferView','사장님만 현재 SUBMITTED 지원서·OPEN/EXPIRED 공고로 요청. 미래 응답 기한 직접 지정. 공고별 활성 선정은1개. 지원 요청48시간과 별도 단계.'),('get','/api/v1/selection-offers/{offerId}','선정 요청 조회',None,'SelectionOfferView','당사자만 현재 상태·원공고/지원서 버전·기한·작업 공간 조회. 기한 경과는 EXPIRED, 자동 수락 없음.'),('post','/api/v1/selection-offers/{offerId}/accept','개발자 선정 수락','SelectionAccept','SelectionOfferView','해당 개발자만 최신 공고·지원서 버전으로 명시적 수락. 선정 ACCEPTED·지원서 ACCEPTED·공고 MATCHED·두 당사자 작업 공간 생성을 원자 처리. 계약 동의와 별도.'),('post','/api/v1/selection-offers/{offerId}/decline','개발자 선정 거절',None,'SelectionOfferView','해당 개발자만 유효 대기 요청 거절. 활성 슬롯 해제.'),('post','/api/v1/selection-offers/{offerId}/cancel','사장님 선정 취소',None,'SelectionOfferView','요청한 사장님만 유효 대기 요청 취소. 수락된 선정의 해제는 별도 계약 종료 절차.'),('post','/api/v1/workspaces/{workspaceId}/revisions','제출 지원서로 최초 계약 초안 생성','ContractDraftCreate','ContractDraftView','선정 수락한 작업 공간의 사장님·최신 공고/지원서/검토 버전·stateEpoch 검사. 원견적·기간을 기준으로 모든 공고 항목과 출처 생성. 미정/미답변 DEFERRED, 자동 계약 확정 없음.'),('get','/api/v1/workspaces/{workspaceId}/revisions/{revisionId}','계약 초안과 선택 출처 조회',None,'ContractDraftView','작업 공간 당사자만 금액·기간·현재 기준 여부·선택 답변 출처 조회. 새 답변/취소/개정이 있으면 basisCurrent=false.'),('post','/api/v1/workspaces/{workspaceId}/clarification-applications','선택한 조건 전체를 계약 초안에 반영','ClarificationApply','ContractDraftView','사장님·NEGOTIATING·현재 DRAFT·공고/지원서/행 버전·답변별 최신 순번/질문 버전·stateEpoch 검사. selections는 전체 선택 집합이며 빈 배열은 선택 해제. 같은 공고 항목1개만. 원견적+선택한 최신 추가분 합으로 재계산, 이전 추가분에 누적하지 않음. 미선택은 원조건으로 복구. 원지원서·답변 보존, 출처/감사 이력·해시 저장. 계약 확정/동의는 다음 단계.')]
base=copy.deepcopy(d['paths']['/api/v1/applications/{applicationId}/clarifications']['post'])
for method,path,title,inp,out,desc in routes:
 old=d['paths'].get(path,{}).get(method,base);x=copy.deepcopy(old);x.update(summary=title,description=desc,**{'x-implementation-status':'IMPLEMENTED_CONTRACT_DRAFT_05B','x-contract-level':'V3_TYPED'});x['parameters']=[];x['security']=[{'SessionCookie':[]}] if method=='get' else [{'SessionCookie':[],'CsrfHeader':[]}]
 for name in ['postingId','offerId','workspaceId','revisionId']:
  if '{'+name+'}' in path:x['parameters'].append({'name':name,'in':'path','required':True,'schema':ident})
 if method!='get':x['parameters'].append({'name':'Idempotency-Key','in':'header','required':True,'schema':{'type':'string','minLength':1,'maxLength':100,'pattern':'^[A-Za-z0-9._:-]+$'}})
 x.pop('requestBody',None)
 if inp:x['requestBody']={'required':True,'content':{'application/json':{'schema':ref(inp)}}}
 status='201' if inp in ['SelectionOfferInput','ContractDraftCreate'] else '200'
 x['responses']={k:v for k,v in base['responses'].items() if k not in ['200','201','202','413','429']};x['responses']['409']['description']='STALE_REVISION / STATE_CONFLICT / IDEMPOTENCY_CONFLICT'
 x['responses'][status]={'description':'저장 완료','content':{'application/json':{'schema':obj({'data':ref(out),'meta':obj({'requestId':{'type':'string'}})})}}}
 if status=='201':x['responses'][status]['headers']={'Location':{'schema':{'type':'string'}}}
 d['paths'].setdefault(path,{})[method]=x
(A/'openapi.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
cat=json.loads((A/'API_목록과_권한.json').read_text())
for method,path,title,inp,out,desc in routes:
 row=next(r for r in cat['endpoints'] if r['method']==method.upper() and r['path']==path);row.update(summary=title,preconditions=desc,request={'schema':inp},response={'schema':out},implementation_status='IMPLEMENTED_CONTRACT_DRAFT_05B')
(A/'API_목록과_권한.json').write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n')
ex=json.loads((A/'API_요청예시.json').read_text());paths={r[1] for r in routes};ex=[x for x in ex if x.get('path') not in paths and x.get('body_schema') not in ['ClarificationApply','SelectionOfferInput','SelectionAccept','ContractDraftCreate','LegacyInput30'] and not re.fullmatch(r'/api/v1/workspaces/[0-9]+/revisions',x.get('path',''))]
b={'expectedApplicationVersion':3,'postingRevisionId':'123','applicationRevisionId':'456'}
for schema,body in [('SelectionOfferInput',{**b,'applicationId':'25','expectedPostingVersion':1,'expiresAt':'2026-12-09T10:00:00Z'}),('SelectionAccept',b),('ContractDraftCreate',{**b,'expectedEpoch':1}),('ClarificationApply',{**b,'candidateRevisionId':'45','expectedDraftVersion':1,'expectedEpoch':2,'selections':[{'replyId':'567','expectedThreadVersion':2,'finalText':'예약 간격30분과 사장님 승인','scopeType':'INCLUDED'}]})]:
 route=next(r for r in routes if r[3]==schema);ex.append({'implementation_step':'05B','is_synthetic':True,'method':route[0].upper(),'path':route[1],'body_schema':schema,'body':body})
(A/'API_요청예시.json').write_text(json.dumps(ex,ensure_ascii=False,indent=2)+'\n')
e=html.escape;parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><title>딸깍 API 명세</title><style>body{font:15px/1.7 sans-serif;max-width:1100px;margin:30px auto;color:#24364f}article{padding:20px;border-bottom:1px solid #dce4f1}h1,h2{color:#244ec6}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5fb;padding:16px}</style><h1>딸깍 API 명세</h1><p>선정 수락·협의 조건의 계약 초안 반영까지 구현.</p><a href="../../implementation/05_contract_draft/API_사용법.txt">계약 초안 사용법</a> · <a href="openapi.json">OpenAPI</a>']
for path,ops in d['paths'].items():
 for method,x in ops.items():
  name=x.get('requestBody',{}).get('content',{}).get('application/json',{}).get('schema',{}).get('$ref','').split('/')[-1];parts.append('<article><small>'+e(x.get('x-implementation-status','설계'))+'</small><h2>'+e(x.get('summary',''))+'</h2><b>'+e(method.upper()+' '+path)+'</b><p>'+e(x.get('description',''))+'</p><details><summary>입력·응답</summary><pre>'+e(json.dumps({'input':s.get(name),'responses':x['responses']},ensure_ascii=False,indent=2))+'</pre></details></article>')
(A/'API명세서.html').write_text(''.join(parts)+'</html>');print({'implemented_contract_draft_operations':8,'total':cat['total']})
