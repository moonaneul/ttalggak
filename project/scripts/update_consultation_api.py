from pathlib import Path
import json,copy,html
P=Path(__file__).resolve().parents[1];A=P/'docs/service-design-v3/API'
d=json.loads((A/'openapi.json').read_text());s=d['components']['schemas']
ref=lambda n:{'$ref':'#/components/schemas/'+n}
obj=lambda p:{'type':'object','properties':p,'required':list(p),'additionalProperties':False}
s['ConsultationStart']=obj({'expectedVersion':{'type':'integer','minimum':0},'allowAiUse':{'const':True},'consentVersion':{'type':'string','minLength':1,'maxLength':40}})
s['ConsultationPolicy']=obj({'version':{'type':'string'},'content':{'type':'string'},'sha256':{'type':'string','pattern':'^[0-9a-f]{64}$'},'developmentDraft':{'type':'boolean'}})
s['ConsultationPage']=obj({'items':{'type':'array','items':ref('AiJobView')},'nextCursor':{'anyOf':[{'type':'string'},{'type':'null'}]}})
s['ConsultationRevoked']=obj({'aiRunId':{'type':'string'},'consentRevoked':{'const':True},'status':{'type':'string'}})
routes=[('get','/api/v1/ai-consultation-policy','AI 상담 사용 안내',None,'ConsultationPolicy','개발용 동의 안내의 버전·본문·해시. 현재 버전 확인 후 명시적으로 동의한다.'),('post','/api/v1/drafts/{draftId}/consultations','AI 상담 시작','ConsultationStart','AiJobView','본인 ACTIVE 계정·현재 초안 버전·명시적 동의. 요청 스냅샷을 저장하고202 반환. 진행 중 중복 상담409, 일일 한도429.'),('get','/api/v1/drafts/{draftId}/consultations','내 초안 상담 이력',None,'ConsultationPage','본인만 ID 내림차순 조회. limit1~50 기본20, cursor는 이전 페이지 nextCursor.'),('get','/api/v1/ai-runs/{aiRunId}','AI 상담 상태·결과 조회',None,'AiJobResultView','현재 구현은 CONSULT 작업만 조회. PENDING/RUNNING/SUCCEEDED/FAILED/STALE. 초안 변경·동의 철회 시 결과를 숨긴다. 다른 AI 작업은 설계 단계.'),('delete','/api/v1/ai-runs/{aiRunId}/consent','이 상담의 AI 사용 동의 철회',None,'ConsultationRevoked','본인의 상담별 동의 철회 이력을 추가한다. 이전 결과 사용을 막는다. 이미 전송된 외부 요청 취소/삭제를 보장하지 않는다.')]
base=copy.deepcopy(d['paths']['/api/v1/drafts']['post'])
for method,path,title,inp,out,desc in routes:
 x=copy.deepcopy(base);x.update(summary=title,description=desc,operationId=method+'_'+path.replace('/','_').replace('{','').replace('}',''),tags=['구현 완료 · AI 상담'],**{'x-implementation-status':'IMPLEMENTED_CONSULT_03B'})
 x['parameters']=[]
 for name in ('draftId','aiRunId'):
  if '{'+name+'}' in path:x['parameters'].append({'name':name,'in':'path','required':True,'schema':{'type':'string','pattern':'^[1-9][0-9]{0,18}$'}})
 if method=='get':x['security']=[{'SessionCookie':[]}]
 else:
  x['security']=[{'SessionCookie':[],'CsrfHeader':[]}];x['parameters'].append({'name':'Idempotency-Key','in':'header','required':True,'schema':{'type':'string','minLength':1,'maxLength':100}})
 if path.endswith('/consultations') and method=='get':x['parameters'] += [{'name':'cursor','in':'query','schema':{'type':'integer','minimum':1}},{'name':'limit','in':'query','schema':{'type':'integer','minimum':1,'maximum':50,'default':20}}]
 x.pop('requestBody',None)
 if inp:x['requestBody']={'required':True,'content':{'application/json':{'schema':ref(inp)}}}
 response=copy.deepcopy(base['responses']['200']);response['content']['application/json']['schema']=obj({'data':ref(out),'meta':obj({'requestId':{'type':'string'}})});response['description']='상담 접수' if method=='post' else '처리 완료'
 x['responses']={k:v for k,v in base['responses'].items() if k!='200'};x['responses']['202' if method=='post' else '200']=response
 if method=='post':x['responses']['429']={'description':'RATE_LIMITED: 일일 상담 요청 한도 초과'};x['responses']['202']['headers']={'Location':{'description':'작업 결과 조회 URL','schema':{'type':'string'}}}
 d['paths'].setdefault(path,{})[method]=x
(A/'openapi.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
cat=json.loads((A/'API_목록과_권한.json').read_text())
for method,path,title,inp,out,desc in routes:
 row=next((r for r in cat['endpoints'] if r['method']==method.upper() and r['path']==path),None)
 if row is None:row={'method':method.upper(),'path':path};cat['endpoints'].append(row)
 row.update(summary=title,actor='본인 일반회원',preconditions=desc,request={'schema':inp},response={'schema':out},implementation_status='IMPLEMENTED_CONSULT_03B')
cat['total']=len(cat['endpoints']);(A/'API_목록과_권한.json').write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n')
ex=json.loads((A/'API_요청예시.json').read_text());ex=[r for r in ex if r.get('implementation_step')!='03B']
# Update the original design example as well: every consultation start now needs policy version.
for r in ex:
 if r.get('method')=='POST' and r.get('path','').endswith('/consultations'):
  r['body_schema']='ConsultationStart';r['body']={'expectedVersion':1,'allowAiUse':True,'consentVersion':'consult-dev-v1'}
ex.append({'implementation_step':'03B','is_synthetic':True,'method':'POST','path':'/api/v1/drafts/{draftId}/consultations','body_schema':'ConsultationStart','headers':{'X-CSRF-TOKEN':'<session-csrf>','Idempotency-Key':'<new-action-key>'},'body':{'expectedVersion':1,'allowAiUse':True,'consentVersion':'consult-dev-v1'}})
(A/'API_요청예시.json').write_text(json.dumps(ex,ensure_ascii=False,indent=2)+'\n')
e=html.escape;parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><title>딸깍 API 명세</title><style>body{font:15px/1.6 -apple-system,sans-serif;color:#23334f;max-width:1050px;margin:35px auto;padding:20px}article{border:1px solid #dbe3f0;border-radius:9px;margin:13px 0;padding:16px}h1,h2{color:#244fd4}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f5fb;padding:15px;font-size:12px}</style><h1>딸깍 API 명세</h1><p>상담 접수·이력·결과 조회·동의 철회까지 구현. 실제 모델과 질문 답변·선택 반영은 별도 단계.</p><p><a href="../../implementation/03_consultation/API_사용법.txt">상담 사용법</a> · <a href="openapi.json">OpenAPI</a></p>']
for path,ops in d['paths'].items():
 for method,x in ops.items():parts+=['<article><small>'+e(x.get('x-implementation-status','설계'))+'</small><h2>'+e(x.get('summary',''))+'</h2><b>'+e(method.upper()+' '+path)+'</b><p>'+e(x.get('description',''))+'</p><details><summary>입력·응답 규격</summary><pre>'+e(json.dumps(x,ensure_ascii=False,indent=2))+'</pre></details></article>']
(A/'API명세서.html').write_text(''.join(parts)+'</html>');print({'consult_operations':5,'total':cat['total']})
