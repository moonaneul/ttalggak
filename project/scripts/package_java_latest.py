"""One current Java source package with verified full backend lifecycle and unchanged AI v3 contract."""
from pathlib import Path
import json,zipfile,hashlib,shutil
R=Path(__file__).resolve().parents[2];P=R/'project';O=R/'output/02_개발_최신';O.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
report=load(P/'docs/implementation/14_dashboard/회귀검증.json');assert report['status']=='PASS'
passed=sum(int(x['tests'])-int(x['skipped']) for x in report['suites']);assert passed==38
suite=next(x for x in report['suites'] if x['name'].endswith('DashboardHttpIntegrationTest'));assert int(suite['tests'])==30 and int(suite['skipped'])==0
ai=load(P/'docs/implementation/14_dashboard/AI_전체연동검증.json');assert ai['status']=='PASS' and ai['shared_contract_lock']=='UNCHANGED' and ai['request_response_pairs']==5
runtime=load(P/'docs/implementation/14_dashboard/실행확인.json');assert runtime['status']=='PASS' and runtime['dashboard_roles_verified'] and runtime['cleanup']=='SYNTHETIC_ACCOUNTS_WITHDRAWN_HISTORY_RETAINED'
wire=load(P/'docs/implementation/14_dashboard/API_응답검증.json');assert wire['status']=='PASS' and wire['responses_validated']==6
flow=load(P/'docs/implementation/14_dashboard/public/전체흐름_검증.json');assert flow['status']=='PASS' and len(flow['ai_exchanges'])==7
public_ai=load(P/'docs/implementation/14_dashboard/public/AI_전체연동검증.json');assert public_ai['status']=='PASS'
direct_flow=load(P/'docs/implementation/14_dashboard/전체흐름_검증.json');assert direct_flow['status']=='PASS' and direct_flow['entry_route']=='DIRECT' and len(direct_flow['ai_exchanges'])==5
for execution in [flow,direct_flow]:assert len(execution['dashboard_checkpoints'])==14 and all(c['own_scope_only'] and c['read_did_not_advance_epoch'] for c in execution['dashboard_checkpoints'])
for execution in [report,flow,direct_flow]:
 for name,digest in execution['production_source_sha256'].items():assert sha((P/name).read_bytes())==digest
