from pathlib import Path
import json,copy,html
P=Path(__file__).resolve().parents[1];A=P/'docs/service-design-v3/API';d=json.loads((A/'openapi.json').read_text());s=d['components']['schemas']
ref=lambda n:{'$ref':'#/components/schemas/'+n}
obj=lambda p:{'type':'object','properties':p,'required':list(p),'additionalProperties':False}
string={'type':'string'};ident={'type':'string','pattern':'^[1-9][0-9]{0,18}$'};nullable=lambda p:{'anyOf':[p,{'type':'null'}]}
s['PostPublish']['properties']['draftId']=ident
item=copy.deepcopy(s['DraftItemView']);s['PostingItem']=item
properties={'postingId':ident,'postingRevisionId':ident,'revisionNo':{'type':'integer','minimum':1},'rowVersion':{'type':'integer','minimum':0},'status':{'type':'string','enum':['DRAFT','OPEN','EXPIRED','PAUSED','MATCHED','CANCELED']},'ownerNickname':string,'title':string,'brief':string,'serviceType':{'const':'WEB'},'developmentType':{'const':'NEW'},'items':{'type':'array','items':ref('PostingItem')},'budgetMode':{'type':'string','enum':['NEGOTIABLE','AMOUNT']},'budgetAmountWon':nullable({'type':'integer','minimum':1,'maximum':999999999999999}),'deadlineMode':{'type':'string','enum':['NEGOTIABLE','DATE']},'desiredCompletionDate':nullable({'type':'string','format':'date'}),'recruitDeadline':{'type':'string','format':'date-time'},'snapshotHash':{'type':'string','pattern':'^[0-9a-f]{64}$'},'matchingRoutes':{'type':'array','items':{'enum':['DIRECT_APPLICATION','AI_RECOMMENDATION_INVITE','DIRECT_INVITE']}}}
s['PostingDetail']=obj(properties);s['PostingSummary']=obj({k:v for k,v in properties.items() if k in ['postingId','postingRevisionId','title','status','budgetMode','budgetAmountWon','deadlineMode','desiredCompletionDate','recruitDeadline']});s['PostingPage']=obj({'items':{'type':'array','items':ref('PostingSummary')},'nextCursor':nullable(ident)})
routes=[('post','/api/v1/postings','초안을 공고로 게시','PostPublish','PostingDetail','본인 ACTIVE·현재 초안 버전·공개 확인·미래 모집 마감. 초안 기능/조건·예산·희망일을 불변 버전으로 고정. 상담 원문/답변 제외. 중복 게시 방지. 등록만으로 추천/지원 자동 생성 없음.'),('get','/api/v1/postings','모집 중인 공고 검색',None,'PostingPage','공개 제한/만료/모집 종료/이용 제한 의뢰인 제외. 제목·본문·제외하지 않은 항목을 일반 문자 검색. ID 내림차순 커서.'),('get','/api/v1/postings/{postingId}','공개 공고 상세',None,'PostingDetail','공고 항목 DB ID·키·원 상태와 고정 버전/해시 반환. 제한 공고/탈퇴 의뢰인404. 마감 후 상세는 EXPIRED.'),('get','/api/v1/members/me/postings','내 공고 목록',None,'PostingPage','본인 공고의 현재 상태를 최신순 ID 커서로 조회.')]
base=copy.deepcopy(d['paths']['/api/v1/postings']['post']);cat=json.loads((A/'API_목록과_권한.json').read_text())
for method,path,title,inp,out,desc in routes:
 x=copy.deepcopy(d['paths'].get(path,{}).get(method,base));x.update(summary=title,description=desc,operationId=method+'_'+path.replace('/','_').replace('{','').replace('}',''),**{'x-implementation-status':'IMPLEMENTED_POSTING_04A','x-contract-level':'V3_TYPED','x-requirements':['FR-04']});x['security']=[] if method=='get' and '/members/me/' not in path else [{'SessionCookie':[]}] if method=='get' else [{'SessionCookie':[],'CsrfHeader':[]}];x['parameters']=[]
 if '{postingId}' in path:x['parameters'].append({'name':'postingId','in':'path','required':True,'schema':ident})
 if method=='get' and '{postingId}' not in path:
  x['parameters'] += [{'name':'cursor','in':'query','schema':{'type':'integer','minimum':1}},{'name':'limit','in':'query','schema':{'type':'integer','minimum':1,'maximum':50,'default':20}}]
  if path=='/api/v1/postings':x['parameters'].append({'name':'q','in':'query','schema':{'type':'string','maxLength':100}})
 if method=='post':x['parameters'].append({'name':'Idempotency-Key','in':'header','required':True,'schema':{'type':'string','minLength':1,'maxLength':100,'pattern':'^[A-Za-z0-9._:-]+$'}})
 x.pop('requestBody',None)
 if inp:x['requestBody']={'required':True,'content':{'application/json':{'schema':ref(inp)}}}
 response={'description':'공고 생성' if method=='post' else '조회 완료','content':{'application/json':{'schema':obj({'data':ref(out),'meta':obj({'requestId':string})})}}}
 if method=='post':response['headers']={'Location':{'schema':string,'description':'공개 상세 조회 URL'}}
 x['responses']={k:v for k,v in base['responses'].items() if k not in ['200','201']};x['responses']['201' if method=='post' else '200']=response;x['responses']['503']['description']='DATABASE_UNAVAILABLE';d['paths'].setdefault(path,{})[method]=x
 row=next((r for r in cat['endpoints'] if r['method']==method.upper() and r['path']==path),None)
 if row is None:row={'method':method.upper(),'path':path};cat['endpoints'].append(row)
 row.update(summary=title,preconditions=desc,request={'schema':inp},response={'schema':out},implementation_status='IMPLEMENTED_POSTING_04A')
