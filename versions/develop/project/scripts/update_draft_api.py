from pathlib import Path
import json,copy,html
P=Path(__file__).resolve().parents[1];A=P/'docs/service-design-v3/API';p=A/'openapi.json';d=json.loads(p.read_text());s=d['components']['schemas']
ref=lambda n:{'$ref':'#/components/schemas/'+n}
obj=lambda props,required=None:{'type':'object','properties':props,'required':list(props) if required is None else required,'additionalProperties':False}
nullable=lambda v:{'anyOf':[v,{'type':'null'}]}
string=lambda maximum,minimum=0:{'type':'string','minLength':minimum,'maxLength':maximum}
ident={'type':'string','pattern':'^[1-9][0-9]{0,18}$'}
version={'type':'integer','minimum':0}
item={'itemId':nullable(string(120,1)),'itemKey':nullable({'type':'string','pattern':'^[a-z][a-z0-9_-]{0,39}$'}),'kind':{'type':'string','enum':['FEATURE','CONDITION']},'audience':{'type':'string','enum':['CUSTOMER','OWNER','COMMON']},'title':string(160,1),'text':string(2000),'state':{'type':'string','enum':['KNOWN','UNDECIDED','EXCLUDED']}}
s['DraftItemInput']=obj(item,[k for k in item if k not in ['itemId','itemKey']]);newitem=copy.deepcopy(item);newitem['itemId']={'type':'null'};s['DraftNewItem']=obj(newitem,[k for k in newitem if k not in ['itemId','itemKey']])
viewitem=copy.deepcopy(item);viewitem['itemId']=string(120,1);viewitem['itemKey']={'type':'string','pattern':'^[a-z][a-z0-9_-]{0,39}$'};s['DraftItemView']=obj(viewitem)
fields={'expectedVersion':version,'title':string(160),'brief':string(4000),'items':{'type':'array','maxItems':50,'items':ref('DraftItemInput')},'budgetMode':{'type':'string','enum':['NEGOTIABLE','AMOUNT']},'budgetAmountWon':nullable({'type':'integer','minimum':1,'maximum':999999999999999}),'deadlineMode':{'type':'string','enum':['NEGOTIABLE','DATE']},'desiredCompletionDate':nullable({'type':'string','format':'date'})}
s['DraftInput']=obj(fields);create=copy.deepcopy(fields);create['expectedVersion']=nullable({'type':'integer','const':0});create['items']['items']=ref('DraftNewItem');s['DraftCreate']=obj(create,[k for k in create if k!='expectedVersion'])
s['DraftItemCommand']=obj({'expectedVersion':version,'item':ref('DraftItemInput')});s['DraftAddItem']=obj({'expectedVersion':version,'item':ref('DraftNewItem')})
viewfields={k:copy.deepcopy(v) for k,v in fields.items() if k!='expectedVersion'};viewfields['items']['items']=ref('DraftItemView');s['DraftView']=obj({'draftId':ident,**viewfields,'rowVersion':version,'scopeHash':{'type':'string','pattern':'^[0-9a-f]{64}$'},'archived':{'type':'boolean'},'editable':{'type':'boolean'}})
s['DraftSummary']=obj({'draftId':ident,'title':string(160),'rowVersion':version,'featureCount':{'type':'integer','minimum':0},'conditionCount':{'type':'integer','minimum':0},'archived':{'type':'boolean'},'editable':{'type':'boolean'}});s['DraftPage']=obj({'items':{'type':'array','items':ref('DraftSummary')},'nextCursor':nullable(ident)})
s['DraftArchived']=obj({'draftId':ident,'rowVersion':version,'archived':{'const':True}})
base=copy.deepcopy(d['paths']['/api/v1/members/me/profile']['put'])
routes=[('post','/api/v1/drafts','의뢰 초안 생성','DraftCreate','DraftView','본인 ACTIVE 일반회원. 제목/설명 빈 문자열도 임시 저장 가능. 초기 버전1. 항목 ID는 서버 발급.'),('get','/api/v1/drafts','내 초안 목록',None,'DraftPage','본인 초안만 ID 내림차순 커서 조회. 기본 보관 초안 제외. 본문을 목록에 노출하지 않음.'),('get','/api/v1/drafts/{draftId}','내 초안 조회',None,'DraftView','본인만 조회. 보관/공고 연결 여부와 rowVersion·scopeHash 반환.'),('patch','/api/v1/drafts/{draftId}','초안 전체 저장','DraftInput','DraftView','본인·공고 연결 전·보관 전·expectedVersion. 항목은 전체 대체이며 누락한 기존 항목은 삭제. 기존 itemId/키 유지, 새 항목 ID 발급. 예산/완료일과 협의 선택은 상호 배타.'),('delete','/api/v1/drafts/{draftId}','초안 보관',None,'DraftArchived','물리 삭제 없이 보관·버전 증가. If-Match는 현재 초안 버전. 같은 요청 키 재전송은 기존 보관 결과 반환.'),('post','/api/v1/drafts/{draftId}/items','기능·조건 항목 추가','DraftAddItem','DraftView','expectedVersion은 부모 초안 버전. 기능/조건과 확정/미정/제외 상태를 저장. ID와 미지정 키는 서버 발급.'),('patch','/api/v1/drafts/{draftId}/items/{itemId}','기능·조건 항목 수정','DraftItemCommand','DraftView','expectedVersion은 부모 초안 버전. 같은 항목 ID·키 유지, 전체 초안 버전 증가. 다른 초안 항목은 404.'),('delete','/api/v1/drafts/{draftId}/items/{itemId}','기능·조건 항목 삭제',None,'DraftView','If-Match는 현재 부모 초안 버전. 항목 삭제와 초안 버전 증가를 한 트랜잭션에서 처리.')]
for method,path,title,input,result,description in routes:
 old=d['paths'].setdefault(path,{}).get(method);x=copy.deepcopy(old or base);x.update(operationId=method+'_draft_'+path.replace('/','_').replace('{','').replace('}',''),summary=title,description=description,tags=['구현 완료 · 의뢰 초안'],**{'x-implementation-status':'IMPLEMENTED_DRAFT_03A','x-contract-level':'V3_TYPED','x-requirements':['FR-03']})
 # Use the existing requirement IDs assigned to drafts rather than inventing a new feature ID.
 x['x-requirements']=copy.deepcopy((old or d['paths']['/api/v1/drafts']['post']).get('x-requirements',['FR-03']))
 x['parameters']=[]
 for name in ['draftId','itemId']:
  if '{'+name+'}' in path:x['parameters'].append({'name':name,'in':'path','required':True,'schema':ident if name=='draftId' else string(120,1)})
 if method=='get':x['security']=[{'SessionCookie':[]}];x.pop('requestBody',None)
 else:
  x['security']=[{'SessionCookie':[],'CsrfHeader':[]}]
  x['parameters'].append({'name':'Idempotency-Key','in':'header','required':True,'schema':{'type':'string','minLength':1,'maxLength':100,'pattern':'^[A-Za-z0-9._:-]+$'},'description':'사용자 동작마다 새 키. 동일 키·동일 내용 재전송은 저장 결과, 변경은409. 24h 경과 키는 재실행 없이 만료.'})
 if method=='delete':x['parameters'].append({'name':'If-Match','in':'header','required':True,'schema':{'type':'string','pattern':'^"(0|[1-9][0-9]{0,18})"$'}})
 if path=='/api/v1/drafts' and method=='get':x['parameters']=[{'name':'includeArchived','in':'query','schema':{'type':'boolean','default':False}},{'name':'cursor','in':'query','schema':ident},{'name':'limit','in':'query','schema':{'type':'integer','minimum':1,'maximum':50,'default':20}}]
 if input:x['requestBody']={'required':True,'content':{'application/json':{'schema':ref(input)}}}
 else:x.pop('requestBody',None)
 x['responses']['200']['description']='처리 완료';x['responses']['200']['content']['application/json']['schema']=obj({'data':ref(result),'meta':obj({'requestId':{'type':'string'}})})
 x['responses']['409']['description']='STALE_REVISION / IDEMPOTENCY_CONFLICT / IDEMPOTENCY_EXPIRED / DRAFT_NOT_EDITABLE / DRAFT_CONTENT_UNSUPPORTED';x['responses']['503']['description']='DATABASE_UNAVAILABLE'
 d['paths'][path][method]=x
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
p=A/'API_목록과_권한.json';cat=json.loads(p.read_text())
for method,path,title,input,result,description in routes:
 row=next((r for r in cat['endpoints'] if r['method']==method.upper() and r['path']==path),None)
 if row is None:row={'method':method.upper(),'path':path};cat['endpoints'].append(row)
 row.update(summary=title,actor='본인 일반회원',preconditions=description,request={'schema':input},response={'schema':result},implementation_status='IMPLEMENTED_DRAFT_03A')