files=[]
for folder in ['backend-java/src','backend-java/.mvn','contracts','ai-service/app','ai-service/tests']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and not set(p.parts)&{'__pycache__','.pytest_cache'} and p.suffix!='.pyc')
for name in ['pom.xml','mvnw','mvnw.cmd']:files.append(P/'backend-java'/name)
for name in ['.env.example','.gitignore','environment/versions.json','environment/Mac_사용자_시작안내.txt','environment/Windows_페어_시작안내.txt','ai-service/pyproject.toml','ai-service/uv.lock']:files.append(P/name)
for name in ['dev.py','service_env.py','init_env.py','bootstrap_uv.py','check_env.py','mysql_local.py','verify_mysql.py','install_mysql_macos.py','check_contract_lock.py','check_ai_contract_v3.py','check_java_auth.py','check_java_profile.py','check_java_draft.py','check_draft_ai_contract.py','prepare_v3_db.py','smoke_java_draft.py','package_java_profile.py','package_java_latest.py','update_draft_api.py','build_draft_guide.py','check_java_consultation.py','check_consultation_ai_contract.py','update_consultation_api.py','update_consultation_changes_api.py','build_consultation_guide.py','smoke_java_consultation.py','check_design_v3.py','check_java_posting.py','check_posting_ai_contract.py','update_posting_api.py','build_posting_guide.py','smoke_java_posting.py','check_java_matching.py','check_matching_ai_contract.py','update_matching_api.py','build_matching_guide.py','smoke_java_matching.py','migrate_matching_v3.py','push_matching_branch.py','check_java_review.py','check_review_ai_contract.py','update_review_api.py','build_review_guide.py','smoke_java_review.py','migrate_review_v3.py','push_review_branch.py','check_java_contract_draft.py','check_contract_draft_trace.py','update_contract_draft_api.py','build_contract_draft_guide.py','smoke_java_contract_draft.py','push_contract_draft_branch.py','check_java_agreement.py','check_confirmed_agreement_ai.py','update_agreement_api.py','build_agreement_guide.py','smoke_java_agreement.py','push_agreement_branch.py','check_java_change.py','check_change_ai_contract.py','update_change_api.py','build_change_guide.py','smoke_java_change.py','migrate_change_v3.py','push_change_branch.py','recheck_matching_for_change.py','check_java_delivery.py','check_delivery_ai_contract.py','update_delivery_api.py','build_delivery_guide.py','smoke_java_delivery.py','migrate_delivery_v3.py','push_delivery_branch.py','check_java_settlement.py','recheck_settlement.py','check_settlement_contract.py','update_settlement_api.py','build_settlement_guide.py','smoke_java_settlement.py','push_settlement_branch.py','check_backend_regression.py','check_backend_flow.py','integration_ai_stub.py','integration_scenario.py','check_backend_contract.py','smoke_backend_current.py','build_backend_integration_guide.py','push_backend_integration_branch.py','check_java_lifecycle.py','check_lifecycle_ai_contract.py','update_lifecycle_api.py','build_lifecycle_guide.py','smoke_java_lifecycle.py','push_lifecycle_branch.py','update_direct_api.py','migrate_direct_v3.py','check_direct_ai_contract.py','smoke_java_direct.py','push_direct_branch.py','check_direct_backend_flow.py','check_direct_backend_contract.py','push_direct_integration_branch.py','update_dashboard_api.py','check_dashboard_flow.py','check_dashboard_contract.py','smoke_java_dashboard.py','push_dashboard_branch.py']:files.append(P/'scripts'/name)
for folder in ['docs/service-design-v3/diagrams','docs/service-design-v3/API','docs/service-design-v3/DB','docs/service-design-v3/integration','docs/implementation/02_profile','docs/implementation/03_draft','docs/implementation/03_consultation','docs/implementation/04_posting','docs/implementation/04_matching','docs/implementation/05_review','docs/implementation/05_contract_draft','docs/implementation/06_agreement','docs/implementation/07_change','docs/implementation/08_delivery','docs/implementation/09_settlement','docs/implementation/10_integration','docs/implementation/11_recruitment','docs/implementation/12_direct_invitation','docs/implementation/13_direct_integration','docs/implementation/14_dashboard']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and p.suffix in ['.json','.sql','.txt','.html','.pdf','.svg','.mmd','.dot'])
for name in ['Java_구현순서.json','Java_백엔드_구현계획.html','AI상담_구현결과.pdf','공고등록_구현결과.pdf','매칭지원_구현결과.pdf','프로필_공통변경_검증결과.json','초안_항목_검증결과.json','상담_작업_검증결과.json','공고_등록조회_검증결과.json','매칭_지원_검증결과.json','GitLab_작업규칙.txt','제안검토_조건협의_검증결과.json','제안검토_구현결과.pdf','계약초안_협의반영_검증결과.json','계약초안_구현결과.pdf','계약동의_확정_검증결과.json','계약확정_구현결과.pdf','추가요청_변경합의_검증결과.json','변경합의_구현결과.pdf','납품_수정_재검수_검증결과.json','납품검수_구현결과.pdf','정산_프로젝트완료_검증결과.json','정산완료_구현결과.pdf','백엔드통합_검증결과.pdf','공고_지원변경_검증결과.json','공고지원_변경관리_구현결과.pdf','직접초대_전체검증.json']:files.append(P/'docs/implementation'/name)
for name in ['fixture_synthetic.sql','java_python_contract.json','검증결과.json','spec_trace_links.json']:files.append(P/'docs/service-design-v3/verification'/name)
files += [P/'docs/service-design-v3'/name for name in ['설계서.html','요구사항_DB_API_추적표.json','읽어주세요.txt']]
files.append(P/'docs/planning-v2/requirements/요구사항명세서.json')
files=sorted(set(files))
for p in files:assert p.exists() and p.name!='.env' and not set(p.parts)&{'.tools','.venv','target','storage','.git','__pycache__'} and p.suffix not in ['.pem','.key','.pyc'],p
example=dict(line.split('=',1) for line in (P/'.env.example').read_text().splitlines() if '=' in line and not line.startswith('#'))
assert all(not example.get(k,'').strip() for k in ['DB_PASSWORD','AI_SERVICE_TOKEN','MYSQL_ROOT_PASSWORD'])
manifest={str(p.relative_to(R)):sha(p.read_bytes()) for p in files}
output=O/'딸깍_Java_백엔드_최신.zip'
# Keep one latest deliverable; preserve the previous draft slice once outside output.
if output.exists():
 with zipfile.ZipFile(output) as z:previous_phase=json.loads(z.read('현재단계.json'))['phase']
 if previous_phase=='13':
  archive=R/'archive/Java_구현_이전본_20261209';archive.mkdir(parents=True,exist_ok=True);dest=archive/'딸깍_Java_백엔드_직접초대통합검증단계_20261209.zip'
  if not dest.exists():shutil.copy2(output,dest)
