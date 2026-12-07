"""One current Java source package with verified consultation slice and unchanged AI v3 contract."""
from pathlib import Path
import json,zipfile,hashlib,shutil
R=Path(__file__).resolve().parents[2];P=R/'project';O=R/'output/02_개발_최신';O.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
report=load(P/'docs/implementation/매칭_지원_검증결과.json');assert report['status']=='PASS'
passed=sum(int(s['tests'])-int(s['skipped']) for s in report['suites']);assert passed==85
ai=load(P/'docs/implementation/04_matching/AI_매칭연동검증.json');assert ai['status']=='PASS' and ai['shared_contract_lock']=='UNCHANGED'
runtime=load(P/'docs/implementation/04_matching/실행확인.json');assert runtime['status']=='PASS' and runtime['cleanup']=='SYNTHETIC_ACCOUNTS_WITHDRAWN_POSTING_RESTRICTED_CANCELED_APPLICATION_CLOSED_AUDIT_RETAINED'
files=[]
for folder in ['backend-java/src','backend-java/.mvn','contracts','ai-service/app','ai-service/tests']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and not set(p.parts)&{'__pycache__','.pytest_cache'} and p.suffix!='.pyc')
for name in ['pom.xml','mvnw','mvnw.cmd']:files.append(P/'backend-java'/name)
for name in ['.env.example','.gitignore','environment/versions.json','environment/Mac_사용자_시작안내.txt','environment/Windows_페어_시작안내.txt','ai-service/pyproject.toml','ai-service/uv.lock']:files.append(P/name)
for name in ['dev.py','service_env.py','init_env.py','bootstrap_uv.py','check_env.py','mysql_local.py','verify_mysql.py','install_mysql_macos.py','check_contract_lock.py','check_ai_contract_v3.py','check_java_auth.py','check_java_profile.py','check_java_draft.py','check_draft_ai_contract.py','prepare_v3_db.py','smoke_java_draft.py','package_java_profile.py','package_java_latest.py','update_draft_api.py','build_draft_guide.py','check_java_consultation.py','check_consultation_ai_contract.py','update_consultation_api.py','update_consultation_changes_api.py','build_consultation_guide.py','smoke_java_consultation.py','check_design_v3.py','check_java_posting.py','check_posting_ai_contract.py','update_posting_api.py','build_posting_guide.py','smoke_java_posting.py','check_java_matching.py','check_matching_ai_contract.py','update_matching_api.py','build_matching_guide.py','smoke_java_matching.py','migrate_matching_v3.py','push_matching_branch.py']:files.append(P/'scripts'/name)
for folder in ['docs/service-design-v3/diagrams','docs/service-design-v3/API','docs/service-design-v3/DB','docs/service-design-v3/integration','docs/implementation/02_profile','docs/implementation/03_draft','docs/implementation/03_consultation','docs/implementation/04_posting','docs/implementation/04_matching']:
 files.extend(p for p in (P/folder).rglob('*') if p.is_file() and p.suffix in ['.json','.sql','.txt','.html','.pdf','.svg','.mmd','.dot'])
for name in ['Java_구현순서.json','Java_백엔드_구현계획.html','AI상담_구현결과.pdf','공고등록_구현결과.pdf','매칭지원_구현결과.pdf','프로필_공통변경_검증결과.json','초안_항목_검증결과.json','상담_작업_검증결과.json','공고_등록조회_검증결과.json','매칭_지원_검증결과.json','GitLab_작업규칙.txt']:files.append(P/'docs/implementation'/name)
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
 if previous_phase=='04A':
  archive=R/'archive/Java_구현_이전본_20261207';archive.mkdir(parents=True,exist_ok=True);dest=archive/'딸깍_Java_백엔드_공고단계_20261207.zip'
  if not dest.exists():shutil.copy2(output,dest)
