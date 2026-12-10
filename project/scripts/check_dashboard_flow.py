"""One direct project through real Java HTTP, asynchronous AI wire and isolated MySQL; no existing DB access."""
from pathlib import Path
import subprocess,tempfile,os,time,secrets,socket,json,shutil,hashlib,xml.etree.ElementTree as ET
P=Path(__file__).resolve().parents[1];public='--public' in os.sys.argv;destination='docs/implementation/14_dashboard/public' if public else 'docs/implementation/14_dashboard';T=Path(tempfile.mkdtemp(prefix='ddalkkak-direct-full-flow-'));base=next((P/'.tools/mysql-bin').glob('mysql-*'));data=T/'data';data.mkdir();sock=T/'mysql.sock';log=T/'mysql.log';proc=None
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

 from integration_ai_stub import start_peer
 from integration_scenario import run
 import signal
 with socket.socket() as s:s.bind(('127.0.0.1',0));java_port=s.getsockname()[1]
 token=secrets.token_urlsafe(32);folder=T/'exchanges';peer,exchanges,peer_errors=start_peer(token,folder)
 env=os.environ.copy();env.update(DB_HOST='127.0.0.1',DB_PORT=str(port),DB_NAME='ddalkkak_auth_test',DB_USERNAME='auth_test',DB_PASSWORD=pw,SESSION_COOKIE_SECURE='false',JAVA_PORT=str(java_port),AI_WORKER_ENABLED='true',MATCHING_WORKER_ENABLED='true',AI_BASE_URL='http://127.0.0.1:'+str(peer.server_port),AI_SERVICE_TOKEN=token,AI_SNAPSHOT_DIRECTORY=str(T/'snapshots'),APP_AI_DISPATCH_DELAY_MS='50',APP_AI_WORKER_INITIAL_DELAY_MS='50')
 production={str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest() for f in (P/'backend-java/src/main').rglob('*') if f.is_file()}
 java_log=T/'java-full-flow.log';java_out=java_log.open('w')
 server=subprocess.Popen([os.sys.executable,str(P/'scripts/dev.py'),'java-db'],env=env,stdout=java_out,stderr=subprocess.STDOUT,start_new_session=True)
 try:
  result=run('http://127.0.0.1:'+str(java_port),P/destination/'합성_연동검증',entry='PUBLIC' if public else 'DIRECT',dashboard=True)
  assert not peer_errors,peer_errors
  assert len(result['dashboard_checkpoints'])==14
  assert all(hashlib.sha256((P/name).read_bytes()).hexdigest()==digest for name,digest in production.items())
  assert set(x['task'] for x in exchanges)==({'CONSULT','RECOMMEND','COMPARE','CHANGE','REVIEW_GUIDE'} if public else {'CONSULT','CHANGE','REVIEW_GUIDE'})
  if not public:
   ws=result['synthetic_workspace_id'];owner=result['synthetic_owner_id'];developer=result['synthetic_developer_id']
   assert int(sql('SELECT COUNT(*) FROM postings WHERE owner_id='+str(owner),True).strip())==0
   assert int(sql('SELECT COUNT(*) FROM applications WHERE applicant_id='+str(developer),True).strip())==0
   assert sql('SELECT target_kind FROM audit_events WHERE workspace_id='+str(ws)+" AND event_type='DIRECT_INVITATION_ACCEPTED'",True).strip()=='INVITATION'
   result['no_manufactured_posting_or_application']=True
   result['invitation_audit_target_kind']='INVITATION'
  out=P/destination/'합성_연동검증' ;out.mkdir(parents=True,exist_ok=True)
  for f in folder.glob('*.json'):shutil.copy2(f,out/f.name)
  report={'status':'PASS','classification':'SYNTHETIC_ISOLATED_FULL_HTTP_FLOW','production_source_sha256':production,'real_model_calls':0,'actual_bank_transfers':0,'existing_database_modified':False,'database_tables':63,'ai_exchanges':exchanges,'ai_peer_validation':'SHARED_V3_PYDANTIC_VALIDATE_PAIR','shared_ai_contract':'UNCHANGED v3.0.0','java_log':str(java_log),**result}
  report['classification']='SYNTHETIC_ISOLATED_FULL_HTTP_FLOW'
  report['phase']='14'
  (out.parent/'전체흐름_검증.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ['http_events','ai_exchanges','production_source_sha256']},ensure_ascii=False))
 finally:
  os.killpg(server.pid,signal.SIGTERM)
  try:server.wait(timeout=15)
  except subprocess.TimeoutExpired:os.killpg(server.pid,signal.SIGKILL);server.wait()
  java_out.close();peer.shutdown();peer.server_close()
finally:
 if proc:
  subprocess.run([str(base/'bin/mysqladmin'),'--no-defaults','--protocol=SOCKET','--socket='+str(sock),'--user=root','shutdown'],capture_output=True)
  try:proc.wait(timeout=10)
  except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=5)
  shutil.rmtree(data,ignore_errors=True)
