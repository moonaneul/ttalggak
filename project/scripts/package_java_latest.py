"""One current Java source package with verified contract draft slice and unchanged AI v3 contract."""
from pathlib import Path
import json,zipfile,hashlib,shutil
R=Path(__file__).resolve().parents[2];P=R/'project';O=R/'output/02_개발_최신';O.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
report=load(P/'docs/implementation/계약동의_확정_검증결과.json');assert report['status']=='PASS'
passed=sum(int(s['tests'])-int(s['skipped']) for s in report['suites']);assert passed==151
ai=load(P/'docs/implementation/06_agreement/AI_확정계약_연동검증.json');assert ai['status']=='PASS' and ai['shared_contract_lock']=='UNCHANGED'
runtime=load(P/'docs/implementation/06_agreement/실행확인.json');assert runtime['status']=='PASS' and runtime['cleanup']=='SYNTHETIC_ACCOUNTS_WITHDRAWN_WORKSPACE_MEMBERS_ARCHIVED_CONFIRMED_HISTORY_RETAINED'
files=[]
for folder in ['backend-java/src','backend-java/.mvn','contracts','ai-service/app','ai-service/tests']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and not set(p.parts)&{'__pycache__','.pytest_cache'} and p.suffix!='.pyc')
for name in ['pom.xml','mvnw','mvnw.cmd']:files.append(P/'backend-java'/name)
for name in ['.env.example','.gitignore','environment/versions.json','environment/Mac_사용자_시작안내.txt','environment/Windows_페어_시작안내.txt','ai-service/pyproject.toml','ai-service/uv.lock']:files.append(P/name)
for name in ['dev.py','service_env.py','init_env.py','bootstrap_uv.py','check_env.py','mysql_local.py','verify_mysql.py','install_mysql_macos.py','check_contract_lock.py','check_ai_contract_v3.py','check_java_auth.py','check_java_profile.py','check_java_draft.py','check_draft_ai_contract.py','prepare_v3_db.py','smoke_java_draft.py','package_java_profile.py','package_java_latest.py','update_draft_api.py','build_draft_guide.py','check_java_consultation.py','check_consultation_ai_contract.py','update_consultation_api.py','update_consultation_changes_api.py','build_consultation_guide.py','smoke_java_consultation.py','check_design_v3.py','check_java_posting.py','check_posting_ai_contract.py','update_posting_api.py','build_posting_guide.py','smoke_java_posting.py','check_java_matching.py','check_matching_ai_contract.py','update_matching_api.py','build_matching_guide.py','smoke_java_matching.py','migrate_matching_v3.py','push_matching_branch.py','check_java_review.py','check_review_ai_contract.py','update_review_api.py','build_review_guide.py','smoke_java_review.py','migrate_review_v3.py','push_review_branch.py','check_java_contract_draft.py','check_contract_draft_trace.py','update_contract_draft_api.py','build_contract_draft_guide.py','smoke_java_contract_draft.py','push_contract_draft_branch.py','check_java_agreement.py','check_confirmed_agreement_ai.py','update_agreement_api.py','build_agreement_guide.py','smoke_java_agreement.py','push_agreement_branch.py']:files.append(P/'scripts'/name)
for folder in ['docs/service-design-v3/diagrams','docs/service-design-v3/API','docs/service-design-v3/DB','docs/service-design-v3/integration','docs/implementation/02_profile','docs/implementation/03_draft','docs/implementation/03_consultation','docs/implementation/04_posting','docs/implementation/04_matching','docs/implementation/05_review','docs/implementation/05_contract_draft','docs/implementation/06_agreement']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and p.suffix in ['.json','.sql','.txt','.html','.pdf','.svg','.mmd','.dot'])
for name in ['Java_구현순서.json','Java_백엔드_구현계획.html','AI상담_구현결과.pdf','공고등록_구현결과.pdf','매칭지원_구현결과.pdf','프로필_공통변경_검증결과.json','초안_항목_검증결과.json','상담_작업_검증결과.json','공고_등록조회_검증결과.json','매칭_지원_검증결과.json','GitLab_작업규칙.txt','제안검토_조건협의_검증결과.json','제안검토_구현결과.pdf','계약초안_협의반영_검증결과.json','계약초안_구현결과.pdf','계약동의_확정_검증결과.json','계약확정_구현결과.pdf']:files.append(P/'docs/implementation'/name)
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
 if previous_phase=='05B':
  archive=R/'archive/Java_구현_이전본_20261207';archive.mkdir(parents=True,exist_ok=True);dest=archive/'딸깍_Java_백엔드_계약초안단계_20261207.zip'
  if not dest.exists():shutil.copy2(output,dest)
