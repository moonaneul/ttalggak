from pathlib import Path
import sys,json,copy,hashlib,os,unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'adapters'))
from pydantic import TypeAdapter,ValidationError
from models import Request,Response,validate_pair
from mock_ai import app
from fastapi.testclient import TestClient
RQ=TypeAdapter(Request);RS=TypeAdapter(Response)
def load(task,side):return json.loads((ROOT/'examples'/f'{task}_{side}.json').read_text())
class ContractTests(unittest.TestCase):
 def test_five_tasks_and_java_round_trip(self):
  for task in ['CONSULT','RECOMMEND','COMPARE','CHANGE','REVIEW_GUIDE']:
   q=RQ.validate_json(json.dumps(load(task,'request')));a=RS.validate_json(json.dumps(load(task,'response')));validate_pair(q,a)
   for prefix,adapter,expected in [('verification_java_',RQ,q),('verification_java_response_',RS,a)]:
    actual=adapter.validate_json((ROOT/(prefix+task+'.json')).read_bytes());self.assertEqual(actual.model_dump(),expected.model_dump())
 def test_review_cannot_change_final_expected_value(self):
  q=RQ.validate_json(json.dumps(load('REVIEW_GUIDE','request')));a=load('REVIEW_GUIDE','response');a['result']['guide_items'][0]['expected_result']='2시간 전 취소'
  with self.assertRaises(ValueError):validate_pair(q,RS.validate_json(json.dumps(a)))
 def test_unanswered_is_not_included(self):
  q=RQ.validate_json(json.dumps(load('COMPARE','request')));a=load('COMPARE','response');a['result']['findings'][0]['status']='INCLUDED'
  with self.assertRaises(ValueError):validate_pair(q,RS.validate_json(json.dumps(a)))
 def test_unknown_candidate_and_source_rejected(self):
  q=RQ.validate_json(json.dumps(load('RECOMMEND','request')));a=load('RECOMMEND','response');a['result']['candidates'][0]['member_id']='not-allowed'
  with self.assertRaises(ValueError):validate_pair(q,RS.validate_json(json.dumps(a)))
  a=load('RECOMMEND','response');a['used_source_ids'].append('not-allowed')
  with self.assertRaises(ValueError):validate_pair(q,RS.validate_json(json.dumps(a)))
 def test_stale_delivery_and_evidence_epoch_rejected(self):
  q=RQ.validate_json(json.dumps(load('REVIEW_GUIDE','request')))
  for field in ['delivery_id','evidence_epoch','state_epoch']:
   a=load('REVIEW_GUIDE','response');a['context_echo'][field]='other' if field=='delivery_id' else 99
   with self.assertRaises(ValueError):validate_pair(q,RS.validate_json(json.dumps(a)))
 def test_ids_money_and_task_are_strict(self):
  for mutate in [lambda q:q.update(task='EXTRACT'),lambda q:q['payload']['agreement'].update(total_amount_won='3030000'),lambda q:q['context'].update(delivery_id=123)]:
   q=load('REVIEW_GUIDE','request');mutate(q)
   with self.assertRaises(ValidationError):RQ.validate_json(json.dumps(q))
 def test_unicode_codepoint_hash_validation(self):
  q=load('REVIEW_GUIDE','request');q['sources'][-1]['end_offset']+=1
  with self.assertRaises(ValidationError):RQ.validate_json(json.dumps(q))
 def test_no_model_stub_auth_hash_and_errors(self):
  client=TestClient(app);raw=(ROOT/'examples/REVIEW_GUIDE_wire.json').read_bytes();headers={'X-Internal-Token':'fixture-secret','X-Request-SHA256':hashlib.sha256(raw).hexdigest()}
  with patch.dict(os.environ,{'AI_SERVICE_TOKEN':'fixture-secret'}):
   self.assertEqual(client.post('/internal/v3/analyses',content=raw).status_code,401)
   wrong=dict(headers,**{'X-Request-SHA256':'0'*64});self.assertEqual(client.post('/internal/v3/analyses',content=raw,headers=wrong).status_code,400)
   res=client.post('/internal/v3/analyses',content=raw,headers=headers);self.assertEqual(res.status_code,503);a=RS.validate_json(res.content);validate_pair(RQ.validate_json(raw),a);self.assertEqual(a.error.code,'MODEL_NOT_CONFIGURED')
   bad=b'{}';h=dict(headers,**{'X-Request-SHA256':hashlib.sha256(bad).hexdigest()});self.assertEqual(client.post('/internal/v3/analyses',content=bad,headers=h).status_code,422)
if __name__=='__main__':unittest.main()