cat['total']=len(cat['endpoints']);(A/'API_목록과_권한.json').write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n');(A/'openapi.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
ex=json.loads((A/'API_요청예시.json').read_text());ex=[r for r in ex if r.get('body_schema')!='PostPublish'];ex.append({'implementation_step':'04A','is_synthetic':True,'method':'POST','path':'/api/v1/postings','body_schema':'PostPublish','body':{'draftId':'123','expectedDraftVersion':3,'recruitDeadline':'2026-12-20T23:59:00+09:00','confirmPublicContent':True}});(A/'API_요청예시.json').write_text(json.dumps(ex,ensure_ascii=False,indent=2)+'\n')
e=html.escape;parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><title>딸깍 API 명세</title><style>body{font:15px/1.7 sans-serif;max-width:1100px;margin:30px auto;color:#24364f}article{padding:20px;border-bottom:1px solid #dce4f1}h1,h2{color:#244ec6}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5fb;padding:16px}</style><h1>딸깍 API 명세</h1><p>공고 등록·조회·검색까지 구현. 추천·초대·실제 지원은 다음 단계.</p><a href="../../implementation/04_posting/API_사용법.txt">공고 사용법</a> · <a href="openapi.json">OpenAPI</a>']
for path,ops in d['paths'].items():
 for method,x in ops.items():
  name=x.get('requestBody',{}).get('content',{}).get('application/json',{}).get('schema',{}).get('$ref','').split('/')[-1];parts.append('<article><small>'+e(x.get('x-implementation-status','설계'))+'</small><h2>'+e(x.get('summary',''))+'</h2><b>'+e(method.upper()+' '+path)+'</b><p>'+e(x.get('description',''))+'</p><details><summary>입력·응답</summary><pre>'+e(json.dumps({'input':s.get(name),'responses':x['responses']},ensure_ascii=False,indent=2))+'</pre></details></article>')
(A/'API명세서.html').write_text(''.join(parts)+'</html>');print({'posting_operations':4,'all_operations':cat['total']})
