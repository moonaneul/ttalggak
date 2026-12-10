"""Typed external payment records, receipt confirmation and immutable completion summary."""
from pathlib import Path
import json,copy,re,html
P=Path(__file__).resolve().parents[1];A=P/'docs/service-design-v3/API';d=json.loads((A/'openapi.json').read_text());s=d['components']['schemas']
ref=lambda n:{'$ref':'#/components/schemas/'+n};obj=lambda p,required=None:{'type':'object','properties':p,'required':list(p) if required is None else required,'additionalProperties':False}
ident={'type':'string','pattern':'^[1-9][0-9]{0,18}$'};ver={'type':'integer','minimum':0};money={'type':'integer','minimum':0,'maximum':999999999999999};sha={'type':'string','pattern':'^[a-f0-9]{64}$'};null=lambda v:{'anyOf':[v,{'type':'null'}]};text=lambda n:{'type':'string','minLength':1,'maxLength':n};dt={'type':'string','format':'date-time'};enum=lambda *x:{'type':'string','enum':list(x)};arr=lambda v:{'type':'array','items':v}
proof={'expectedVersion':ver,'expectedEpoch':ver,'basisHash':sha}
s['SettlementOpenInput']=obj({'revisionId':ident,'deliveryId':ident,'inspectionId':ident,'expectedAgreementHash':sha,'expectedDeliveryHash':sha,'expectedInspectionVersion':ver,'expectedEpoch':ver})
s['SettlementPaymentInput']=obj({**proof,'amountWon':{**money,'minimum':1},'paidOn':{'type':'string','format':'date'},'methodMemo':text(500),'supersedesRecordId':null(ident)},[*proof,'amountWon','paidOn','methodMemo'])
s['SettlementReceiptInput']=obj({**proof,'expectedPaymentVersion':ver,'decision':enum('CONFIRM','DISPUTE'),'reason':null({'type':'string','maxLength':900})},[*proof,'expectedPaymentVersion','decision'])
s['SettlementFinishInput']=obj({**proof,'confirmComplete':{'const':True}})
s['SettlementPaymentView']=obj({'paymentRecordId':ident,'recordedBy':ident,'amountWon':money,'paidOn':{'type':'string','format':'date'},'methodMemo':text(500),'status':enum('PENDING','CONFIRMED','DISPUTED'),'rowVersion':ver,'supersedesRecordId':null(ident),'agreementHash':sha,'createdAt':dt,'receiptActorId':null(ident),'receiptDecision':null(enum('CONFIRM','DISPUTE')),'receiptReason':null({'type':'string','maxLength':900}),'receiptAt':null(dt)})
s['SettlementCurrentView']=obj({'settlementId':ident,'workspaceId':ident,'revisionId':ident,'deliveryId':ident,'inspectionId':ident,'agreedTotalWon':money,'agreementHash':sha,'deliveryHash':sha,'basisHash':sha,'status':enum('OPEN','COMPLETE'),'rowVersion':ver,'stateEpoch':ver,'basisCurrent':{'type':'boolean'},'receivedTotalWon':money,'pendingTotalWon':money,'remainingWon':money,'unresolvedDisputes':ver,'completedAt':null(dt),'payments':arr(ref('SettlementPaymentView'))})
# Completion history preserves the server's immutable contract and observation representations.
# All top-level groups are declared; variable source-history record shapes are JSON objects.
history={'type':'object','additionalProperties':True}
s['ProjectCompletionSummary']=obj({'format':{'const':'project-completion-v1'},'workspaceId':ident,'phase':{'const':'CLOSED_NORMAL'},'finalAgreement':history,'settlement':ref('SettlementCurrentView'),'finalDeliveryId':ident,'acceptedInspectionId':ident,'contracts':arr(history),'deliveries':arr(ref('DeliveryView')),'inspections':arr(ref('InspectionView')),'observations':arr(history),'requests':arr(history),'inspectionHelp':arr(history),'paymentMethod':{'const':'EXTERNAL_PAYMENT_RECORD_AND_DEVELOPER_RECEIPT'},'automaticCorrectionFeeWon':{'const':0},'aiContractVersion':{'const':'java-ai-handoff-v3.0.0'}})
s['ProjectCompletionView']=obj({'workspaceId':ident,'snapshotHash':sha,'completedAt':dt,'summary':ref('ProjectCompletionSummary')})
routes=[('post','/workspaces/{workspaceId}/settlement','검수 완료 납품본으로 정산 시작','SettlementOpenInput','SettlementCurrentView','201','사장님·REVIEW_ACCEPTED. 최신 확정 계약 전체 SHA/금액·현재 제출 납품 해시·검수 완료 버전/epoch 확인. 금액은 서버가 계약 총액에서 읽으며 사용자 금액을 받지 않음.'),('get','/workspaces/{workspaceId}/settlement','프로젝트 정산 현황',None,'SettlementCurrentView','200','당사자만. 계약 총액·수령 확인 합계·대기 금액·잔액·미해결 재확인·지급 기록과 개발자 확인 이력.'),('get','/settlements/{settlementId}','정산 상세',None,'SettlementCurrentView','200','당사자만·완료 후에도 조회. 계약/납품/검수·지급/수령 근거 검사.'),('post','/settlements/{settlementId}/payments','사장님 외부 지급 기록','SettlementPaymentInput','SettlementCurrentView','201','사장님·OPEN·정산 버전/epoch/basisHash. 오늘까지 실제 지급 날짜·금액·방법 메모. 수령 미확인 잔액 이내·대기 기록1개. DISPUTED 기록 보완은 supersedesRecordId 필수. 실제 송금·에스크로 기능 아님. 비밀번호·전체 계좌번호 입력 금지.'),('post','/payment-records/{paymentId}/receipt','개발자 수령 확인·재확인 요청','SettlementReceiptInput','SettlementCurrentView','200','개발자·현재 정산/지급 버전·PENDING만. CONFIRM 수령 확인 / DISPUTE 이유 필수. 같은 지급 기록에1회 응답·이력 불변. DISPUTED/대기 금액은 수령 합계 제외.'),('post','/settlements/{settlementId}/complete','정산 완료','SettlementFinishInput','SettlementCurrentView','200','사장님·최종 계약/검수 완료 납품 기준 유지. 개발자 수령 확인 합계=계약 총액, 대기0·미해결 재확인0, 명시 동의 필요. 프로젝트 완료는 다음 버튼으로 별도 처리.'),('post','/workspaces/{workspaceId}/completion','프로젝트 완료','SettlementFinishInput','ProjectCompletionView','200','사장님·정산 COMPLETE·현재 계약/납품/검수 버전 재확인. 전체 계약/변경 동의·납품·관찰/수정/재검수·지급/수령 이력을 서버가 불변 스냅샷으로 저장하고 CLOSED_NORMAL 전환. 이력2MiB 초과 시413·임의 누락 없음.'),('get','/workspaces/{workspaceId}/completion','완료 화면 전체 요약',None,'ProjectCompletionView','200','두 당사자만. 최종 계약·정산 요약과 contracts/deliveries/inspections/observations/requests/inspectionHelp 그룹 제공. snapshotHash로 불변 내용 확인. 미완료 프로젝트는404. 수정 추가 비용0·AI 공유 v3 유지.')]
replacements=[
 ('put','/api/v1/deliveries/{deliveryId}/content','POST /api/v1/workspaces/{workspaceId}/deliveries'),
 ('post','/api/v1/deliveries/{deliveryId}/access-confirm','POST /api/v1/deliveries/{deliveryId}/access-confirmation'),
 ('post','/api/v1/inspections/{inspectionId}/results','POST /api/v1/inspections/{inspectionId}/observations'),
 ('post','/api/v1/inspections/{inspectionId}/guide-analyses','POST /api/v1/inspections/{inspectionId}/guides'),
 ('post','/api/v1/inspection-help-requests/{helpRequestId}/responses','POST /api/v1/inspection-help/{helpId}/responses'),
 ('get','/api/v1/settlements/{settlementId}/payments','GET /api/v1/settlements/{settlementId}'),
 ('post','/api/v1/payments/{paymentId}/receipt-decisions','POST /api/v1/payment-records/{paymentId}/receipt'),
 ('post','/api/v1/workspaces/{workspaceId}/complete','POST /api/v1/workspaces/{workspaceId}/completion')]
