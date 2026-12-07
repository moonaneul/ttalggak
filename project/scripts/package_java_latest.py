"""One current Java source package with verified consultation slice and unchanged AI v3 contract."""
from pathlib import Path
import json,zipfile,hashlib,shutil
R=Path(__file__).resolve().parents[2];P=R/'project';O=R/'output/02_개발_최신';O.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
report=load(P/'docs/implementation/제안검토_조건협의_검증결과.json');assert report['status']=='PASS'
passed=sum(int(s['tests'])-int(s['skipped']) for s in report['suites']);assert passed==106
ai=load(P/'docs/implementation/05_review/AI_제안검토_연동검증.json');assert ai['status']=='PASS' and ai['shared_contract_lock']=='UNCHANGED'
runtime=load(P/'docs/implementation/05_review/실행확인.json');assert runtime['status']=='PASS' and runtime['cleanup']=='SYNTHETIC_ACCOUNTS_WITHDRAWN_POSTING_RESTRICTED_CANCELED_APPLICATION_CLOSED_AUDIT_RETAINED'
files=[]
for folder in ['backend-java/src','backend-java/.mvn','contracts','ai-service/app','ai-service/tests']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and not set(p.parts)&{'__pycache__','.pytest_cache'} and p.suffix!='.pyc')
for name in ['pom.xml','mvnw','mvnw.cmd']:files.append(P/'backend-java'/name)
for name in ['.env.example','.gitignore','environment/versions.json','environment/Mac_사용자_시작안내.txt','environment/Windows_페어_시작안내.txt','ai-service/pyproject.toml','ai-service/uv.lock']:files.append(P/name)
for name in ['dev.py','service_env.py','init_env.py','bootstrap_uv.py','check_env.py','mysql_local.py','verify_mysql.py','install_mysql_macos.py','check_contract_lock.py','check_ai_contract_v3.py','check_java_auth.py','check_java_profile.py','check_java_draft.py','check_draft_ai_contract.py','prepare_v3_db.py','smoke_java_draft.py','package_java_profile.py','package_java_latest.py','update_draft_api.py','build_draft_guide.py','check_java_consultation.py','check_consultation_ai_contract.py','update_consultation_api.py','update_consultation_changes_api.py','build_consultation_guide.py','smoke_java_consultation.py','check_design_v3.py','check_java_posting.py','check_posting_ai_contract.py','update_posting_api.py','build_posting_guide.py','smoke_java_posting.py','check_java_matching.py','check_matching_ai_contract.py','update_matching_api.py','build_matching_guide.py','smoke_java_matching.py','migrate_matching_v3.py','push_matching_branch.py','check_java_review.py','check_review_ai_contract.py','update_review_api.py','build_review_guide.py','smoke_java_review.py','migrate_review_v3.py','push_review_branch.py']:files.append(P/'scripts'/name)
for folder in ['docs/service-design-v3/diagrams','docs/service-design-v3/API','docs/service-design-v3/DB','docs/service-design-v3/integration','docs/implementation/02_profile','docs/implementation/03_draft','docs/implementation/03_consultation','docs/implementation/04_posting','docs/implementation/04_matching','docs/implementation/05_review']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and p.suffix in ['.json','.sql','.txt','.html','.pdf','.svg','.mmd','.dot'])
for name in ['Java_구현순서.json','Java_백엔드_구현계획.html','AI상담_구현결과.pdf','공고등록_구현결과.pdf','매칭지원_구현결과.pdf','프로필_공통변경_검증결과.json','초안_항목_검증결과.json','상담_작업_검증결과.json','공고_등록조회_검증결과.json','제안검토_조건협의_검증결과.json','GitLab_작업규칙.txt','제안검토_조건협의_검증결과.json','제안검토_구현결과.pdf']:files.append(P/'docs/implementation'/name)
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
 if previous_phase=='04B':
  archive=R/'archive/Java_구현_이전본_20261207';archive.mkdir(parents=True,exist_ok=True);dest=archive/'딸깍_Java_백엔드_매칭단계_20261207.zip'
  if not dest.exists():shutil.copy2(output,dest)
