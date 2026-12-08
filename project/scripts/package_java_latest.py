"""One current Java source package with verified full backend lifecycle and unchanged AI v3 contract."""
from pathlib import Path
import json,zipfile,hashlib,shutil
R=Path(__file__).resolve().parents[2];P=R/'project';O=R/'output/02_개발_최신';O.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
report=load(P/'docs/implementation/13_direct_integration/회귀검증.json');assert report['status']=='PASS'
passed=sum(int(x['tests'])-int(x['skipped']) for x in report['suites']);assert passed==46
for suffix,count in [('DirectInvitationHttpIntegrationTest',20),('SettlementHttpIntegrationTest',18)]:
 suite=next(x for x in report['suites'] if x['name'].endswith(suffix));assert int(suite['tests'])==count and int(suite['skipped'])==0
ai=load(P/'docs/implementation/13_direct_integration/AI_전체연동검증.json');assert ai['status']=='PASS' and ai['shared_contract_lock']=='UNCHANGED' and ai['request_response_pairs']==5
runtime=load(P/'docs/implementation/13_direct_integration/실행확인.json');assert runtime['status']=='PASS' and runtime['cleanup']=='SYNTHETIC_ACCOUNTS_WITHDRAWN_HISTORY_RETAINED'
wire=load(P/'docs/implementation/13_direct_integration/API_응답검증.json');assert wire['status']=='PASS' and wire['response_count']==5
flow=load(P/'docs/implementation/10_integration/전체흐름_검증.json');assert flow['status']=='PASS' and flow['http_event_count']==len(flow['http_events']) and len(flow['negative_checks'])==10 and len(flow['ai_exchanges'])==7
public_ai=load(P/'docs/implementation/10_integration/AI_전체연동검증.json');assert public_ai['status']=='PASS'
direct_flow=load(P/'docs/implementation/13_direct_integration/전체흐름_검증.json');assert direct_flow['status']=='PASS' and direct_flow['entry_route']=='DIRECT' and len(direct_flow['negative_checks'])==15 and len(direct_flow['ai_exchanges'])==5
for execution in [report,flow,direct_flow]:
 for name,digest in execution['production_source_sha256'].items():assert sha((P/name).read_bytes())==digest
files=[]
for folder in ['backend-java/src','backend-java/.mvn','contracts','ai-service/app','ai-service/tests']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and not set(p.parts)&{'__pycache__','.pytest_cache'} and p.suffix!='.pyc')
for name in ['pom.xml','mvnw','mvnw.cmd']:files.append(P/'backend-java'/name)
for name in ['.env.example','.gitignore','environment/versions.json','environment/Mac_사용자_시작안내.txt','environment/Windows_페어_시작안내.txt','ai-service/pyproject.toml','ai-service/uv.lock']:files.append(P/name)
for name in ['dev.py','service_env.py','init_env.py','bootstrap_uv.py','check_env.py','mysql_local.py','verify_mysql.py','install_mysql_macos.py','check_contract_lock.py','check_ai_contract_v3.py','check_java_auth.py','check_java_profile.py','check_java_draft.py','check_draft_ai_contract.py','prepare_v3_db.py','smoke_java_draft.py','package_java_profile.py','package_java_latest.py','update_draft_api.py','build_draft_guide.py','check_java_consultation.py','check_consultation_ai_contract.py','update_consultation_api.py','update_consultation_changes_api.py','build_consultation_guide.py','smoke_java_consultation.py','check_design_v3.py','check_java_posting.py','check_posting_ai_contract.py','update_posting_api.py','build_posting_guide.py','smoke_java_posting.py','check_java_matching.py','check_matching_ai_contract.py','update_matching_api.py','build_matching_guide.py','smoke_java_matching.py','migrate_matching_v3.py','push_matching_branch.py','check_java_review.py','check_review_ai_contract.py','update_review_api.py','build_review_guide.py','smoke_java_review.py','migrate_review_v3.py','push_review_branch.py','check_java_contract_draft.py','check_contract_draft_trace.py','update_contract_draft_api.py','build_contract_draft_guide.py','smoke_java_contract_draft.py','push_contract_draft_branch.py','check_java_agreement.py','check_confirmed_agreement_ai.py','update_agreement_api.py','build_agreement_guide.py','smoke_java_agreement.py','push_agreement_branch.py','check_java_change.py','check_change_ai_contract.py','update_change_api.py','build_change_guide.py','smoke_java_change.py','migrate_change_v3.py','push_change_branch.py','recheck_matching_for_change.py','check_java_delivery.py','check_delivery_ai_contract.py','update_delivery_api.py','build_delivery_guide.py','smoke_java_delivery.py','migrate_delivery_v3.py','push_delivery_branch.py','check_java_settlement.py','recheck_settlement.py','check_settlement_contract.py','update_settlement_api.py','build_settlement_guide.py','smoke_java_settlement.py','push_settlement_branch.py','check_backend_regression.py','check_backend_flow.py','integration_ai_stub.py','integration_scenario.py','check_backend_contract.py','smoke_backend_current.py','build_backend_integration_guide.py','push_backend_integration_branch.py','check_java_lifecycle.py','check_lifecycle_ai_contract.py','update_lifecycle_api.py','build_lifecycle_guide.py','smoke_java_lifecycle.py','push_lifecycle_branch.py','update_direct_api.py','migrate_direct_v3.py','check_direct_ai_contract.py','smoke_java_direct.py','push_direct_branch.py','check_direct_backend_flow.py','check_direct_backend_contract.py','push_direct_integration_branch.py']:files.append(P/'scripts'/name)
for folder in ['docs/service-design-v3/diagrams','docs/service-design-v3/API','docs/service-design-v3/DB','docs/service-design-v3/integration','docs/implementation/02_profile','docs/implementation/03_draft','docs/implementation/03_consultation','docs/implementation/04_posting','docs/implementation/04_matching','docs/implementation/05_review','docs/implementation/05_contract_draft','docs/implementation/06_agreement','docs/implementation/07_change','docs/implementation/08_delivery','docs/implementation/09_settlement','docs/implementation/10_integration','docs/implementation/11_recruitment','docs/implementation/12_direct_invitation','docs/implementation/13_direct_integration']:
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
 if previous_phase=='12':
  archive=R/'archive/Java_구현_이전본_20261209';archive.mkdir(parents=True,exist_ok=True);dest=archive/'딸깍_Java_백엔드_직접초대단계_20261209.zip'
  if not dest.exists():shutil.copy2(output,dest)
