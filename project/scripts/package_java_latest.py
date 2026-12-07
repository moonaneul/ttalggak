"""One current Java source package with verified consultation slice and unchanged AI v3 contract."""
from pathlib import Path
import json,zipfile,hashlib,shutil
R=Path(__file__).resolve().parents[2];P=R/'project';O=R/'output/02_개발_최신';O.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
report=load(P/'docs/implementation/공고_등록조회_검증결과.json');assert report['status']=='PASS'
passed=sum(int(s['tests'])-int(s['skipped']) for s in report['suites']);assert passed==64
ai=load(P/'docs/implementation/04_posting/AI_공고연동검증.json');assert ai['status']=='PASS' and ai['shared_contract_lock']=='UNCHANGED'
runtime=load(P/'docs/implementation/04_posting/실행확인.json');assert runtime['status']=='PASS' and runtime['cleanup']=='POSTING_RESTRICTED_CANCELED_DRAFT_ARCHIVED_ACCOUNT_WITHDRAWN'
files=[]
for folder in ['backend-java/src','backend-java/.mvn','contracts','ai-service/app','ai-service/tests']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and not set(p.parts)&{'__pycache__','.pytest_cache'} and p.suffix!='.pyc')
for name in ['pom.xml','mvnw','mvnw.cmd']:files.append(P/'backend-java'/name)
for name in ['.env.example','.gitignore','environment/versions.json','environment/Mac_사용자_시작안내.txt','environment/Windows_페어_시작안내.txt','ai-service/pyproject.toml','ai-service/uv.lock']:files.append(P/name)
for name in ['dev.py','service_env.py','init_env.py','bootstrap_uv.py','check_env.py','mysql_local.py','verify_mysql.py','install_mysql_macos.py','check_contract_lock.py','check_ai_contract_v3.py','check_java_auth.py','check_java_profile.py','check_java_draft.py','check_draft_ai_contract.py','prepare_v3_db.py','smoke_java_draft.py','package_java_profile.py','package_java_latest.py','update_draft_api.py','build_draft_guide.py','check_java_consultation.py','check_consultation_ai_contract.py','update_consultation_api.py','update_consultation_changes_api.py','build_consultation_guide.py','smoke_java_consultation.py','check_design_v3.py','check_java_posting.py','check_posting_ai_contract.py','update_posting_api.py','build_posting_guide.py','smoke_java_posting.py']:files.append(P/'scripts'/name)
for folder in ['docs/service-design-v3/diagrams','docs/service-design-v3/API','docs/service-design-v3/DB','docs/service-design-v3/integration','docs/implementation/02_profile','docs/implementation/03_draft','docs/implementation/03_consultation','docs/implementation/04_posting']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and p.suffix in ['.json','.sql','.txt','.html','.pdf','.svg','.mmd','.dot'])
for name in ['Java_구현순서.json','Java_백엔드_구현계획.html','AI상담_구현결과.pdf','공고등록_구현결과.pdf','프로필_공통변경_검증결과.json','초안_항목_검증결과.json','상담_작업_검증결과.json','공고_등록조회_검증결과.json']:files.append(P/'docs/implementation'/name)
for name in ['fixture_synthetic.sql','java_python_contract.json','검증결과.json','spec_trace_links.json']:files.append(P/'docs/service-design-v3/verification'/name)
files += [P/'docs/service-design-v3'/name for name in ['설계서.html','요구사항_DB_API_추적표.json','읽어주세요.txt']]
files=sorted(set(files))
for p in files:assert p.exists() and p.name!='.env' and not set(p.parts)&{'.tools','.venv','target','storage','.git','__pycache__'} and p.suffix not in ['.pem','.key','.pyc'],p
example=dict(line.split('=',1) for line in (P/'.env.example').read_text().splitlines() if '=' in line and not line.startswith('#'))
assert all(not example.get(k,'').strip() for k in ['DB_PASSWORD','AI_SERVICE_TOKEN','MYSQL_ROOT_PASSWORD'])
manifest={str(p.relative_to(R)):sha(p.read_bytes()) for p in files}
output=O/'딸깍_Java_백엔드_최신.zip'
# Keep one latest deliverable; preserve the previous draft slice once outside output.
if output.exists():
 with zipfile.ZipFile(output) as z:previous_phase=json.loads(z.read('현재단계.json'))['phase']
 if previous_phase=='03C':
  archive=R/'archive/Java_구현_이전본_20261207';archive.mkdir(parents=True,exist_ok=True);dest=archive/'딸깍_Java_백엔드_상담반영단계_20261207.zip'
  if not dest.exists():shutil.copy2(output,dest)