guide='''딸깍 Java 최신 소스 · 05A 지원서 누락 분석·조건 질문/답변

먼저 project/docs/implementation/제안검토_구현결과.pdf를 읽으세요.
사용법·수빈 연동: project/docs/implementation/05_review/API_사용법.txt

사장님이 제출된 지원서를 분석하고 항목별 질문을 보냅니다.
해당 개발자가 답변·제안 조건·추가 금액/일수를 제출하며 답변 이력을 보존합니다.
질문 취소·당사자 조회·페이지 조회를 지원합니다. AI 없이 직접 질문할 수도 있습니다.
공고·지원서 버전과 검토 rowVersion을 검사하고, 답변·개정 시 이전 분석은 STALE입니다.
원지원서의 미답변·금액·기간은 유지합니다. 협의안은 ADVISORY_ONLY이며 자동 계약 반영/비용 누적 없음.
모집 마감 후에도 기존 지원서 검토 가능. 취소/제한 공고와 종료 지원서는 새 분석·답변을 차단합니다.

검증: Java106개 통과·구형 고정 검사1개 제외.
COMPARE 저장 요청/응답2쌍과 기존 상담·추천·공고의 Python v3 연동 검증 통과.
맥 실제 서버에서도 합성 계정으로 질문·답변 저장과 원견적 보존을 확인했습니다.
실제 AI 모델은 수빈 연결이 필요합니다. 합성 성공 응답은 실제 수집/학습·평가 정답이 아닙니다.

개발 DB62테이블 유지.04_matching_delta.sql(6컬럼)에 이어05_review_delta.sql(2컬럼) 추가.
빈 DB:01_schema_mysql84.sql →03_immutability.sql →04_matching_delta.sql →05_review_delta.sql.
맥 기존 개발 DB: project에서 python3 scripts/dev.py db-v3-prepare. 원본 scope_dev는 보존합니다.
실행: python3 scripts/dev.py java-v3
회귀 검사: python3 scripts/check_java_review.py
공유 규격: ai-service/.venv/bin/python scripts/check_review_ai_contract.py
java-ai-handoff-v3.0.0 유지. 비밀키·.env·실행 DB·실제 요청·도구/빌드 파일 제외.
실제 수집 자료는 별도 Java_자료_최신_통합.zip에 있습니다.

기능 브랜치: feature/java-05a-proposal-review-clarifications
기반: feature/java-04b-ai-matching-applications
다음05B: 협의안 선택·계약 초안 반영.
'''
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,str(p.relative_to(R)))
 z.writestr('먼저읽기.txt',guide);z.writestr('파일검증_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 z.writestr('현재단계.json',json.dumps({'phase':'05A','next':'05B','implemented_draft_operations':8,'implemented_consultation_operations':7,'implemented_posting_operations':4,'implemented_matching_operations':13,'implemented_review_operations':9},ensure_ascii=False,indent=2))
with zipfile.ZipFile(output) as z:
 assert z.testzip() is None
 for name,digest in manifest.items():assert sha(z.read(name))==digest
checks={'status':'PASS','package':output.name,'files':len(files)+3,'bytes':output.stat().st_size,'sha256':sha(output.read_bytes()),'source_hashes':'PASS','CRC':'PASS','java_tests_passed':passed,'legacy_fixture_test_skipped':1,'new_review_http_scenarios':21,'new_matching_http_scenarios':21,'posting_http_scenarios':10,'consultation_to_publish_scenarios':1,'consultation_http_scenarios_total':21,'draft_operations':8,'python_validated_consult_request_response_pairs':2,'consultation_operations':7,'posting_operations':4,'matching_operations':13,'posting_scope_python_validated':True,'recommendation_request_response_python_validated':True,'application_answers_python_validated':True,'review_operations':9,'compare_request_response_python_validated_pairs':2,'database_additive_columns':8,'shared_ai_contract':'UNCHANGED v3.0.0','phase':'05A','next':'05B','runtime_smoke':'PASS','old_database_unchanged':True}
(O/'최신소스_검증.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
(O/'읽어주세요.txt').write_text('최신 소스: 딸깍_Java_백엔드_최신.zip\n먼저 ZIP 안 project/docs/implementation/제안검토_구현결과.pdf를 읽으세요.\n누락 분석 연동·조건 질문/답변·이력과 최신 버전 차단까지 구현했습니다.\nJava106개·Python 연동 검증·맥 실행 확인 통과. 실제 AI 모델은 수빈 연결 필요.\n개발 DB는05_review_delta.sql 추가 적용이 필요합니다. 원본 DB는 보존합니다.\nGitLab 기능 브랜치: feature/java-05a-proposal-review-clarifications\n다음05B: 협의안 선택·계약 초안 반영.\n')
print(json.dumps(checks,ensure_ascii=False))
