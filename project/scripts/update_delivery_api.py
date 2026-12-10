"""Publish typed delivery/inspection APIs; preserve shared AI v3 schemas."""
from pathlib import Path
import json,copy,html
P=Path(__file__).resolve().parents[1];A=P/'docs/service-design-v3/API';d=json.loads((A/'openapi.json').read_text());s=d['components']['schemas']
ref=lambda n:{'$ref':'#/components/schemas/'+n}
obj=lambda p,required=None:{'type':'object','properties':p,'required':list(p) if required is None else required,'additionalProperties':False}
ident={'type':'string','pattern':'^[1-9][0-9]{0,18}$'};ver={'type':'integer','minimum':0};text=lambda n:{'type':'string','minLength':1,'maxLength':n};null=lambda v:{'anyOf':[v,{'type':'null'}]};enum=lambda *v:{'type':'string','enum':list(v)};arr=lambda v,lo=0,hi=150:{'type':'array','items':v,'minItems':lo,'maxItems':hi};boolean={'type':'boolean'};dt=null({'type':'string','format':'date-time'});sha={'type':'string','pattern':'^[a-f0-9]{64}$'}
D='Delivery';I='Inspection'
s['DeliveryArtifactInput']=obj({'label':text(160),'url':text(1000)})
s['DeliveryCheckInput']=obj({'criterionId':ident,'result':enum('PASS','FAIL','NOT_RUN'),'evidence':text(2000)})
s['DeliveryCorrectionInput']=obj({'criterionId':ident,'workRequestId':ident,'correctionText':text(2000),'verificationText':text(2000),'evidenceArtifactIndex':null({'type':'integer','minimum':0,'maximum':19})},['criterionId','workRequestId','correctionText','verificationText'])
s['DeliveryCreate']=obj({'revisionId':ident,'expectedEpoch':ver,'previousDeliveryId':null(ident),'releaseRef':text(120),'notes':text(2000),'artifacts':arr(ref('DeliveryArtifactInput'),1,20),'checks':arr(ref('DeliveryCheckInput'),1),'corrections':arr(ref('DeliveryCorrectionInput'))},['revisionId','expectedEpoch','releaseRef','notes','artifacts','checks','corrections'])
s['DeliveryProof']=obj({'revisionId':ident,'expectedEpoch':ver,'expectedDeliveryHash':sha})
s['DeliveryArtifactView']=obj({'artifactId':ident,'label':text(160),'url':text(1000)})
s['DeliveryCheckView']=s['DeliveryCheckInput']
s['DeliveryCorrectionView']=obj({'criterionId':ident,'workRequestId':ident,'previousDeliveryId':ident,'originInspectionId':ident,'observedSequence':ver,'observedProblem':text(2000),'correctionText':text(2000),'verificationText':text(2000),'artifactId':null(ident)})
s['DeliveryView']=obj({'deliveryId':ident,'workspaceId':ident,'revisionId':ident,'deliveryNo':ver,'status':enum('DRAFT','SUBMITTED'),'previousDeliveryId':null(ident),'releaseRef':text(120),'notes':text(2000),'deliveryHash':sha,'evidenceEpoch':ver,'stateEpoch':ver,'basisCurrent':boolean,'submittedAt':dt,'accessConfirmedAt':dt,'artifacts':arr(ref('DeliveryArtifactView'),1,20),'checks':arr(ref('DeliveryCheckView'),1),'corrections':arr(ref('DeliveryCorrectionView'))})
s['DeliveryPage']=obj({'items':arr(ref('DeliveryView'),0,50),'nextCursor':null(ident)})
results=enum('UNCHECKED','PASS','FAIL','BLOCKED','EVIDENCE_PENDING','RECHECK')
s['InspectionObservation']=obj({'criterionId':ident,'result':results,'actualResult':null({'type':'string','maxLength':2000}),'evidenceArtifactIds':arr(ident,0,20)},['criterionId','result','evidenceArtifactIds'])
version={'expectedVersion':ver,'expectedEpoch':ver}
s['InspectionRecord']=obj({**version,'observations':arr(ref('InspectionObservation'),1)})
s['InspectionAccept']=obj({**version,'confirmAcceptance':{'const':True}})
s['InspectionCorrectionRequest']=obj({**version,'criterionIds':arr(ident,1),'message':text(2000)})
s['InspectionCriterionView']=obj({'criterionId':ident,'requirementId':ident,'title':text(160),'inspectorType':enum('CLIENT','DEVELOPER','EXTERNAL_REPORT'),'method':text(2000),'expectedResult':text(2000),'environmentNote':{'type':'string','maxLength':2000},'required':boolean,'result':results,'actualResult':{'type':'string','maxLength':2000},'observationSequence':ver,'evidenceArtifactIds':arr(ident,0,20),'developerResult':enum('PASS','FAIL','NOT_RUN'),'developerEvidence':{'type':'string','maxLength':2000}})
s['InspectionFixView']=obj({'workRequestId':ident,'criterionId':ident,'observedSequence':ver,'status':{'type':'string'}})
s['InspectionView']=obj({'inspectionId':ident,'workspaceId':ident,'revisionId':ident,'deliveryId':ident,'attemptNo':ver,'status':enum('OPEN','CHANGES_REQUESTED','ACCEPTED','STALE'),'rowVersion':ver,'stateEpoch':ver,'basisCurrent':boolean,'reviewDeadlineAt':dt,'delivery':ref('DeliveryView'),'criteria':arr(ref('InspectionCriterionView')),'correctionRequestIds':arr(ident),'helpRequestIds':arr(ident),'correctionRequests':arr(ref('InspectionFixView'))})
s['InspectionPage']=obj({'items':arr(ref('InspectionView'),0,50),'nextCursor':null(ident)})
s['InspectionHelpCreate']=obj({**version,'criterionIds':arr(ident,1)})
s['InspectionHelpReply']=obj({**version,'expectedInspectionVersion':ver,'instructions':text(2000),'evidenceText':text(2000)})
s['InspectionHelpResponse']=obj({'responseId':ident,'respondedBy':ident,'instructions':text(2000),'evidenceText':text(2000),'createdAt':{'type':'string','format':'date-time'}})
s['InspectionHelpView']=obj({'helpRequestId':ident,'inspectionId':ident,'deliveryId':ident,'status':{'type':'string'},'rowVersion':ver,'inspectionVersion':ver,'stateEpoch':ver,'basisCurrent':boolean,'criterionIds':arr(ident),'responses':arr(ref('InspectionHelpResponse'),0,50),'nextCursor':null(ident)})
s['ReviewGuideStart']=obj({**version,'revisionId':ident,'deliveryId':ident,'expectedEvidenceEpoch':ver,'allowAiUse':{'const':True},'consentVersion':text(40)})
s['ReviewGuideView']=obj({'inspectionId':ident,'deliveryId':ident,'inspectionVersion':ver,'evidenceEpoch':ver,'basisCurrent':boolean,'job':null(ref('AiJobResultView'))})
routes=[
('post','/workspaces/{workspaceId}/deliveries','개발자 납품 초안','DeliveryCreate','DeliveryView','201','개발 진행 중·현재 확정 계약/epoch. 전체 검수 기준 자체 확인과 증빙 링크 필수. 재납품은 이전 수정 요청 전체를 연결. 자체 확인은 사장님 검수 결과를 대신하지 않음.'),
('get','/workspaces/{workspaceId}/deliveries','납품 이력',None,'DeliveryPage','200','당사자만·cursor·limit1~50.'),
('get','/deliveries/{deliveryId}','납품 상세',None,'DeliveryView','200','계약·납품 해시·현재 기준 여부·자체 확인·증빙·수정 내역. 정상 프로젝트 완료 후에도 최종 납품은 현재 기준으로 조회. 완료 후 변경은 차단.'),
('post','/deliveries/{deliveryId}/submit','납품본 제출','DeliveryProof','DeliveryView','200','개발자·최신 초안·계약/epoch/해시 검사. 제출 후 본문·증빙·자체 확인 불변. 최신 납품 기준선 갱신.'),
('post','/deliveries/{deliveryId}/request-review','검수 요청','DeliveryProof','InspectionView','201','개발자·현재 제출본만 검수 시작. 계약 검수/재검수 기간 적용. 기한 경과 자동 승인 없음.'),
('post','/deliveries/{deliveryId}/access-confirmation','사장님 접근 확인','DeliveryProof','DeliveryView','200','사장님이 테스트 사이트 접근을 확인. ACCESS_CONFIRMED 계약에서만 이 시각부터 검수 기한 계산.'),
('get','/inspections/{inspectionId}','검수 화면 데이터',None,'InspectionView','200','항목별 계약 확인 방법·예상 결과·개발자 증빙·사장님 결과·수정 요청 연결. 이전 검수는 이력으로 조회.'),
('get','/workspaces/{workspaceId}/inspections','검수·재검수 이력',None,'InspectionPage','200','당사자만·cursor·limit1~50. 재납품마다 별도 검수 기록. 과거 검수 기한은 당시 납품/접근 확인 시각과 해당 계약의 규칙으로 계산하며 새 검수 기한으로 덮어쓰지 않음.'),
('post','/inspections/{inspectionId}/observations','사장님 결과 기록','InspectionRecord','InspectionView','200','현재 OPEN 검수/버전/epoch. 미확인·정상·문제·확인 어려움·증빙 대기·재확인 선택. 미확인 외 실제 확인 내용 필수. 결과는 순서별 추가 저장.'),
('post','/inspections/{inspectionId}/changes-request','수정 요청','InspectionCorrectionRequest','InspectionView','200','사장님·현재 FAIL/RECHECK 항목 전체 선택. 원계약 항목·문제·관찰 순번 고정. 추가 비용0. 개발 진행으로 전환해 수정 후 새 납품·재검수.'),
('post','/inspections/{inspectionId}/accept','검수 완료','InspectionAccept','InspectionView','200','사장님·현재 계약/납품/버전. 필수 항목 모두PASS·전체FAIL/RECHECK 없음. 명시적 확인 후 REVIEW_ACCEPTED. 정산·프로젝트 완료는 다음09.'),
('post','/inspections/{inspectionId}/help-requests','확인 어려움 도움 요청','InspectionHelpCreate','InspectionHelpView','201','사장님·현재 BLOCKED/EVIDENCE_PENDING 관찰 항목만. 해당 관찰 순번에 연결.'),
('get','/inspection-help/{helpId}','설명·증빙 답변',None,'InspectionHelpView','200','당사자만·답변 cursor·limit1~50.'),
('post','/inspection-help/{helpId}/responses','개발자 확인 방법 답변','InspectionHelpReply','InspectionHelpView','200','개발자·현재 검수/도움 요청 버전·epoch. 설명과 증빙을 추가. evidence_epoch 증가·이전 AI 안내 무효. 사장님 정상 여부 자동 변경 없음.'),
('get','/ai-review-guide-policy','AI 검수 안내 동의',None,'ConsultationPolicy','200','review-guide-dev-v1. 계약과 납품 증빙 기반 확인 순서 안내. AI 실행·합격 판단·금액 변경 없음.'),
('post','/inspections/{inspectionId}/guides','AI 검수 안내 생성','ReviewGuideStart','AiJobView','202','사장님·최신 확정 계약/납품/검수/증빙 버전·명시 동의. REVIEW_GUIDE v3 요청 스냅샷 저장. AI HTTP는 DB 잠금 밖에서 실행.'),
('get','/inspections/{inspectionId}/guides','AI 검수 안내 조회',None,'ReviewGuideView','200','당사자 조회. 최종 계약 예상 결과와 정확히 같은 기준의 안내만 표시. 기준/증빙/관찰/동의 변경 시 이전 결과 숨김. 모델 실패해도 수동 검수 가능.')]
base=copy.deepcopy(d['paths']['/api/v1/work-requests/{requestId}/analyses']['post'])
for method,short,title,inp,out,status,desc in routes:
 path='/api/v1'+short;x=copy.deepcopy(base);x.update(operationId=method+'_'+path.replace('/','_').replace('{','').replace('}',''),summary=title,description=desc,**{'x-implementation-status':'IMPLEMENTED_DELIVERY_08','x-contract-level':'V3_TYPED','x-requirements':['FR-30'] if 'guide' in path else ['FR-34'] if 'help' in path else ['FR-19'] if path.endswith('/accept') else ['FR-18'] if '/inspections' in path else ['FR-17'] if path.endswith('/request-review') or path.endswith('/access-confirmation') else ['FR-16']});x['parameters']=[];x['security']=[{'SessionCookie':[]}] if method=='get' else [{'SessionCookie':[],'CsrfHeader':[]}]
 import re
 for name in re.findall(r'{(\w+)}',path):x['parameters'].append({'name':name,'in':'path','required':True,'schema':ident})
 if method!='get':x['parameters'].append({'name':'Idempotency-Key','in':'header','required':True,'schema':{'type':'string','minLength':1,'maxLength':100,'pattern':'^[A-Za-z0-9._:-]+$'}})
 if out in ['DeliveryPage','InspectionPage','InspectionHelpView'] and method=='get':x['parameters'] += [{'name':'cursor','in':'query','schema':{'type':'integer','minimum':1}},{'name':'limit','in':'query','schema':{'type':'integer','minimum':1,'maximum':50,'default':20}}]
 x.pop('requestBody',None)
 if inp:x['requestBody']={'required':True,'content':{'application/json':{'schema':ref(inp)}}}
 x['responses']={k:v for k,v in base['responses'].items() if k not in ['200','201','202']};x['responses'][status]={'description':'처리 완료','content':{'application/json':{'schema':obj({'data':ref(out),'meta':obj({'requestId':{'type':'string'}})})}}}
 if status in ['201','202']:x['responses'][status]['headers']={'Location':{'schema':{'type':'string'}}}
 d['paths'].setdefault(path,{})[method]=x