guide='''딸깍 Java 최신 소스 ·13 직접 초대 전체 흐름 통합 검증

현재 검증·실행 방법:
project/docs/implementation/13_direct_integration/검증_사용법.txt
API 입력 형식: project/docs/service-design-v3/API/openapi.json

의뢰 초안·AI 상담 → 개발자 직접 초대·수락 → 계약 협의·양측 동의
→ 변경 합의2회 → 납품·AI 검수 안내 → 수정 요청·재납품·재검수
→ 지급 기록·개발자 재확인·보완·수령 확인 → 정산·프로젝트 완료.
공개 공고·지원서를 만들지 않고 같은 초대 원문과 계약 기준을 유지합니다.
최종3,257,000원·28일. 수정·재검수로 자동 추가되는 비용0원.
완료 이력에 계약3건·납품2건·검수2건·수정·지급/수령 기록을 보존합니다.

완료 시 승인된 변경 요청을 DONE으로 정리해 완료 이력과 맞췄습니다.
직접 초대 AI 작업의 참여 권한 재검사와 초대 수락 이력 표시를 보완했습니다.
미합의 요청을 자동 승인하거나 과거 완료 스냅샷을 변경하지 않습니다.

직접 초대20개·정산18개·공통8개 회귀 통과.
직접 초대와 기존 공고 경로를 각각 별도 프로젝트로 완료까지 재검증했습니다.
직접 초대 AI3종5쌍 + 기존 공고 AI5종7쌍을 공유 Python 모델로 확인했습니다.
공유 java-ai-handoff-v3.0.0 유지. 실제 모델 연결은 신수빈 담당입니다.
검증 계정·AI 응답·납품·지급 기록은 합성 자료입니다. 실제 송금은 없습니다.

DB63테이블 유지·추가 DDL 없음.08_direct_invitation_delta.sql까지 적용합니다.
검증은 격리 DB에서 수행하고 기존 실제 자료는 보존합니다.
서버: python scripts/dev.py java-v3
회귀: python scripts/check_java_lifecycle.py --direct-completion-only
통합: ai-service/.venv/bin/python scripts/check_direct_backend_flow.py
AI·완료 해시: ai-service/.venv/bin/python scripts/check_direct_backend_contract.py

기능 브랜치: feature/java-13-direct-project-integration
기반: feature/java-12-direct-draft-invitation
.env·비밀키·실행 DB·storage·빌드 파일 제외. 실제 수집 자료 ZIP은 별도입니다.
'''
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,str(p.relative_to(R)))
 z.writestr('먼저읽기.txt',guide);z.writestr('파일검증_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 z.writestr('현재단계.json',json.dumps({'phase':'13','next':'PAIR_FRONTEND_AND_MODEL_INTEGRATION','implemented_draft_operations':8,'implemented_consultation_operations':7,'implemented_posting_operations':4,'implemented_matching_operations':13,'implemented_review_operations':9,'implemented_contract_draft_operations':8,'implemented_agreement_operations':10,'implemented_change_operations':9,'implemented_delivery_operations':17,'implemented_settlement_operations':8,'implemented_lifecycle_operations':7,'implemented_direct_invitation_operations':7},ensure_ascii=False,indent=2))
with zipfile.ZipFile(output) as z:
 assert z.testzip() is None
 for name,digest in manifest.items():assert sha(z.read(name))==digest
checks={'status':'PASS','package':output.name,'files':len(files)+3,'bytes':output.stat().st_size,'sha256':sha(output.read_bytes()),'source_hashes':'PASS','CRC':'PASS','phase':'13','java_tests_passed':passed,'test_scope':{'direct_invitation':20,'settlement':18,'common':8},'previous_full_regression_tests':257,'previous_full_regression_reference':'project/docs/implementation/직접초대_전체검증.json','direct_integration_http_successes':direct_flow['http_event_count'],'direct_integration_negative_checks':len(direct_flow['negative_checks']),'public_integration_http_successes':flow['http_event_count'],'public_integration_negative_checks':len(flow['negative_checks']),'direct_ai_pairs':5,'public_ai_pairs':7,'current_ai_pairs':12,'direct_wire_responses_validated':5,'approved_changes_complete_before_snapshot':True,'unagreed_requests_auto_approved':False,'correction_automatic_fee_won':0,'final_direct_contract_amount_won':3257000,'database_tables':63,'current_feature_database_ddl_required':False,'shared_ai_contract':'UNCHANGED java-ai-handoff-v3.0.0','runtime_smoke':'PASS','old_database_unchanged':True,'real_model_calls':0,'actual_bank_transfers':0,'next':'PAIR_FRONTEND_AND_MODEL_INTEGRATION'}
(O/'최신소스_검증.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
(O/'읽어주세요.txt').write_text(guide)
print(json.dumps(checks,ensure_ascii=False))
