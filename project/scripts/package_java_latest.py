"""One current Java source package with verified contract draft slice and unchanged AI v3 contract."""
from pathlib import Path
import json,zipfile,hashlib,shutil
R=Path(__file__).resolve().parents[2];P=R/'project';O=R/'output/02_개발_최신';O.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
report=load(P/'docs/implementation/계약초안_협의반영_검증결과.json');assert report['status']=='PASS'
passed=sum(int(s['tests'])-int(s['skipped']) for s in report['suites']);assert passed==128
ai=load(P/'docs/implementation/05_contract_draft/AI_출처연동검증.json');assert ai['status']=='PASS' and ai['shared_contract_lock']=='UNCHANGED'
runtime=load(P/'docs/implementation/05_contract_draft/실행확인.json');assert runtime['status']=='PASS' and runtime['cleanup']=='SYNTHETIC_NEGOTIATION_CLOSED_ACCOUNTS_WITHDRAWN_AUDIT_RETAINED'
files=[]
for folder in ['backend-java/src','backend-java/.mvn','contracts','ai-service/app','ai-service/tests']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and not set(p.parts)&{'__pycache__','.pytest_cache'} and p.suffix!='.pyc')
for name in ['pom.xml','mvnw','mvnw.cmd']:files.append(P/'backend-java'/name)
for name in ['.env.example','.gitignore','environment/versions.json','environment/Mac_사용자_시작안내.txt','environment/Windows_페어_시작안내.txt','ai-service/pyproject.toml','ai-service/uv.lock']:files.append(P/name)
for name in ['dev.py','service_env.py','init_env.py','bootstrap_uv.py','check_env.py','mysql_local.py','verify_mysql.py','install_mysql_macos.py','check_contract_lock.py','check_ai_contract_v3.py','check_java_auth.py','check_java_profile.py','check_java_draft.py','check_draft_ai_contract.py','prepare_v3_db.py','smoke_java_draft.py','package_java_profile.py','package_java_latest.py','update_draft_api.py','build_draft_guide.py','check_java_consultation.py','check_consultation_ai_contract.py','update_consultation_api.py','update_consultation_changes_api.py','build_consultation_guide.py','smoke_java_consultation.py','check_design_v3.py','check_java_posting.py','check_posting_ai_contract.py','update_posting_api.py','build_posting_guide.py','smoke_java_posting.py','check_java_matching.py','check_matching_ai_contract.py','update_matching_api.py','build_matching_guide.py','smoke_java_matching.py','migrate_matching_v3.py','push_matching_branch.py','check_java_review.py','check_review_ai_contract.py','update_review_api.py','build_review_guide.py','smoke_java_review.py','migrate_review_v3.py','push_review_branch.py','check_java_contract_draft.py','check_contract_draft_trace.py','update_contract_draft_api.py','build_contract_draft_guide.py','smoke_java_contract_draft.py','push_contract_draft_branch.py']:files.append(P/'scripts'/name)
for folder in ['docs/service-design-v3/diagrams','docs/service-design-v3/API','docs/service-design-v3/DB','docs/service-design-v3/integration','docs/implementation/02_profile','docs/implementation/03_draft','docs/implementation/03_consultation','docs/implementation/04_posting','docs/implementation/04_matching','docs/implementation/05_review','docs/implementation/05_contract_draft']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and p.suffix in ['.json','.sql','.txt','.html','.pdf','.svg','.mmd','.dot'])
for name in ['Java_구현순서.json','Java_백엔드_구현계획.html','AI상담_구현결과.pdf','공고등록_구현결과.pdf','매칭지원_구현결과.pdf','프로필_공통변경_검증결과.json','초안_항목_검증결과.json','상담_작업_검증결과.json','공고_등록조회_검증결과.json','매칭_지원_검증결과.json','GitLab_작업규칙.txt','제안검토_조건협의_검증결과.json','제안검토_구현결과.pdf','계약초안_협의반영_검증결과.json','계약초안_구현결과.pdf']:files.append(P/'docs/implementation'/name)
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
 if previous_phase=='05A':
  archive=R/'archive/Java_구현_이전본_20261207';archive.mkdir(parents=True,exist_ok=True);dest=archive/'딸깍_Java_백엔드_제안검토단계_20261207.zip'
  if not dest.exists():shutil.copy2(output,dest)