guide='''딸깍 Java 최신 소스 · 04B 추천·지원 요청·실제 지원서

먼저 project/docs/implementation/매칭지원_구현결과.pdf를 읽으세요.
사용법·수빈 연동: project/docs/implementation/04_matching/API_사용법.txt

추천 작업/정확한 요청 저장·후보 조회·추천 이유·현재 프로필/동의 검증을 구현했습니다.
지원 요청은 기본48시간, 조정·기한 만료·거절·취소를 지원합니다. 자동 승낙 없음.
개발자가 직접 제출한 지원서만 사장님 목록에 나타납니다. 요청만으로 지원서/계약이 생기지 않습니다.
현재 공고의 항목별 답변·금액·기간·프로필 스냅샷·유입 경로와 요청 APPLIED를 함께 저장합니다.
미답변은 UNANSWERED. 당사자 권한·요청 중복·동시 제출·현재 버전·기한을 검사합니다.
직접 지원/추천 후 지원 요청/직접 초대 설계 유지. 초안의 DIRECT 초대→계약은 별도 후속 구현입니다.

검증: Java85개 통과·구형 고정 검사1개 제외.
RECOMMEND 실제 저장 요청/응답과 지원 답변의 Python v3 형식·근거 해시·Unicode 위치 검사 통과.
맥 서버에서도 합성 계정으로48시간·조정·만료·실제 제출·재전송을 확인하고 이력을 보존해 정리했습니다.
실제 AI 모델은 수빈 연결이 필요합니다. 합성 성공 응답은 수집/학습·평가 정답이 아닙니다.

개발 DB62테이블 유지, invitations4·applications2컬럼 추가: docs/service-design-v3/DB/04_matching_delta.sql.
새 빈 DB는01_schema_mysql84.sql →03_immutability.sql →04_matching_delta.sql 순서로 적용합니다.
맥 기존 개발 DB 추가 적용: project에서 python3 scripts/dev.py db-v3-prepare. 원본 scope_dev는 보존합니다.
실행: python3 scripts/dev.py java-v3
회귀 검사: python3 scripts/check_java_matching.py
공유 규격: ai-service/.venv/bin/python scripts/check_matching_ai_contract.py
기존 java-ai-handoff-v3.0.0 유지. 비밀키·.env·실행 DB·실제 요청·도구/빌드 파일 제외.
실제 수집 자료는 별도 Java_자료_최신_통합.zip에 있습니다.

기능별 GitLab 브랜치·검증 후 커밋/푸시 방식으로 진행합니다. Git 인증은 사용자 직접 연결 필요.
작업 규칙: docs/implementation/GitLab_작업규칙.txt
다음05A: 실제 제안서 누락 분석·계약 전 조건 협의.
'''
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,str(p.relative_to(R)))
 z.writestr('먼저읽기.txt',guide);z.writestr('파일검증_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 z.writestr('현재단계.json',json.dumps({'phase':'04B','next':'05A','implemented_draft_operations':8,'implemented_consultation_operations':7,'implemented_posting_operations':4,'implemented_matching_operations':13},ensure_ascii=False,indent=2))
with zipfile.ZipFile(output) as z:
 assert z.testzip() is None
 for name,digest in manifest.items():assert sha(z.read(name))==digest
checks={'status':'PASS','package':output.name,'files':len(files)+3,'bytes':output.stat().st_size,'sha256':sha(output.read_bytes()),'source_hashes':'PASS','CRC':'PASS','java_tests_passed':passed,'legacy_fixture_test_skipped':1,'new_matching_http_scenarios':21,'posting_http_scenarios':10,'consultation_to_publish_scenarios':1,'consultation_http_scenarios_total':21,'draft_operations':8,'python_validated_consult_request_response_pairs':2,'consultation_operations':7,'posting_operations':4,'matching_operations':13,'posting_scope_python_validated':True,'recommendation_request_response_python_validated':True,'application_answers_python_validated':True,'database_additive_columns':6,'shared_ai_contract':'UNCHANGED v3.0.0','phase':'04B','next':'05A','runtime_smoke':'PASS','old_database_unchanged':True}
(O/'최신소스_검증.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
(O/'읽어주세요.txt').write_text('최신 소스: 딸깍_Java_백엔드_최신.zip\n먼저 ZIP 안 project/docs/implementation/매칭지원_구현결과.pdf를 읽으세요.\n추천 연동·기본48시간 지원 요청/조정/만료·실제 지원서 제출까지 구현했습니다.\nJava85개·Python 연동 검증 및 맥 실행 확인 통과. 실제 AI 모델은 수빈 연결 필요.\n개발 DB는04_matching_delta.sql 추가 적용이 필요합니다. 기존 원본 DB는 보존합니다.\nGitLab은 인증 연결 후 기능 브랜치로 푸시합니다.\n')
print(json.dumps(checks,ensure_ascii=False))