for method,path,current in replacements:
 if path in d['paths']:
  d['paths'][path].pop(method,None)
  if not d['paths'][path]:del d['paths'][path]
(A/'API_구경로_대체표.json').write_text(json.dumps([{'old_design':m.upper()+' '+p,'current':n,'runtime_alias':False} for m,p,n in replacements],ensure_ascii=False,indent=2)+'\n')
base=copy.deepcopy(d['paths']['/api/v1/inspections/{inspectionId}/accept']['post'])
for method,short,title,inp,out,status,desc in routes:
 path='/api/v1'+short;x=copy.deepcopy(base);x.update(operationId=method+'_'+path.replace('/','_').replace('{','').replace('}',''),summary=title,description=desc,**{'x-implementation-status':'IMPLEMENTED_SETTLEMENT_09','x-contract-level':'V3_TYPED','x-requirements':['FR-20'] if short.endswith('/completion') else ['FR-35']});x['parameters']=[{'name':n,'in':'path','required':True,'schema':ident} for n in re.findall(r'{(\w+)}',path)];x['security']=[{'SessionCookie':[]}] if method=='get' else [{'SessionCookie':[],'CsrfHeader':[]}]
 if method!='get':x['parameters'].append({'name':'Idempotency-Key','in':'header','required':True,'schema':{'type':'string','minLength':1,'maxLength':100,'pattern':'^[A-Za-z0-9._:-]+$'}})
 x.pop('requestBody',None)
 if inp:x['requestBody']={'required':True,'content':{'application/json':{'schema':ref(inp)}}}
 x['responses']={k:v for k,v in base['responses'].items() if k not in ['200','201','202']};x['responses'][status]={'description':'처리 완료','content':{'application/json':{'schema':obj({'data':ref(out),'meta':obj({'requestId':{'type':'string'}})})}}}
 if status=='201' and short.endswith('/settlement'):x['responses'][status]['headers']={'Location':{'schema':{'type':'string'}}}
 if short.endswith('/completion') and method=='post':x['responses']['413']={'description':'전체 완료 이력이 제한을 초과함; 저장/완료 전환 없음'}
 d['paths'].setdefault(path,{})[method]=x