guide='''딸깍 Java 최신 소스 ·05B 협의 조건 선택·계약 초안

먼저 project/docs/implementation/계약초안_구현결과.pdf를 읽으세요.
사용법·수빈 연동: project/docs/implementation/05_contract_draft/API_사용법.txt

선정 요청·개발자 수락 → 두 당사자 작업 공간 → 최초 계약 초안 → 선택한 조건 반영.
최신 공고·지원서·검토 버전·최신 답변·질문 버전·초안 버전·작업 공간 버전을 검사합니다.
선택한 답변 전체를 반영합니다. 원견적+선택한 최신 추가분으로 재계산해 재반영해도 중복 가산하지 않습니다.
새 답변으로 교체하면 이전 추가분이 대체되고, 선택 해제하면 원금액/기간/조건으로 복구합니다.
원지원서·답변 이력은 보존하고 선택 출처·변경 전후 감사 이력을 저장합니다.
사장님만 초안 반영, 해당 개발자만 선정 수락, 두 당사자만 조회합니다.
새 답변/취소/개정 시 기존 초안의 basisCurrent=false. 자동 계약 확정·동의 없음.

Java128개 통과·구형 고정 검사1개 제외. 합성 테스트와 실제 맥 DB 저장 검증을 통과했습니다.
선택 출처·금액/기간 계산과 기존 상담/추천/분석의 Python v3 연동 검증을 유지합니다.
실제 AI 모델은 수빈 연결 필요. 합성 검증 자료는 실제 수집/학습·평가 정답이 아닙니다.

DB62테이블 유지·이번 기능은 추가 DDL 없음.
빈 DB:01_schema_mysql84.sql →03_immutability.sql →04_matching_delta.sql →05_review_delta.sql.
기존 개발 DB 준비: project에서 python3 scripts/dev.py db-v3-prepare. 원본 scope_dev 보존.
실행: python3 scripts/dev.py java-v3
검사: python3 scripts/check_java_contract_draft.py
출처·규격: ai-service/.venv/bin/python scripts/check_contract_draft_trace.py
java-ai-handoff-v3.0.0 유지. .env·비밀키·실행 DB·storage·도구/빌드 파일 제외.
실제 수집 자료는 별도 Java_자료_최신_통합.zip에 있습니다.

기능 브랜치: feature/java-05b-selected-conditions-contract-draft
기반: feature/java-05a-proposal-review-clarifications
다음06: 계약 조건 보완·전체안 제출·양측 동일 계약본 동의.
'''
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,str(p.relative_to(R)))
 z.writestr('먼저읽기.txt',guide);z.writestr('파일검증_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 z.writestr('현재단계.json',json.dumps({'phase':'05B','next':'06','implemented_draft_operations':8,'implemented_consultation_operations':7,'implemented_posting_operations':4,'implemented_matching_operations':13,'implemented_review_operations':9,'implemented_contract_draft_operations':8},ensure_ascii=False,indent=2))
with zipfile.ZipFile(output) as z:
 assert z.testzip() is None
 for name,digest in manifest.items():assert sha(z.read(name))==digest
checks={'status':'PASS','package':output.name,'files':len(files)+3,'bytes':output.stat().st_size,'sha256':sha(output.read_bytes()),'source_hashes':'PASS','CRC':'PASS','java_tests_passed':passed,'legacy_fixture_test_skipped':1,'new_contract_draft_http_scenarios':22,'new_review_http_scenarios':21,'new_matching_http_scenarios':21,'posting_http_scenarios':10,'consultation_to_publish_scenarios':1,'consultation_http_scenarios_total':21,'draft_operations':8,'python_validated_consult_request_response_pairs':2,'consultation_operations':7,'posting_operations':4,'matching_operations':13,'posting_scope_python_validated':True,'recommendation_request_response_python_validated':True,'application_answers_python_validated':True,'contract_draft_operations':8,'contract_draft_trace_validated':True,'current_feature_database_ddl_required':False,'review_operations':9,'compare_request_response_python_validated_pairs':2,'database_additive_columns':8,'shared_ai_contract':'UNCHANGED v3.0.0','phase':'05B','next':'06','runtime_smoke':'PASS','old_database_unchanged':True}
(O/'최신소스_검증.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
(O/'읽어주세요.txt').write_text('최신 소스: 딸깍_Java_백엔드_최신.zip\n먼저 ZIP 안 project/docs/implementation/계약초안_구현결과.pdf를 읽으세요.\n선정 수락·협의 조건의 계약 초안 반영·금액 재계산까지 구현했습니다.\nJava128개·공유 규격·맥 DB 실행 검증 통과. 실제 AI 모델은 수빈 연결 필요.\n이번 기능은 새 DDL 없음. 원본 DB 보존.\nGitLab 기능 브랜치: feature/java-05b-selected-conditions-contract-draft\n다음06: 계약 조건 보완·전체안 제출·양측 동의.\n')
print(json.dumps(checks,ensure_ascii=False))
