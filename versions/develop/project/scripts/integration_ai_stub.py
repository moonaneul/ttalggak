"""Synthetic contract test peer only; never an AI implementation or evaluation gold."""
from pathlib import Path
import hashlib,json,secrets,sys,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'contracts/v3/adapters'))
from models import Request,Response,validate_pair
from pydantic import TypeAdapter

def start_peer(token,folder):
 exchanges=[];errors=[]
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def do_POST(self):
   try:
    assert self.path=='/internal/v3/analyses'
    raw=self.rfile.read(int(self.headers['Content-Length']));assert len(raw)<=262144
    assert secrets.compare_digest(self.headers.get('X-Internal-Token',''),token)
    assert self.headers.get('X-Request-SHA256')==hashlib.sha256(raw).hexdigest()
    q=TypeAdapter(Request).validate_json(raw);d=q.model_dump(mode='json');p=d['payload'];refs=[s['source_id'] for s in d['sources']];task=d['task']
    if task=='CONSULT':
     answer=' / '.join(a['answer'] if 'answer' in a else a.get('answer_text','') for a in p['answers'])
     item={'item_id':'e2e-booking','item_key':'e2e-booking','kind':'FEATURE','title':'휴대폰 예약 접수','text':'사장님 의뢰: '+p['brief'][:100]+' / 추가 답변: '+(answer or '확인 전'),'state':'KNOWN','source_ids':[refs[0]]}
     result={'suggested_items':[item],'excluded_item_keys':[],'questions':[{'question_id':'q-slot','related_item_ids':['e2e-booking'],'question':'예약 간격은 몇 분인가요?','reason':'의뢰 내용에서 예약 간격을 확인합니다.'}],'unresolved_topics':[]}
    elif task=='RECOMMEND':
     candidate=p['candidates'][0];member=candidate['member_id'];source='profile-'+member
     result={'outcome':'CANDIDATES','candidates':[{'member_id':member,'matched_item_ids':[i['item_id'] for i in p['posting']['items'] if i['state']=='KNOWN'],'unverified_item_ids':[i['item_id'] for i in p['posting']['items'] if i['state']=='UNDECIDED'],'reasons':['합성 규격 검증: 의뢰 기능과 후보의 공개 작업 경험을 비교했습니다.'],'source_ids':[source]}]}
    elif task=='COMPARE':
     answers={a['item_id']:a for a in p['answers']};findings=[]
     for i in p['posting']['items']:
      a=answers.get(i['item_id']);state='EXCLUDED' if i['state']=='EXCLUDED' else 'INCLUDED' if i['state']=='KNOWN' and a and a['state']=='INCLUDED' else 'NEEDS_CONFIRMATION'
      findings.append({'item_id':i['item_id'],'status':state,'explanation':'합성 규격 검증: 공고와 실제 제출 답변 비교','question':'구현 범위를 협의해 주세요.' if state=='NEEDS_CONFIRMATION' else None,'source_ids':i['source_ids']})
     result={'findings':findings}
    elif task=='CHANGE':
     result={'classification_candidate':'CONTRACT_CHANGE_CANDIDATE','related_requirement_ids':[i['item_id'] for i in p['agreement']['items'][:1]],'explanation':'합성 규격 검증: 현재 계약과 추가 요청 비교','questions':['추가 범위의 금액과 기간을 양측이 합의해 주세요.'],'price_delta':None,'source_ids':refs}
    else:
     assert task=='REVIEW_GUIDE'
     result={'guide_items':[{'criterion_id':c['criterion_id'],'requirement_id':c['requirement_id'],'steps':['제출한 검수용 링크를 엽니다.','계약의 확인 방법을 따라 예상 결과와 비교합니다.'],'expected_result':c['expected_result'],'source_ids':c['source_ids']} for c in p['agreement']['criteria']],'missing_environment':[],'execution_status':'NOT_EXECUTED','overall_acceptance':'NOT_DECIDED'}
    r={'schema_version':d['schema_version'],'request_id':d['request_id'],'task':task,'context_echo':d['context'],'status':'OK','result':result,'used_source_ids':refs,'warnings':['SYNTHETIC_INTEGRATION_TEST_NOT_MODEL_OR_GOLD'],'error':None}
    validated=TypeAdapter(Response).validate_python(r);validate_pair(q,validated)
    response=json.dumps(r,ensure_ascii=False,separators=(',',':')).encode();stem=f'{len(exchanges)+1:02d}_{task}'
    folder.mkdir(parents=True,exist_ok=True);(folder/(stem+'_request.json')).write_bytes(raw);(folder/(stem+'_response.json')).write_bytes(response)
    exchanges.append({'stem':stem,'task':task,'request_id':q.request_id,'context':d['context']})
    self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(response)
   except Exception as ex:
    errors.append(type(ex).__name__+': '+str(ex)[:400]);self.send_response(500);self.end_headers();self.wfile.write(b'{"error":"SYNTHETIC_PEER_VALIDATION_FAILED"}')
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 return server,exchanges,errors
