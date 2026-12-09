from pathlib import Path
import json,sys,re,hashlib
R=Path(__file__).resolve().parents[1];O=R/'docs/service-design-v3';C=R/'contracts/v3'
from openapi_spec_validator import validate
from jsonschema import Draft202012Validator
load=lambda p:json.loads(p.read_text())
spec=load(O/'API/openapi.json');validate(spec);validate(load(O/'integration/AI_internal_openapi.json'))
for side in ['request','response']:
 schema=load(C/f'analysis-{side}.schema.json');Draft202012Validator.check_schema(schema);v=Draft202012Validator(schema)
 for task in ['CONSULT','RECOMMEND','COMPARE','CHANGE','REVIEW_GUIDE']:v.validate(load(C/'examples'/f'{task}_{side}.json'))
for row in load(O/'API/API_요청예시.json'):
 schema={'$ref':'#/components/schemas/'+row['body_schema'],'components':spec['components']};Draft202012Validator(schema).validate(row['body'])
completion=R/'docs/implementation/10_integration/합성_연동검증/completion.json'
if completion.exists():Draft202012Validator({'$ref':'#/components/schemas/ProjectCompletionView','components':spec['components']}).validate(load(completion))
for direct_phase in ['12_direct_invitation','13_direct_integration']:
 direct=R/('docs/implementation/'+direct_phase+'/합성_API_검증')
 if direct.exists():
  files=list(direct.glob('*.json'));assert len(files)==5
  for p in files:
   name='DirectInvitationView' if p.stem=='DirectInvitationAccepted' else p.stem
   Draft202012Validator({'$ref':'#/components/schemas/'+name,'components':spec['components']}).validate(load(p))
  direct_report={'status':'PASS','classification':'SYNTHETIC_CURRENT_SERVER_WIRE_RESPONSES','response_count':len(files),'schemas':['DirectInvitationView','ContractDraftView','AgreementProposalView','ConfirmedAgreementView'],'direct_ids_nullable':True,'model_calls':0}
  (direct.parent/'API_응답검증.json').write_text(json.dumps(direct_report,ensure_ascii=False,indent=2)+'\n')
direct_completion=R/'docs/implementation/13_direct_integration/합성_연동검증/completion.json'
if direct_completion.exists():Draft202012Validator({'$ref':'#/components/schemas/ProjectCompletionView','components':spec['components']}).validate(load(direct_completion))
dashboard=R/'docs/implementation/14_dashboard'
if (dashboard/'합성_API_검증').exists():
 responses=[]
 for f in (dashboard/'합성_API_검증').glob('*.json'):
  name={'ProjectsView':'DashboardProjects','TasksView':'DashboardTasks'}[f.stem];responses.append((f,name))
 for folder in [dashboard/'합성_연동검증',dashboard/'public/합성_연동검증']:
  for name in ['DashboardProjects','DashboardTasks']:responses.append((folder/(name+'.json'),name))
 for f,name in responses:Draft202012Validator({'$ref':'#/components/schemas/'+name,'components':spec['components']}).validate(load(f))
 for folder in [dashboard/'합성_연동검증',dashboard/'public/합성_연동검증']:Draft202012Validator({'$ref':'#/components/schemas/ProjectCompletionView','components':spec['components']}).validate(load(folder/'completion.json'))
 (dashboard/'API_응답검증.json').write_text(json.dumps({'status':'PASS','classification':'SYNTHETIC_NATIVE_HTTP_RESPONSES','responses_validated':len(responses),'schemas':['DashboardProjects','DashboardTasks'],'completion_responses_validated':2},ensure_ascii=False,indent=2)+'\n')
trace=load(O/'요구사항_DB_API_추적표.json');tables={t['table'] for t in load(O/'DB/테이블_사전.json')['tables']};reqids={r['id'] for r in load(R/'docs/planning-v2/requirements/요구사항명세서.json')['requirements']};ids=set()
assert {r['requirement_id'] for r in trace}==reqids
for x in trace:assert set(x['tables'])<=tables,(x['requirement_id'],set(x['tables'])-tables)
for path,ops in spec['paths'].items():
 for method,op in ops.items():
  assert op['operationId'] not in ids;ids.add(op['operationId']);assert set(op['x-requirements'])<=reqids
  assert set(re.findall(r'{(\w+)}',path))=={p['name'] for p in op['parameters'] if p['in']=='path'}
missing=[]
for p in O.rglob('*.html'):
 for link in re.findall(r'(?:href|src)="([^"]+)"',p.read_text()):
  if not link.startswith(('http:','https:','#','data:')) and not (p.parent/link.split('#')[0]).exists():missing.append((str(p.relative_to(O)),link))
assert not missing,missing
lock=load(C/'contract-lock.json')
for path,sha in lock['sha256'].items():assert hashlib.sha256((C/path).read_bytes()).hexdigest()==sha
report={'status':'PASS','openapi_validator':'openapi-spec-validator 0.7.2','openapi_version':spec['openapi'],'operations':len(ids),'json_schema_validator':'jsonschema Draft202012Validator','ai_examples':10,'java_api_examples':len(load(O/'API/API_요청예시.json')),'requirements_traced':len(trace),'table_references_valid':True,'local_html_links_valid':True,'synthetic_completion_response_validated':completion.exists(),'contract_lock_valid':True}
(O/'verification/spec_trace_links.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(report)
