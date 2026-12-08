"""One current Java source package with verified contract draft slice and unchanged AI v3 contract."""
from pathlib import Path
import json,zipfile,hashlib,shutil
R=Path(__file__).resolve().parents[2];P=R/'project';O=R/'output/02_개발_최신';O.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
report=load(P/'docs/implementation/정산_프로젝트완료_검증결과.json');assert report['status']=='PASS'
passed=sum(int(s['tests'])-int(s['skipped']) for s in report['suites']);assert passed==212
ai=load(P/'docs/implementation/09_settlement/완료_AI규격검증.json');assert ai['status']=='PASS' and ai['shared_contract_lock']=='UNCHANGED'
runtime=load(P/'docs/implementation/09_settlement/실행확인.json');assert runtime['status']=='PASS' and runtime['cleanup']=='SYNTHETIC_ACCOUNTS_WITHDRAWN_WORKSPACE_MEMBERS_ARCHIVED_CONFIRMED_HISTORY_RETAINED'
files=[]
for folder in ['backend-java/src','backend-java/.mvn','contracts','ai-service/app','ai-service/tests']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and not set(p.parts)&{'__pycache__','.pytest_cache'} and p.suffix!='.pyc')
for name in ['pom.xml','mvnw','mvnw.cmd']:files.append(P/'backend-java'/name)
for name in ['.env.example','.gitignore','environment/versions.json','environment/Mac_사용자_시작안내.txt','environment/Windows_페어_시작안내.txt','ai-service/pyproject.toml','ai-service/uv.lock']:files.append(P/name)
for name in ['dev.py','service_env.py','init_env.py','bootstrap_uv.py','check_env.py','mysql_local.py','verify_mysql.py','install_mysql_macos.py','check_contract_lock.py','check_ai_contract_v3.py','check_java_auth.py','check_java_profile.py','check_java_draft.py','check_draft_ai_contract.py','prepare_v3_db.py','smoke_java_draft.py','package_java_profile.py','package_java_latest.py','update_draft_api.py','build_draft_guide.py','check_java_consultation.py','check_consultation_ai_contract.py','update_consultation_api.py','update_consultation_changes_api.py','build_consultation_guide.py','smoke_java_consultation.py','check_design_v3.py','check_java_posting.py','check_posting_ai_contract.py','update_posting_api.py','build_posting_guide.py','smoke_java_posting.py','check_java_matching.py','check_matching_ai_contract.py','update_matching_api.py','build_matching_guide.py','smoke_java_matching.py','migrate_matching_v3.py','push_matching_branch.py','check_java_review.py','check_review_ai_contract.py','update_review_api.py','build_review_guide.py','smoke_java_review.py','migrate_review_v3.py','push_review_branch.py','check_java_contract_draft.py','check_contract_draft_trace.py','update_contract_draft_api.py','build_contract_draft_guide.py','smoke_java_contract_draft.py','push_contract_draft_branch.py','check_java_agreement.py','check_confirmed_agreement_ai.py','update_agreement_api.py','build_agreement_guide.py','smoke_java_agreement.py','push_agreement_branch.py','check_java_change.py','check_change_ai_contract.py','update_change_api.py','build_change_guide.py','smoke_java_change.py','migrate_change_v3.py','push_change_branch.py','recheck_matching_for_change.py','check_java_delivery.py','check_delivery_ai_contract.py','update_delivery_api.py','build_delivery_guide.py','smoke_java_delivery.py','migrate_delivery_v3.py','push_delivery_branch.py','check_java_settlement.py','recheck_settlement.py','check_settlement_contract.py','update_settlement_api.py','build_settlement_guide.py','smoke_java_settlement.py','push_settlement_branch.py']:files.append(P/'scripts'/name)
for folder in ['docs/service-design-v3/diagrams','docs/service-design-v3/API','docs/service-design-v3/DB','docs/service-design-v3/integration','docs/implementation/02_profile','docs/implementation/03_draft','docs/implementation/03_consultation','docs/implementation/04_posting','docs/implementation/04_matching','docs/implementation/05_review','docs/implementation/05_contract_draft','docs/implementation/06_agreement','docs/implementation/07_change','docs/implementation/08_delivery','docs/implementation/09_settlement']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and p.suffix in ['.json','.sql','.txt','.html','.pdf','.svg','.mmd','.dot'])
for name in ['Java_구현순서.json','Java_백엔드_구현계획.html','AI상담_구현결과.pdf','공고등록_구현결과.pdf','매칭지원_구현결과.pdf','프로필_공통변경_검증결과.json','초안_항목_검증결과.json','상담_작업_검증결과.json','공고_등록조회_검증결과.json','매칭_지원_검증결과.json','GitLab_작업규칙.txt','제안검토_조건협의_검증결과.json','제안검토_구현결과.pdf','계약초안_협의반영_검증결과.json','계약초안_구현결과.pdf','계약동의_확정_검증결과.json','계약확정_구현결과.pdf','추가요청_변경합의_검증결과.json','변경합의_구현결과.pdf','납품_수정_재검수_검증결과.json','납품검수_구현결과.pdf','정산_프로젝트완료_검증결과.json','정산완료_구현결과.pdf']:files.append(P/'docs/implementation'/name)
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
 if previous_phase=='08':
  archive=R/'archive/Java_구현_이전본_20261208';archive.mkdir(parents=True,exist_ok=True);dest=archive/'딸깍_Java_백엔드_납품검수단계_20261208.zip'
  if not dest.exists():shutil.copy2(output,dest)