for path,method in [('/api/v1/ai-runs/{aiRunId}','get'),('/api/v1/ai-runs/{aiRunId}/consent','delete')]:d['paths'][path][method]['description']='CONSULT/RECOMMEND/COMPARE/CHANGE/REVIEW_GUIDE 지원. 작업의 권한 있는 당사자가 조회하고, 동의 철회는 요청자만 가능. 현재 초안/공고/지원서/계약/납품/검수·증빙 기준과 동의를 작업별로 재검사해 유효한 성공 결과만 반환.'
(A/'openapi.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
cat=json.loads((A/'API_목록과_권한.json').read_text())
for method,path,title,inp,out,status,desc in routes:
 path='/api/v1'+path;row=next((r for r in cat['endpoints'] if r['method']==method.upper() and r['path']==path),None)
 if row is None:row={'method':method.upper(),'path':path};cat['endpoints'].append(row)
 row.update(summary=title,preconditions=desc,request={'schema':inp},response={'schema':out},implementation_status='IMPLEMENTED_DELIVERY_08')
cat['total']=len(cat['endpoints']);(A/'API_목록과_권한.json').write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n')
ex=json.loads((A/'API_요청예시.json').read_text());ex=[v for v in ex if v.get('implementation_step')!='08']
examples={'DeliveryCreate':{'revisionId':'801','expectedEpoch':12,'releaseRef':'release-1','notes':'검수용 사이트와 자체 확인 결과','artifacts':[{'label':'검수용 사이트','url':'https://example.com/demo'}],'checks':[{'criterionId':'901','result':'PASS','evidence':'테스트 계정으로 확인'}],'corrections':[]},'DeliveryProof':{'revisionId':'801','expectedEpoch':13,'expectedDeliveryHash':'a'*64},'InspectionRecord':{'expectedVersion':0,'expectedEpoch':14,'observations':[{'criterionId':'901','result':'BLOCKED','actualResult':'문자 확인 방법을 모르겠습니다.','evidenceArtifactIds':[]}]},'InspectionAccept':{'expectedVersion':2,'expectedEpoch':16,'confirmAcceptance':True},'InspectionCorrectionRequest':{'expectedVersion':1,'expectedEpoch':15,'criterionIds':['901'],'message':'계약대로 문자 안내가 오지 않습니다.'},'InspectionHelpCreate':{'expectedVersion':1,'expectedEpoch':15,'criterionIds':['901']},'InspectionHelpReply':{'expectedVersion':0,'expectedInspectionVersion':2,'expectedEpoch':15,'instructions':'안내한 테스트 번호로 예약한 뒤 문자함을 확인해 주세요.','evidenceText':'테스트 번호 전송 기록을 확인했습니다.'},'ReviewGuideStart':{'expectedVersion':0,'expectedEpoch':14,'revisionId':'801','deliveryId':'1001','expectedEvidenceEpoch':0,'allowAiUse':True,'consentVersion':'review-guide-dev-v1'}}
for schema,body in examples.items():
 route=next(r for r in routes if r[3]==schema);ex.append({'implementation_step':'08','is_synthetic':True,'method':route[0].upper(),'path':'/api/v1'+route[1],'body_schema':schema,'body':body})
(A/'API_요청예시.json').write_text(json.dumps(ex,ensure_ascii=False,indent=2)+'\n')
e=html.escape;parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><title>딸깍 API 명세</title><style>body{font:15px/1.7 sans-serif;max-width:1100px;margin:30px auto;color:#24364f}article{padding:20px;border-bottom:1px solid #dce4f1}h1,h2{color:#244ec6}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5fb;padding:16px}</style><h1>딸깍 API 명세</h1><p>납품·검수 안내·확인 어려움·수정·재납품·재검수까지 구현.</p><a href="../../implementation/08_delivery/API_사용법.txt">납품·검수 사용법</a> · <a href="openapi.json">OpenAPI</a>']
for path,ops in d['paths'].items():
 for method,x in ops.items():
  name=x.get('requestBody',{}).get('content',{}).get('application/json',{}).get('schema',{}).get('$ref','').split('/')[-1];parts.append('<article><small>'+e(x.get('x-implementation-status','설계'))+'</small><h2>'+e(x.get('summary',''))+'</h2><b>'+e(method.upper()+' '+path)+'</b><p>'+e(x.get('description',''))+'</p><details><summary>입력·응답</summary><pre>'+e(json.dumps({'input':s.get(name),'responses':x['responses']},ensure_ascii=False,indent=2))+'</pre></details></article>')
(A/'API명세서.html').write_text(''.join(parts)+'</html>');print({'delivery_operations':17,'total':cat['total']})
