"""One current Java source package with verified full backend lifecycle and unchanged AI v3 contract."""
from pathlib import Path
import json,zipfile,hashlib,shutil
R=Path(__file__).resolve().parents[2];P=R/'project';O=R/'output/02_개발_최신';O.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
report=load(P/'docs/implementation/직접초대_전체검증.json');assert report['status']=='PASS'
passed=sum(int(s['tests'])-int(s['skipped']) for s in report['suites']);assert passed==257
ai=load(P/'docs/implementation/12_direct_invitation/AI_연동검증.json');assert ai['status']=='PASS' and ai['shared_contract_lock']=='UNCHANGED'
runtime=load(P/'docs/implementation/12_direct_invitation/실행확인.json');assert runtime['status']=='PASS' and runtime['cleanup']=='SYNTHETIC_ACCOUNTS_WITHDRAWN_HISTORY_RETAINED'
wire=load(P/'docs/implementation/12_direct_invitation/API_응답검증.json');assert wire['status']=='PASS' and wire['response_count']==5
flow=load(P/'docs/implementation/10_integration/전체흐름_검증.json');assert flow['status']=='PASS' and flow['http_event_count']==len(flow['http_events']) and len(flow['negative_checks'])==10
assert len(flow['ai_exchanges'])==7
for name,digest in report['production_source_sha256'].items():assert sha((P/name).read_bytes())==digest
files=[]
for folder in ['backend-java/src','backend-java/.mvn','contracts','ai-service/app','ai-service/tests']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and not set(p.parts)&{'__pycache__','.pytest_cache'} and p.suffix!='.pyc')
for name in ['pom.xml','mvnw','mvnw.cmd']:files.append(P/'backend-java'/name)
for name in ['.env.example','.gitignore','environment/versions.json','environment/Mac_사용자_시작안내.txt','environment/Windows_페어_시작안내.txt','ai-service/pyproject.toml','ai-service/uv.lock']:files.append(P/name)
for name in ['dev.py','service_env.py','init_env.py','bootstrap_uv.py','check_env.py','mysql_local.py','verify_mysql.py','install_mysql_macos.py','check_contract_lock.py','check_ai_contract_v3.py','check_java_auth.py','check_java_profile.py','check_java_draft.py','check_draft_ai_contract.py','prepare_v3_db.py','smoke_java_draft.py','package_java_profile.py','package_java_latest.py','update_draft_api.py','build_draft_guide.py','check_java_consultation.py','check_consultation_ai_contract.py','update_consultation_api.py','update_consultation_changes_api.py','build_consultation_guide.py','smoke_java_consultation.py','check_design_v3.py','check_java_posting.py','check_posting_ai_contract.py','update_posting_api.py','build_posting_guide.py','smoke_java_posting.py','check_java_matching.py','check_matching_ai_contract.py','update_matching_api.py','build_matching_guide.py','smoke_java_matching.py','migrate_matching_v3.py','push_matching_branch.py','check_java_review.py','check_review_ai_contract.py','update_review_api.py','build_review_guide.py','smoke_java_review.py','migrate_review_v3.py','push_review_branch.py','check_java_contract_draft.py','check_contract_draft_trace.py','update_contract_draft_api.py','build_contract_draft_guide.py','smoke_java_contract_draft.py','push_contract_draft_branch.py','check_java_agreement.py','check_confirmed_agreement_ai.py','update_agreement_api.py','build_agreement_guide.py','smoke_java_agreement.py','push_agreement_branch.py','check_java_change.py','check_change_ai_contract.py','update_change_api.py','build_change_guide.py','smoke_java_change.py','migrate_change_v3.py','push_change_branch.py','recheck_matching_for_change.py','check_java_delivery.py','check_delivery_ai_contract.py','update_delivery_api.py','build_delivery_guide.py','smoke_java_delivery.py','migrate_delivery_v3.py','push_delivery_branch.py','check_java_settlement.py','recheck_settlement.py','check_settlement_contract.py','update_settlement_api.py','build_settlement_guide.py','smoke_java_settlement.py','push_settlement_branch.py','check_backend_regression.py','check_backend_flow.py','integration_ai_stub.py','integration_scenario.py','check_backend_contract.py','smoke_backend_current.py','build_backend_integration_guide.py','push_backend_integration_branch.py','check_java_lifecycle.py','check_lifecycle_ai_contract.py','update_lifecycle_api.py','build_lifecycle_guide.py','smoke_java_lifecycle.py','push_lifecycle_branch.py','update_direct_api.py','migrate_direct_v3.py','check_direct_ai_contract.py','smoke_java_direct.py','push_direct_branch.py']:files.append(P/'scripts'/name)
for folder in ['docs/service-design-v3/diagrams','docs/service-design-v3/API','docs/service-design-v3/DB','docs/service-design-v3/integration','docs/implementation/02_profile','docs/implementation/03_draft','docs/implementation/03_consultation','docs/implementation/04_posting','docs/implementation/04_matching','docs/implementation/05_review','docs/implementation/05_contract_draft','docs/implementation/06_agreement','docs/implementation/07_change','docs/implementation/08_delivery','docs/implementation/09_settlement','docs/implementation/10_integration','docs/implementation/11_recruitment','docs/implementation/12_direct_invitation']:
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
 if previous_phase=='11':
  archive=R/'archive/Java_구현_이전본_20261208';archive.mkdir(parents=True,exist_ok=True);dest=archive/'딸깍_Java_백엔드_공고지원변경단계_20261208.zip'
  if not dest.exists():shutil.copy2(output,dest)