guide='''딸깍 Java 최신 소스 ·06 계약 조건 보완·동일 계약본 양측 동의·확정

먼저 project/docs/implementation/계약확정_구현결과.pdf를 읽으세요.
사용법·수빈 연동: project/docs/implementation/06_agreement/API_사용법.txt

최신 협의 조건 반영 → 검수/지급/소스 전달 등 조건 보완 → 전체안 확인 → 제출하며 동의 → 상대방 동일 계약본 동의.
제출자 SUBMIT과 개발자 ACCEPT를 동일 전체 계약 해시에 연결하고 계약 CONFIRMED·작업 공간 DEVELOPING을 함께 저장합니다.
기한·최신 공고/지원서/협의 답변·초안 버전·작업 공간 epoch·전체 SHA를 재검사합니다.
답변/조건이 바뀌면 이전 계약안 STALE. 새 초안에 최신 조건을 반영하고 새 동의를 받아야 합니다.
원견적+현재 선택분으로 금액/기간을 재계산해 중복 가산을 막습니다.
확정본·하위 조건·동의 이력은 보존하고, 개발자 거절·제출자 철회·계약안 이력을 지원합니다.

Java151개 통과·구형 고정 검사1개 제외. 실제 격리 MySQL과 맥 서버 실행을 확인했습니다.
확정 계약 전체 해시·동일 해시의 양측 증빙·v3 Agreement/출처 투영을 Python으로 검증했습니다.
공유 java-ai-handoff-v3.0.0 유지. 실제 모델 연결은 수빈 담당입니다.
합성 검증 자료는 실제 수집/학습·평가 정답과 구분합니다.

DB62테이블 유지·이번 기능은 추가 DDL 없음.
빈 DB:01_schema_mysql84.sql →03_immutability.sql →04_matching_delta.sql →05_review_delta.sql.
개발 DB 준비: project에서 python3 scripts/dev.py db-v3-prepare. 원본 scope_dev 보존.
실행: python3 scripts/dev.py java-v3
맥 격리 DB 검사: python3 scripts/check_java_agreement.py
AI 연동 규격: ai-service/.venv/bin/python scripts/check_confirmed_agreement_ai.py
.env·비밀키·실행 DB·storage·도구/빌드 파일 제외. 실제 수집 자료는 별도 Java_자료_최신_통합.zip.

기능 브랜치: feature/java-06-agreement-consent-confirmation
기반: feature/java-05b-selected-conditions-contract-draft
다음07: 추가 요청 비교·변경 계약 합의.
'''
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,str(p.relative_to(R)))
 z.writestr('먼저읽기.txt',guide);z.writestr('파일검증_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 z.writestr('현재단계.json',json.dumps({'phase':'06','next':'07','implemented_draft_operations':8,'implemented_consultation_operations':7,'implemented_posting_operations':4,'implemented_matching_operations':13,'implemented_review_operations':9,'implemented_contract_draft_operations':8,'implemented_agreement_operations':10},ensure_ascii=False,indent=2))
with zipfile.ZipFile(output) as z:
 assert z.testzip() is None
 for name,digest in manifest.items():assert sha(z.read(name))==digest
checks={'status':'PASS','package':output.name,'files':len(files)+3,'bytes':output.stat().st_size,'sha256':sha(output.read_bytes()),'source_hashes':'PASS','CRC':'PASS','java_tests_passed':passed,'legacy_fixture_test_skipped':1,'new_agreement_http_scenarios':23,'new_contract_draft_http_scenarios':22,'new_review_http_scenarios':21,'new_matching_http_scenarios':21,'posting_http_scenarios':10,'consultation_to_publish_scenarios':1,'consultation_http_scenarios_total':21,'draft_operations':8,'python_validated_consult_request_response_pairs':2,'consultation_operations':7,'posting_operations':4,'matching_operations':13,'posting_scope_python_validated':True,'recommendation_request_response_python_validated':True,'application_answers_python_validated':True,'agreement_operations':10,'confirmed_agreement_python_validated':True,'contract_draft_operations':8,'contract_draft_trace_validated':True,'current_feature_database_ddl_required':False,'review_operations':9,'compare_request_response_python_validated_pairs':2,'database_additive_columns':8,'shared_ai_contract':'UNCHANGED v3.0.0','phase':'06','next':'07','runtime_smoke':'PASS','old_database_unchanged':True}
(O/'최신소스_검증.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
(O/'읽어주세요.txt').write_text('최신 소스: 딸깍_Java_백엔드_최신.zip\n먼저 ZIP 안 project/docs/implementation/계약확정_구현결과.pdf를 읽으세요.\n계약 조건 보완·동일 계약본 양측 동의·확정까지 구현했습니다.\nJava151개·확정 계약 AI v3 규격·맥 DB 실행 검증 통과. 실제 모델 연결은 수빈 담당입니다.\n이번 기능은 새 DDL 없음. 원본 DB 보존.\nGitLab 기능 브랜치: feature/java-06-agreement-consent-confirmation\n다음07: 추가 요청 비교·변경 계약 합의.\n')
print(json.dumps(checks,ensure_ascii=False))