guide='''딸깍 Java 최신 소스 ·09 정산·프로젝트 완료

먼저 project/docs/implementation/정산완료_구현결과.pdf를 읽으세요.
사용법·화면 연결: project/docs/implementation/09_settlement/API_사용법.txt

검수 완료 → 정산 시작 → 사장님 외부 지급 기록 → 개발자 수령 확인 → 정산 → 프로젝트 완료.
최신 확정 계약 전체 SHA·금액·검수 완료 납품본·검수 버전으로 정산 기준을 고정합니다.
분할 지급은 개발자가 수령 확인한 금액만 합산합니다.
재확인 사유·기존 기록·보완 기록을 연결해 보존하고 중복 합산하지 않습니다.
계약 총액=수령 확인 합계, 대기/미해결0이어야 완료할 수 있습니다.
수정·재납품에 추가 비용이 자동 붙지 않습니다.
완료 화면 API는 최종 계약·최초/변경 계약 동의·납품/수정·관찰/재검수·지급/수령 이력을 제공합니다.
전체 완료 요약은 SHA256으로 고정하고 완료 후 조회 전용으로 유지합니다.
실제 송금·에스크로는 후속 범위이며 이번 구현은 외부 지급 기록·수령 확인입니다.

Java212개 통과·구형 고정 검사1개 제외.
전체 회귀 검증+정산 테스트 환경 보완 후 독립 재검증 결과이며 실제 기능 소스는 동일합니다.
맥 서버에서도325만7천원 계약의 수정/재검수 이후 지급·수령·완료·양측 동일 요약을 확인했습니다.
AI 공유 java-ai-handoff-v3.0.0 유지, REVIEW_GUIDE 요청/응답2쌍·완료 해시/이력 검증.
성공 AI 응답·완료 예시는 합성 검증 자료입니다. 실제 모델 연결은 신수빈 담당입니다.
합성 검증 자료는 실제 수집/학습·평가 정답과 구분합니다.

DB62테이블 유지·이번 추가 DDL 없음. Java08의07_delivery_delta.sql까지 사용합니다.
빈 DB:01_schema_mysql84.sql →03_immutability.sql →04_matching_delta.sql
 →05_review_delta.sql →06_change_delta.sql →07_delivery_delta.sql.
준비: project에서 python3 scripts/dev.py db-v3-prepare. 원본 scope_dev 보존.
서버: python3 scripts/dev.py java-v3
전체 격리 검증: python3 scripts/check_java_settlement.py
AI·완료 이력 검증: ai-service/.venv/bin/python scripts/check_settlement_contract.py
.env·비밀키·실행 DB·storage·도구/빌드 파일 제외.
실제 수집 자료는 별도 Java_자료_최신_통합.zip.

기능 브랜치: feature/java-09-settlement-completion
기반: feature/java-08-delivery-review
다음10: 통합 시연·예외 흐름·페어 실제 모델 통합.
'''
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,str(p.relative_to(R)))
 z.writestr('먼저읽기.txt',guide);z.writestr('파일검증_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 z.writestr('현재단계.json',json.dumps({'phase':'09','next':'10','implemented_draft_operations':8,'implemented_consultation_operations':7,'implemented_posting_operations':4,'implemented_matching_operations':13,'implemented_review_operations':9,'implemented_contract_draft_operations':8,'implemented_agreement_operations':10,'implemented_change_operations':9,'implemented_delivery_operations':17,'implemented_settlement_operations':8},ensure_ascii=False,indent=2))
with zipfile.ZipFile(output) as z:
 assert z.testzip() is None
 for name,digest in manifest.items():assert sha(z.read(name))==digest
checks={'status':'PASS','package':output.name,'files':len(files)+3,'bytes':output.stat().st_size,'sha256':sha(output.read_bytes()),'source_hashes':'PASS','CRC':'PASS','java_tests_passed':passed,'legacy_fixture_test_skipped':1,'new_settlement_http_scenarios':16,'settlement_operations':8,'completion_history_hash_validated':True,'new_delivery_http_scenarios':24,'delivery_operations':17,'review_guide_python_validated_pairs':2,'new_change_http_scenarios':21,'new_agreement_http_scenarios':23,'new_contract_draft_http_scenarios':22,'new_review_http_scenarios':21,'new_matching_http_scenarios':21,'posting_http_scenarios':10,'consultation_to_publish_scenarios':1,'consultation_http_scenarios_total':21,'draft_operations':8,'python_validated_consult_request_response_pairs':2,'consultation_operations':7,'posting_operations':4,'matching_operations':13,'posting_scope_python_validated':True,'recommendation_request_response_python_validated':True,'application_answers_python_validated':True,'agreement_operations':10,'confirmed_agreement_python_validated':True,'contract_draft_operations':8,'contract_draft_trace_validated':True,'change_operations':9,'change_request_response_python_validated_pairs':2,'current_feature_database_ddl_required':False,'review_operations':9,'compare_request_response_python_validated_pairs':2,'database_additive_columns':13,'shared_ai_contract':'UNCHANGED v3.0.0','phase':'09','next':'10','runtime_smoke':'PASS','old_database_unchanged':True}
(O/'최신소스_검증.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
(O/'읽어주세요.txt').write_text('최신 소스: 딸깍_Java_백엔드_최신.zip\n먼저 ZIP 안 project/docs/implementation/정산완료_구현결과.pdf를 읽으세요.\n외부 지급 기록·수령 확인·정산·불변 프로젝트 완료 이력까지 구현했습니다.\nJava212개·AI v3 규격·맥 DB 저장 검증 통과. 실제 모델 연결은 수빈 담당입니다.\n기존62테이블 사용·이번 DDL 없음·원본 DB 보존.\nGitLab 기능 브랜치: feature/java-09-settlement-completion\n다음10: 통합 시연·페어 모델 통합·마무리.\n')
print(json.dumps(checks,ensure_ascii=False))