guide='''딸깍 Java 최신 소스 ·12 의뢰 초안 직접 초대

현재 구현·화면 연결·실행 방법:
project/docs/implementation/12_direct_invitation/API_사용법.txt
전체 입력 형식: project/docs/service-design-v3/API/openapi.json

의뢰 초안 → 아는 개발자 로그인 ID로 초대 → 개발자 수락 → 계약 협의.
기본48시간·미래 기한 지정·만료/거절/취소. 변경된 초대의 수락 차단.
초대 원문 불변 보존, 수락 후 원본 초안 잠금. 가짜 공고·지원서 생성 없음.
계약 초안의 금액·기간·모든 항목을 명시적으로 작성하고 동일 계약본에 양측 동의.
제출 후 수정은 새 초안 복사·옛 동의 무효. 추가 금액 자동 누적 없음.
기존 변경 합의·납품·수정 요청·재검수·지급 기록·수령 확인·프로젝트 완료 유지.

Java257개 통과(직접 초대19개 포함), 구형 고정 검사1개 제외.
직접 초대 계약의 REVIEW_GUIDE 요청·응답을 공유 Python 모델로 검증.
공유 java-ai-handoff-v3.0.0의41개 파일·규격 유지. 실제 모델 연결은 신수빈 담당.
합성 실행 계정·AI 응답은 실제 수집·학습·평가 정답 자료와 구분합니다.

DB: 기존01·03·04·05·06·07 다음08_direct_invitation_delta.sql 적용.
추가 테이블1개, 총63개. 기존 실제/합성 자료 보존.
서버: python scripts/dev.py java-v3
전체 검증: python scripts/check_java_lifecycle.py
직접 초대만: python scripts/check_java_lifecycle.py --direct-only
수빈 프런트: 직접 초대에서는 공고·지원서 ID 생략, workspaceId/stateEpoch로 계약 API 연결.

기능 브랜치: feature/java-12-direct-draft-invitation
기반: feature/java-11-recruitment-lifecycle
.env·비밀키·실행 DB·storage·빌드 파일 제외. 실제 수집 자료 ZIP은 별도 유지.
'''
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,str(p.relative_to(R)))
 z.writestr('먼저읽기.txt',guide);z.writestr('파일검증_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 z.writestr('현재단계.json',json.dumps({'phase':'12','next':'PAIR_FRONTEND_AND_MODEL_INTEGRATION','implemented_draft_operations':8,'implemented_consultation_operations':7,'implemented_posting_operations':4,'implemented_matching_operations':13,'implemented_review_operations':9,'implemented_contract_draft_operations':8,'implemented_agreement_operations':10,'implemented_change_operations':9,'implemented_delivery_operations':17,'implemented_settlement_operations':8,'implemented_lifecycle_operations':7,'implemented_direct_invitation_operations':7},ensure_ascii=False,indent=2))
with zipfile.ZipFile(output) as z:
 assert z.testzip() is None
 for name,digest in manifest.items():assert sha(z.read(name))==digest
checks={'status':'PASS','package':output.name,'files':len(files)+3,'bytes':output.stat().st_size,'sha256':sha(output.read_bytes()),'source_hashes':'PASS','CRC':'PASS','java_tests_passed':passed,'legacy_fixture_test_skipped':1,'new_lifecycle_http_scenarios':24,'lifecycle_operations':7,'lifecycle_ai_pairs':5,'direct_invitation_http_scenarios':19,'direct_invitation_ai_pairs':1,'direct_invitation_wire_responses_validated':5,'database_tables':63,'new_settlement_http_scenarios':17,'settlement_operations':8,'completion_history_hash_validated':True,'new_delivery_http_scenarios':25,'delivery_operations':17,'review_guide_python_validated_pairs':2,'new_change_http_scenarios':21,'new_agreement_http_scenarios':23,'new_contract_draft_http_scenarios':22,'new_review_http_scenarios':21,'new_matching_http_scenarios':21,'posting_http_scenarios':10,'consultation_to_publish_scenarios':1,'consultation_http_scenarios_total':21,'draft_operations':8,'python_validated_consult_request_response_pairs':2,'consultation_operations':7,'posting_operations':4,'matching_operations':13,'posting_scope_python_validated':True,'recommendation_request_response_python_validated':True,'application_answers_python_validated':True,'agreement_operations':10,'confirmed_agreement_python_validated':True,'contract_draft_operations':8,'contract_draft_trace_validated':True,'change_operations':9,'change_request_response_python_validated_pairs':2,'current_feature_database_ddl_required':True,'review_operations':9,'compare_request_response_python_validated_pairs':2,'database_additive_columns':13,'shared_ai_contract':'UNCHANGED v3.0.0','phase':'12','next':'PAIR_FRONTEND_AND_MODEL_INTEGRATION','single_project_http_successes':flow['http_event_count'],'negative_http_checks':len(flow['negative_checks']),'five_task_ai_pairs':7,'runtime_smoke':'PASS','old_database_unchanged':True}
(O/'최신소스_검증.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
(O/'읽어주세요.txt').write_text(guide)
print(json.dumps(checks,ensure_ascii=False))