(A/'openapi.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
cat=json.loads((A/'API_목록과_권한.json').read_text());cat['endpoints']=[r for r in cat['endpoints'] if (r['method'].lower(),r['path']) not in {(m,p) for m,p,n in replacements}]
for method,path,title,inp,out,status,desc in routes:
 path='/api/v1'+path;row=next((r for r in cat['endpoints'] if r['method']==method.upper() and r['path']==path),None)
 if row is None:row={'method':method.upper(),'path':path};cat['endpoints'].append(row)
 row.update(summary=title,preconditions=desc,request={'schema':inp},response={'schema':out},implementation_status='IMPLEMENTED_SETTLEMENT_09')
cat['total']=len(cat['endpoints']);(A/'API_목록과_권한.json').write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n')
ex=json.loads((A/'API_요청예시.json').read_text());ex=[v for v in ex if v.get('implementation_step')!='09' and (v.get('method','').lower(),v.get('path')) not in {(m,p) for m,p,n in replacements}]
examples={'SettlementOpenInput':{'revisionId':'801','deliveryId':'1002','inspectionId':'1102','expectedAgreementHash':'a'*64,'expectedDeliveryHash':'b'*64,'expectedInspectionVersion':2,'expectedEpoch':20},'SettlementPaymentInput':{'expectedVersion':0,'expectedEpoch':21,'basisHash':'c'*64,'amountWon':3210000,'paidOn':'2026-12-08','methodMemo':'외부 계좌 이체 · 지급일 확인','supersedesRecordId':None},'SettlementReceiptInput':{'expectedVersion':1,'expectedEpoch':22,'basisHash':'c'*64,'expectedPaymentVersion':0,'decision':'CONFIRM','reason':None},'SettlementFinishInput':{'expectedVersion':2,'expectedEpoch':23,'basisHash':'c'*64,'confirmComplete':True}}
for schema,body in examples.items():
 route=next(r for r in routes if r[3]==schema);ex.append({'implementation_step':'09','is_synthetic':True,'method':route[0].upper(),'path':'/api/v1'+route[1],'body_schema':schema,'body':body})
(A/'API_요청예시.json').write_text(json.dumps(ex,ensure_ascii=False,indent=2)+'\n')
e=html.escape;parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><title>딸깍 API 명세</title><style>body{font:15px/1.7 sans-serif;max-width:1100px;margin:30px auto;color:#24364f}article{padding:20px;border-bottom:1px solid #dce4f1}h1,h2{color:#244ec6}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5fb;padding:16px}</style><h1>딸깍 API 명세</h1><p>정산·수령 확인·프로젝트 완료까지 구현.</p><a href="../../implementation/09_settlement/API_사용법.txt">정산·완료 사용법</a> · <a href="openapi.json">OpenAPI</a>']
for path,ops in d['paths'].items():
 for method,x in ops.items():
  name=x.get('requestBody',{}).get('content',{}).get('application/json',{}).get('schema',{}).get('$ref','').split('/')[-1];parts.append('<article><small>'+e(x.get('x-implementation-status','설계'))+'</small><h2>'+e(x.get('summary',''))+'</h2><b>'+e(method.upper()+' '+path)+'</b><p>'+e(x.get('description',''))+'</p><details><summary>입력·응답</summary><pre>'+e(json.dumps({'input':s.get(name),'responses':x['responses']},ensure_ascii=False,indent=2))+'</pre></details></article>')
(A/'API명세서.html').write_text(''.join(parts)+'</html>');print({'settlement_operations':8,'total':cat['total']})

trace_path=P/'docs/service-design-v3/요구사항_DB_API_추적표.json';trace=json.loads(trace_path.read_text())
for row in trace:
 if row['requirement_id'] in ['FR-16','FR-17','FR-18','FR-19','FR-20','FR-30','FR-34','FR-35']:
  row['apis']=[{'method':method.upper(),'path':path,'contract_level':op.get('x-contract-level','V3_TYPED')} for path,ops in d['paths'].items() for method,op in ops.items() if row['requirement_id'] in op.get('x-requirements',[]) and op.get('x-implementation-status','').startswith('IMPLEMENTED')]
  row['implementation_status']='IMPLEMENTED_08_09';row.pop('planning_note',None);row.pop('proposed_entities',None)
trace_path.write_text(json.dumps(trace,ensure_ascii=False,indent=2)+'\n')