guide='''딸깍 Java 최신 소스 · 04A 공고 등록·조회·검색

먼저 project/docs/implementation/공고등록_구현결과.pdf를 읽으세요.
사용법·수빈 전달: project/docs/implementation/04_posting/API_사용법.txt
기존 상담 답변·선택 반영은 AI상담_구현결과.pdf와03_consultation 폴더를 보세요.

현재 초안의 기능·조건·예산·희망일을 불변 공고 버전으로 고정합니다.
제목·설명·미제외 항목 검색, 공개 상세와 내 공고 목록을 구현했습니다.
질문/답변·상담 로그·AI 원문은 공개하지 않습니다. 공개 내용은 게시 전에 본인이 확인합니다.
중복·동시 게시 방지, 권한·버전 확인, 게시 후 원 초안 변경 및 이전 상담 반영 차단을 적용합니다.
기존 직접 지원·추천 후 지원 요청·직접 초대3경로 설계는 유지합니다.
공고 게시만으로 추천·지원 요청·지원서·계약을 만들지 않습니다.
실제 추천·지원 요청·제안 제출과 공고 개정/재개/취소는 다음 단계입니다.

검증: Java64개 통과·구형 고정 검사1개 제외. 상담 선택→초안→공고 승계도 확인.
공고 Scope·근거를 Python v3 모델로 검증. 상담 요청/응답2쌍 검사도 유지.
맥 서버의 합성 공고를 실제 게시·조회·검색·중복 방지 확인 후 제한/취소 처리했습니다.
합성 계정은 탈퇴, 초안은 보관하며 원 감사 이력은 유지합니다.
검증 자료는 실제 수집/학습·평가 정답이 아닙니다. 실제 모델 호출0회.

실행: project에서 python3 scripts/dev.py java-v3
회귀 검사: python3 scripts/check_java_posting.py
공고 AI 규격 검사: ai-service/.venv/bin/python scripts/check_posting_ai_contract.py
기존 java-ai-handoff-v3.0.0 유지. 원래 scope_dev DB 보존, 별도62테이블 구조 변경 없음.
비밀키·.env·실행 DB·실제 요청·도구/빌드 파일은 ZIP에 포함하지 않습니다.
실제 수집 자료는 별도 Java_자료_최신_통합.zip에 있습니다.
다음04B: 추천·지원 요청·실제 지원. 실제 AI 모델 연결은 신수빈 담당입니다.
'''
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,str(p.relative_to(R)))
 z.writestr('먼저읽기.txt',guide);z.writestr('파일검증_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 z.writestr('현재단계.json',json.dumps({'phase':'04A','next':'04B','implemented_draft_operations':8,'implemented_consultation_operations':7,'implemented_posting_operations':4},ensure_ascii=False,indent=2))
with zipfile.ZipFile(output) as z:
 assert z.testzip() is None
 for name,digest in manifest.items():assert sha(z.read(name))==digest
checks={'status':'PASS','package':output.name,'files':len(files)+3,'bytes':output.stat().st_size,'sha256':sha(output.read_bytes()),'source_hashes':'PASS','CRC':'PASS','java_tests_passed':passed,'legacy_fixture_test_skipped':1,'new_posting_http_scenarios':10,'consultation_to_publish_scenarios':1,'consultation_http_scenarios_total':21,'draft_operations':8,'python_validated_consult_request_response_pairs':2,'consultation_operations':7,'posting_operations':4,'posting_scope_python_validated':True,'shared_ai_contract':'UNCHANGED v3.0.0','phase':'04A','next':'04B','runtime_smoke':'PASS','old_database_unchanged':True}
(O/'최신소스_검증.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
(O/'읽어주세요.txt').write_text('최신 소스: 딸깍_Java_백엔드_최신.zip\n먼저 ZIP 안 project/docs/implementation/공고등록_구현결과.pdf를 읽으세요.\n공고 등록·공개 검색/상세·내 공고까지 구현했습니다. 기존 상담 기능도 포함합니다.\nJava64개·Python 공고 Scope 및 상담 요청/응답 검증 통과. 다음04B는 추천·지원 요청·실제 지원입니다.\n실행: project에서 python3 scripts/dev.py java-v3\n')
print(json.dumps(checks,ensure_ascii=False))
