"""Native macOS isolated MySQL + Java auth/profile/draft/consultation/posting/matching integration; never reads the user's DB credentials."""
from pathlib import Path
import subprocess,tempfile,os,time,secrets,socket,json,shutil,hashlib,xml.etree.ElementTree as ET
P=Path(__file__).resolve().parents[1];T=Path(tempfile.mkdtemp(prefix='ddalkkak-lifecycle-'));base=next((P/'.tools/mysql-bin').glob('mysql-*'));data=T/'data';data.mkdir();sock=T/'mysql.sock';log=T/'mysql.log';proc=None
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
try:
 subprocess.run([str(base/'bin/mysqld'),'--no-defaults','--initialize-insecure','--basedir='+str(base),'--datadir='+str(data),'--lower-case-table-names=2','--log-error='+str(log)],capture_output=True,check=True)
 proc=subprocess.Popen([str(base/'bin/mysqld'),'--no-defaults','--basedir='+str(base),'--datadir='+str(data),'--socket='+str(sock),'--bind-address=127.0.0.1','--port='+str(port),'--mysqlx=OFF','--lower-case-table-names=2','--log-error='+str(log),'--pid-file='+str(T/'mysql.pid')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 cli=[str(base/'bin/mysql'),'--no-defaults','--protocol=SOCKET','--socket='+str(sock),'--user=root','--batch','--skip-column-names','--default-character-set=utf8mb4']
 def sql(text,db=False):
  r=subprocess.run(cli+(['--database=ddalkkak_auth_test'] if db else []),input=text,text=True,capture_output=True)
  if r.returncode:raise RuntimeError('Isolated SQL failed: '+r.stderr)
  return r.stdout
 for _ in range(150):
  if sock.exists():
   try:sql('SELECT 1');break
   except RuntimeError:pass
  time.sleep(.1)
 else:raise RuntimeError('Isolated MySQL startup failed')
 sql('CREATE DATABASE ddalkkak_auth_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;')
 for filename in ['01_schema_mysql84.sql','03_immutability.sql','04_matching_delta.sql','05_review_delta.sql','06_change_delta.sql','07_delivery_delta.sql','08_direct_invitation_delta.sql']:sql((P/'docs/service-design-v3/DB'/filename).read_text(),True)
 sql((P/'docs/service-design-v3/verification/fixture_synthetic.sql').read_text(),True)
 pw=secrets.token_urlsafe(24)
 sql("CREATE USER 'auth_test'@'127.0.0.1' IDENTIFIED BY '"+pw+"'; GRANT SELECT,INSERT,UPDATE,DELETE ON ddalkkak_auth_test.* TO 'auth_test'@'127.0.0.1';")
 env=os.environ.copy();env.update(RUN_AUTH_INTEGRATION='true',AI_WORKER_ENABLED='false',MATCHING_WORKER_ENABLED='false',RUN_PROFILE_INTEGRATION='true',RUN_DRAFT_INTEGRATION='true',RUN_CONSULTATION_INTEGRATION='true',RUN_POSTING_INTEGRATION='true',RUN_MATCHING_INTEGRATION='true',RUN_REVIEW_INTEGRATION='true',RUN_CONTRACT_DRAFT_INTEGRATION='true',RUN_AGREEMENT_INTEGRATION='true',RUN_CHANGE_INTEGRATION='true',RUN_DELIVERY_INTEGRATION='true',RUN_SETTLEMENT_INTEGRATION='true',RUN_LIFECYCLE_INTEGRATION='true',RUN_DIRECT_INTEGRATION='true',RUN_DASHBOARD_INTEGRATION='true',RUN_MYSQL_INTEGRATION='false',DB_HOST='127.0.0.1',DB_PORT=str(port),DB_NAME='ddalkkak_auth_test',DB_USERNAME='auth_test',DB_PASSWORD=pw)
 production={str(p.relative_to(P)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (P/'backend-java/src/main').rglob('*') if p.is_file()}
 dashboard_only='--dashboard-only' in os.sys.argv
 completion_only='--direct-completion-only' in os.sys.argv
 only='--lifecycle-only' in os.sys.argv or '--direct-only' in os.sys.argv or completion_only or dashboard_only
 direct_only='--direct-only' in os.sys.argv or completion_only
 if only:
  enabled={'RUN_DASHBOARD_INTEGRATION'} if dashboard_only else {'RUN_DIRECT_INTEGRATION','RUN_SETTLEMENT_INTEGRATION'} if completion_only else {'RUN_DIRECT_INTEGRATION' if direct_only else 'RUN_LIFECYCLE_INTEGRATION'}
  for name in list(env):
   if name.startswith('RUN_') and name.endswith('_INTEGRATION') and name not in enabled:env[name]='false'
 logfile=T/'java-lifecycle.log'
 with logfile.open('w') as f:result=subprocess.run([os.sys.executable,str(P/'scripts/dev.py'),'java-test'],env=env,stdout=f,stderr=subprocess.STDOUT)
 assert all(hashlib.sha256((P/n).read_bytes()).hexdigest()==h for n,h in production.items())
 master_sql=(P/'docs/implementation/02_profile/기술_기준데이터.sql').read_text()
 sql(master_sql,True);sql(master_sql,True)
 assert sql('SELECT COUNT(*) FROM skills;',True).strip()=='12'
 suites=[]
 for f in (P/'backend-java/target/surefire-reports').glob('TEST-*.xml'):
  x=ET.parse(f).getroot();suites.append({k:x.attrib.get(k) for k in ['name','tests','failures','errors','skipped']})
 auth=next((s for s in suites if s['name'].endswith('AuthHttpIntegrationTest')),None)
 profile=next((s for s in suites if s['name'].endswith('ProfileHttpIntegrationTest')),None)
 draft=next((s for s in suites if s['name'].endswith('DraftHttpIntegrationTest')),None)
 consultation=next((s for s in suites if s['name'].endswith('ConsultationHttpIntegrationTest')),None)
 posting=next((s for s in suites if s['name'].endswith('PostingHttpIntegrationTest')),None)
 matching=next((s for s in suites if s['name'].endswith('MatchingHttpIntegrationTest')),None)
 review=next((s for s in suites if s['name'].endswith('ReviewHttpIntegrationTest')),None)
 contract=next((s for s in suites if s['name'].endswith('ContractDraftHttpIntegrationTest')),None)
 agreement=next((s for s in suites if s['name'].endswith('AgreementHttpIntegrationTest')),None)
 change=next((s for s in suites if s['name'].endswith('ChangeHttpIntegrationTest')),None)
 delivery=next((s for s in suites if s['name'].endswith('DeliveryHttpIntegrationTest')),None)
 settlement=next((s for s in suites if s['name'].endswith('SettlementHttpIntegrationTest')),None)
 dashboard=next((s for s in suites if s['name'].endswith('DashboardHttpIntegrationTest')),None)
 direct=next((s for s in suites if s['name'].endswith('DirectInvitationHttpIntegrationTest')),None)
 lifecycle=next((s for s in suites if s['name'].endswith('LifecycleHttpIntegrationTest')),None)
 report={'status':'PASS' if result.returncode==0 and (not completion_only or settlement and int(settlement['skipped'])==0) and (dashboard and int(dashboard['skipped'])==0 if dashboard_only else direct and int(direct['skipped'])==0 if direct_only else lifecycle and int(lifecycle['skipped'])==0) and (only or direct and int(direct['skipped'])==0) and (only or (auth and profile and int(auth['skipped'])==0 and int(profile['skipped'])==0 and draft and int(draft['skipped'])==0 and consultation and int(consultation['skipped'])==0 and posting and int(posting['skipped'])==0 and matching and int(matching['skipped'])==0 and review and int(review['skipped'])==0 and contract and int(contract['skipped'])==0 and agreement and int(agreement['skipped'])==0 and change and int(change['skipped'])==0 and delivery and int(delivery['skipped'])==0 and settlement and int(settlement['skipped'])==0)) else 'FAIL','database':'isolated native MySQL 8.4.13; 63-table v3 target','existing_database_modified':False,'database_user_privileges':['SELECT','INSERT','UPDATE','DELETE'],'suites':suites,'log':str(logfile),'real_ai_calls':0,'skill_master_rows_verified':12,'skill_master_repeat_safe':True,'production_source_sha256':production}
 (P/('docs/implementation/14_dashboard/회귀검증.json' if dashboard_only else 'docs/implementation/13_direct_integration/회귀검증.json' if direct_only else 'docs/implementation/11_recruitment/독립검증.json' if only else 'docs/implementation/직접초대_전체검증.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
 if report['status']!='PASS':raise SystemExit(1)
finally:
 if proc:
  subprocess.run([str(base/'bin/mysqladmin'),'--no-defaults','--protocol=SOCKET','--socket='+str(sock),'--user=root','shutdown'],capture_output=True)
  try:proc.wait(timeout=10)
  except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=5)
  shutil.rmtree(data,ignore_errors=True)