cat['total']=len(cat['endpoints']);p.write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n')
p=A/'API_요청예시.json';examples=json.loads(p.read_text());examples=[r for r in examples if r.get('implementation_step')!='03A']
body={'title':'레스토랑 메뉴·예약 사이트','brief':'손님이 메뉴를 보고 예약하는 웹사이트를 만들고 싶습니다.','items':[{'kind':'FEATURE','audience':'CUSTOMER','title':'메뉴 소개','text':'메뉴와 가격·품절 여부를 보여 줍니다.','state':'KNOWN'},{'kind':'CONDITION','audience':'CUSTOMER','title':'취소 가능 시간','text':'','state':'UNDECIDED'}],'budgetMode':'NEGOTIABLE','budgetAmountWon':None,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None}
examples.append({'implementation_step':'03A','is_synthetic':True,'method':'POST','path':'/api/v1/drafts','body_schema':'DraftCreate','headers':{'X-CSRF-TOKEN':'<session-csrf>','Idempotency-Key':'<new-action-key>'},'body':body});p.write_text(json.dumps(examples,ensure_ascii=False,indent=2)+'\n')
# Render the current specification, including implemented vs future routes.
e=html.escape;parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>딸깍 API 명세</title><style>body{font:15px/1.6 -apple-system,sans-serif;color:#23334f;max-width:1100px;margin:35px auto;padding:20px}h1,h2{color:#244fd4}article{border:1px solid #dbe3f0;border-radius:9px;margin:13px 0;padding:16px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f5fb;padding:15px;font-size:13px}a{color:#244fd4}.status{background:#edf3ff;padding:5px 8px;border-radius:5px}summary{cursor:pointer}input{font:inherit;padding:10px;width:100%;box-sizing:border-box}</style><h1>딸깍 API 명세</h1><p><a href="openapi.json">OpenAPI 원본</a> · <a href="../../implementation/03_draft/API_사용법.txt">초안 API 사용법</a></p><p>로그인·프로필에 이어 의뢰 초안 8개 동작을 구현했습니다. AI 상담 실행·결과 반영 API는 후속 단계입니다.</p><input id="q" aria-label="API 검색" placeholder="경로·기능·구현 상태 검색"><p id="count"></p>']
for path,ops in d['paths'].items():
 for method,x in ops.items():
  inp=x.get('requestBody',{}).get('content',{}).get('application/json',{}).get('schema',{});name=inp.get('$ref','').split('/')[-1];schema=s.get(name,inp)
  parts+=['<article><span class="status">'+e(x.get('x-implementation-status','설계'))+'</span><p><b>'+e(method.upper()+' '+path)+'</b></p><h2>'+e(x.get('summary',''))+'</h2><p>'+e(x.get('description',''))+'</p>']
  for label,value in [('헤더·매개변수',x.get('parameters',[])),('입력 '+name,schema),('응답·오류',x.get('responses',{}))]:
   if value:parts+=['<details><summary>'+e(label)+'</summary><pre>'+e(json.dumps(value,ensure_ascii=False,indent=2))+'</pre></details>']
  parts+=['</article>']
parts+=['<script>const q=document.getElementById("q"),cards=[...document.querySelectorAll("article")];q.oninput=()=>{const v=q.value.toLowerCase();cards.forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(v));document.getElementById("count").textContent=cards.filter(x=>!x.hidden).length+"개 동작";};q.oninput();</script></html>'];(A/'API명세서.html').write_text(''.join(parts))
print({'draft_operations':len(routes),'all_operations':sum(len(x) for x in d['paths'].values())})
