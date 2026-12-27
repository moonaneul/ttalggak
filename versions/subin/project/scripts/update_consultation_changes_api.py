from pathlib import Path
import json,html
P=Path(__file__).resolve().parents[1];A=P/'docs/service-design-v3/API';d=json.loads((A/'openapi.json').read_text());s=d['components']['schemas']
ref=lambda n:{'$ref':'#/components/schemas/'+n}
obj=lambda p:{'type':'object','properties':p,'required':list(p),'additionalProperties':False}
text=lambda n:{'type':'string','minLength':1,'maxLength':n}
ident={'type':'string','pattern':'^[1-9][0-9]{0,18}$'}
s['ConsultQuestionAnswer']=obj({'questionId':text(120),'answerText':text(2000)})
s['ConsultAnswer']=obj({'expectedDraftVersion':{'type':'integer','minimum':0},'aiRunId':ident,'answers':{'type':'array','minItems':1,'maxItems':50,'items':ref('ConsultQuestionAnswer')}})
s['ConsultSelection']=obj({'itemId':text(120),'audience':{'type':'string','enum':['CUSTOMER','OWNER','COMMON']}})
s['ConsultApply']=obj({'expectedDraftVersion':{'type':'integer','minimum':0},'aiRunId':ident,'selectedItems':{'type':'array','minItems':1,'maxItems':50,'items':ref('ConsultSelection')}})
s['SavedConsultationAnswer']=obj({'aiRunId':ident,'questionId':text(120),'questionText':{'type':'string'},'answerText':text(2000)})
s['DraftView']['properties']['consultationAnswers']={'type':'array','maxItems':50,'items':ref('SavedConsultationAnswer')}
if 'consultationAnswers' not in s['DraftView']['required']:s['DraftView']['required'].append('consultationAnswers')
s['AppliedConsultationItem']=obj({'sourceItemId':text(120),'draftItemId':text(120)})
s['AppliedConsultationDraft']=obj({'draft':ref('DraftView'),'appliedItems':{'type':'array','items':ref('AppliedConsultationItem')}})
routes=[('/api/v1/drafts/{draftId}/consultation-answers','상담 질문 답변 일괄 저장','ConsultAnswer','DraftView','본인·현재 초안에 연결된 성공 상담의 질문만 답변. 최대50개를 한 번에 저장하고 버전1 증가·이전 상담 STALE. 답변은 다음 CONSULT payload.answers와 해시가 있는 근거에 포함. 직접 초안 수정 시 현재 답변을 비우고 감사 이력은 보존.'),('/api/v1/drafts/{draftId}/consultation-results/apply','선택한 상담 항목만 초안 반영','ConsultApply','AppliedConsultationDraft','현재 성공 결과의 항목 ID와 사용자 선택 대상만 입력. 본문·종류·상태는 서버 저장 결과 사용. 선택한 기존 항목만 수정/새 항목 추가. 미선택·예산·희망일 유지. 버전1 증가·원 결과 STALE. 새 항목 ID는 서버 발급. 재전송은 같은 키 사용.')]
for path,title,inp,out,desc in routes:
 x=d['paths'][path]['post'];x.update(summary=title,description=desc,**{'x-implementation-status':'IMPLEMENTED_CONSULT_03C'});x['requestBody']['content']['application/json']['schema']=ref(inp);x['responses']['200']['content']['application/json']['schema']=obj({'data':ref(out),'meta':obj({'requestId':{'type':'string'}})});x['responses']['200']['description']='초안 저장 완료';x['responses']['409']['description']='STALE_REVISION / AI_NOT_READY / IDEMPOTENCY_CONFLICT / IDEMPOTENCY_EXPIRED';x['responses']['503']['description']='DATABASE_UNAVAILABLE'
 for p in x['parameters']:
  if p['name']=='Idempotency-Key':p['schema']={'type':'string','minLength':1,'maxLength':100,'pattern':'^[A-Za-z0-9._:-]+$'}
(A/'openapi.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
cat=json.loads((A/'API_목록과_권한.json').read_text())
for path,title,inp,out,desc in routes:
 row=next(r for r in cat['endpoints'] if r['method']=='POST' and r['path']==path);row.update(summary=title,preconditions=desc,request={'schema':inp},response={'schema':out},implementation_status='IMPLEMENTED_CONSULT_03C')
(A/'API_목록과_권한.json').write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n')
ex=json.loads((A/'API_요청예시.json').read_text());ex=[r for r in ex if r.get('body_schema') not in ['ConsultAnswer','ConsultApply']]
for path,title,inp,out,desc in routes:
 body={'expectedDraftVersion':1,'aiRunId':'123'};body.update({'answers':[{'questionId':'q-1','answerText':'예약 간격은30분입니다.'}]} if inp=='ConsultAnswer' else {'selectedItems':[{'itemId':'ai-proposed-item','audience':'CUSTOMER'}]})
 ex.append({'implementation_step':'03C','is_synthetic':True,'method':'POST','path':path,'body_schema':inp,'headers':{'X-CSRF-TOKEN':'<session-csrf>','Idempotency-Key':'<new-action-key>'},'body':body})
(A/'API_요청예시.json').write_text(json.dumps(ex,ensure_ascii=False,indent=2)+'\n')
e=html.escape;parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><title>딸깍 API 명세</title><style>body{font:15px/1.7 sans-serif;max-width:1100px;margin:30px auto;color:#24364f}article{padding:20px;border-bottom:1px solid #dce4f1}h1,h2{color:#244ec6}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5fb;padding:16px}</style><h1>딸깍 API 명세</h1><p>상담 질문 답변·선택 반영까지 구현. 실제 모델 연결은 신수빈 담당.</p><a href="../../implementation/03_consultation/API_답변과_선택반영.txt">답변·반영 사용법</a> · <a href="openapi.json">OpenAPI</a>']
for path,ops in d['paths'].items():
 for method,x in ops.items():
  name=x.get('requestBody',{}).get('content',{}).get('application/json',{}).get('schema',{}).get('$ref','').split('/')[-1]
  parts.append('<article><small>'+e(x.get('x-implementation-status','설계'))+'</small><h2>'+e(x.get('summary',''))+'</h2><b>'+e(method.upper()+' '+path)+'</b><p>'+e(x.get('description',''))+'</p><details><summary>입력·응답</summary><pre>'+e(json.dumps({'input':s.get(name),'responses':x['responses']},ensure_ascii=False,indent=2))+'</pre></details></article>')
(A/'API명세서.html').write_text(''.join(parts)+'</html>')
print('Updated consultation answer/apply APIs; internal AI v3 unchanged')