guide='''딸깍 Java 최신 소스 ·14 내 프로젝트·할 일·상대 응답 대기

연결 방법: project/docs/implementation/14_dashboard/API_사용법.txt
입력·응답: project/docs/service-design-v3/API/openapi.json
GET /api/v1/members/me/workspaces
GET /api/v1/members/me/tasks

본인 프로젝트만 조회하며, 같은 회원도 프로젝트마다 역할을 구분합니다.
제목·상대방·진행 단계·현재 확정 계약 금액과 다음 행동을 보여 줍니다.
초대·선정 응답 → 계약 → 변경 → 납품·검수 → 정산·완료의 담당자를 구분합니다.
myTasks / waitingForOther로 내 할 일과 상대 처리 대기를 나눕니다.
기한 경과·오래된 동의·계정 제한을 표시하고 상세 화면으로 이동합니다.
읽음·개인 보관으로 실제 업무를 완료하지 않습니다.
완료 프로젝트는 할 일에서 사라지고 프로젝트 목록의 이력에 남습니다.

신규 HTTP30개 + 공통8개 검사 통과.
직접 초대·공고 경로 각각14개 지점에서 양측 행동·대기·본인 권한·읽기 전용 확인.
두 경로의 AI 요청·응답12쌍을 공유 모델로 대조했습니다.
java-ai-handoff-v3.0.0 유지. 실제 모델 연결은 신수빈 담당입니다.
검증 계정·계약·납품·지급·AI 응답은 합성 자료입니다.

DB63테이블 유지·추가 DDL 없음. 기존 실제 자료와 과거 이력을 보존합니다.
서버: python scripts/dev.py java-v3
신규 검증: python scripts/check_java_lifecycle.py --dashboard-only
직접 초대 통합: ai-service/.venv/bin/python scripts/check_dashboard_flow.py
공고 통합: ai-service/.venv/bin/python scripts/check_dashboard_flow.py --public
수빈 화면에서 detailApi는 GET 상세 이동으로 매핑하고, 실제 변경은 최신 버전으로 요청합니다.

기능 브랜치: feature/java-14-project-dashboard
기반: feature/java-13-direct-project-integration
비밀키·실행 DB·storage·빌드 파일 제외. 수집 자료 ZIP은 별도입니다.
'''
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,str(p.relative_to(R)))
 z.writestr('먼저읽기.txt',guide);z.writestr('파일검증_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 z.writestr('현재단계.json',json.dumps({'phase':'14','next':'PAIR_FRONTEND_AND_MODEL_INTEGRATION','implemented_draft_operations':8,'implemented_consultation_operations':7,'implemented_posting_operations':4,'implemented_matching_operations':13,'implemented_review_operations':9,'implemented_contract_draft_operations':8,'implemented_agreement_operations':10,'implemented_change_operations':9,'implemented_delivery_operations':17,'implemented_settlement_operations':8,'implemented_lifecycle_operations':7,'implemented_direct_invitation_operations':7,'implemented_dashboard_operations':2},ensure_ascii=False,indent=2))
with zipfile.ZipFile(output) as z:
 assert z.testzip() is None
 for name,digest in manifest.items():assert sha(z.read(name))==digest
checks={'status':'PASS','package':output.name,'files':len(files)+3,'bytes':output.stat().st_size,'sha256':sha(output.read_bytes()),'source_hashes':'PASS','CRC':'PASS','phase':'14','java_tests_passed':passed,'test_scope':{'dashboard_http':30,'common':8},'dashboard_operations':2,'dashboard_checkpoints_per_route':14,'dashboard_wire_responses_validated':6,'previous_full_regression_tests':257,'previous_full_regression_reference':'project/docs/implementation/직접초대_전체검증.json','direct_integration_http_successes':direct_flow['http_event_count'],'direct_integration_negative_checks':len(direct_flow['negative_checks']),'public_integration_http_successes':flow['http_event_count'],'public_integration_negative_checks':len(flow['negative_checks']),'direct_ai_pairs':5,'public_ai_pairs':7,'current_ai_pairs':12,'approved_changes_complete_before_snapshot':True,'unagreed_requests_auto_approved':False,'correction_automatic_fee_won':0,'final_direct_contract_amount_won':3257000,'database_tables':63,'current_feature_database_ddl_required':False,'shared_ai_contract':'UNCHANGED java-ai-handoff-v3.0.0','runtime_smoke':'PASS','old_database_unchanged':True,'real_model_calls':0,'actual_bank_transfers':0,'next':'PAIR_FRONTEND_AND_MODEL_INTEGRATION'}
(O/'최신소스_검증.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
(O/'읽어주세요.txt').write_text(guide)
print(json.dumps(checks,ensure_ascii=False))
