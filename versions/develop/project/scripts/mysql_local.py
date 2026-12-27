"""Project-owned macOS MySQL instance. No changes to /usr/local/mysql or system services."""
from pathlib import Path
import argparse,hashlib,json,os,secrets,socket,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1]
PRIVATE=ROOT/'.tools/mysql-local';STORE=ROOT/'storage/mysql84';DATA=STORE/'data'
VERSION=json.loads((ROOT/'environment/versions.json').read_text(encoding='utf-8'))['mysql']
SOCKET=Path('/private/tmp')/('scope-mysql-'+str(os.getuid())+'-'+hashlib.sha256(str(ROOT).encode()).hexdigest()[:8]+'.sock') if hasattr(os,'getuid') else None
class LocalMySQL:
 def __init__(self):
  if sys.platform!='darwin':raise RuntimeError('This manager is macOS-only. Windows uses the shared MySQL setup guide.')
  bins=list((ROOT/'.tools/mysql-bin').glob('mysql-*/bin/mysqld'))
  if len(bins)!=1:raise RuntimeError('Install the pinned official MySQL archive in .tools/mysql-bin first.')
  self.base=bins[0].parent.parent.resolve();self.bin=self.base/'bin'
  f=ROOT/'.env'
  if not f.exists():raise RuntimeError('Run scripts/init_env.py first.')
  self.env=dict(line.split('=',1) for line in f.read_text(encoding='utf-8').splitlines() if '=' in line and not line.lstrip().startswith('#'))
  self.port=int(self.env.get('DB_PORT','3307'));self.database=self.env.get('DB_NAME','scope_dev');self.user=self.env.get('DB_USERNAME','scope_dev')
  import re
  if not all(re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_]{0,48}',v) for v in [self.database,self.user]):raise RuntimeError('Unsafe local DB/user identifier')
  if self.env.get('DB_HOST','127.0.0.1')!='127.0.0.1':raise RuntimeError('Refusing to operate on a non-local configured DB')
  for k in ['MYSQL_ROOT_PASSWORD','DB_PASSWORD']:
   if not self.env.get(k) or '\n' in self.env[k] or '\r' in self.env[k]:raise RuntimeError('Missing/invalid local password; fill .env privately.')
  PRIVATE.mkdir(parents=True,exist_ok=True);PRIVATE.chmod(0o700);STORE.mkdir(parents=True,exist_ok=True);STORE.chmod(0o700)
  self.cnf=PRIVATE/'my.cnf';self.admin=PRIVATE/'admin-client.cnf';self.state=PRIVATE/'state.json'
 def clean(self,s):
  for k in ['MYSQL_ROOT_PASSWORD','DB_PASSWORD','AI_SERVICE_TOKEN']:
   if self.env.get(k):s=s.replace(self.env[k],'[REDACTED]')
  return s
 @staticmethod
 def quote(s):return "'"+s.replace('\\','\\\\').replace("'","''")+"'"
 def private_file(self,p,s):
  p.write_text(s,encoding='utf-8');p.chmod(0o600)
 def config(self):
  (STORE/'files').mkdir(exist_ok=True);(STORE/'files').chmod(0o700)
  # Values are generated paths; double-quote option values to preserve spaces and Unicode.
  q=lambda x:'"'+str(x).replace('\\','\\\\').replace('"','\\"')+'"'
  self.private_file(self.cnf,'[mysqld]\n'+''.join(f'{k}={q(v)}\n' for k,v in {'basedir':self.base,'datadir':DATA,'socket':SOCKET,'pid-file':STORE/'server.pid','log-error':STORE/'server.err','secure-file-priv':STORE/'files'}.items())+f'port={self.port}\nbind-address=127.0.0.1\nmysqlx=OFF\ncharacter-set-server=utf8mb4\ncollation-server=utf8mb4_0900_ai_ci\ndefault-time-zone=+00:00\nlower-case-table-names=2\nskip-name-resolve\nskip-log-bin\n')
  self.private_file(self.admin,'[client]\nuser=root\nprotocol=SOCKET\nsocket='+q(SOCKET)+'\npassword='+q(self.env['MYSQL_ROOT_PASSWORD'])+'\ndefault-character-set=utf8mb4\n')
 def sql(self,sql,database=None,app=False,bootstrap=False,timeout=90):
  if bootstrap:args=[str(self.bin/'mysql'),'--no-defaults','--user=root','--protocol=SOCKET','--socket='+str(SOCKET)]
  elif app:
   args=[str(self.bin/'mysql'),'--no-defaults','--protocol=TCP','--host=127.0.0.1','--port='+str(self.port),'--user='+self.user,'--ssl-mode=REQUIRED']
  else:args=[str(self.bin/'mysql'),'--defaults-file='+str(self.admin)]
  args+=['--batch','--raw','--skip-column-names','--default-character-set=utf8mb4','--binary-mode']
  if database:args+=['--database='+database]
  env=os.environ.copy()
  if app:env['MYSQL_PWD']=self.env['DB_PASSWORD']
  else:env.pop('MYSQL_PWD',None)
  return subprocess.run(args,input=sql,text=True,encoding='utf-8',capture_output=True,env=env,timeout=timeout)
 def must_sql(self,sql,**kwargs):
  r=self.sql(sql,**kwargs)
  if r.returncode:raise RuntimeError(self.clean(r.stderr.strip()))
  return r.stdout.strip()
 def running(self):
  if not self.admin.exists():return False
  r=self.sql('SELECT @@datadir;',timeout=5)
  return r.returncode==0 and Path(r.stdout.strip()).resolve()==DATA.resolve()
 def start(self,bootstrap=False):
  self.config()
  if self.running():return 'ALREADY_RUNNING'
  if not DATA.exists() or not any(DATA.iterdir()):raise RuntimeError('Not initialized. Run init first.')
  if not bootstrap:
   with socket.socket() as s:
    if s.connect_ex(('127.0.0.1',self.port))==0:raise RuntimeError('Configured port already used by another process; not stopping it.')
  out=(STORE/'launcher.log').open('a',encoding='utf-8')
  args=[str(self.bin/'mysqld'),'--defaults-file='+str(self.cnf)]
  if bootstrap:args+=['--skip-networking=ON']
  p=subprocess.Popen(args,stdout=out,stderr=subprocess.STDOUT,start_new_session=True);out.close()
  for _ in range(150):
   r=self.sql('SELECT 1;',bootstrap=bootstrap,timeout=5)
   if r.returncode==0:return 'STARTED'
   if p.poll() is not None:raise RuntimeError('MySQL exited. See storage/mysql84/server.err (no credentials printed).')
   time.sleep(.2)
  raise RuntimeError('MySQL startup timeout; inspect project-local server.err')
 def stop(self):
  if not self.running():return 'NOT_RUNNING'
  r=subprocess.run([str(self.bin/'mysqladmin'),'--defaults-file='+str(self.admin),'shutdown'],capture_output=True,text=True,timeout=30)
  if r.returncode:raise RuntimeError(self.clean(r.stderr))
  return 'STOPPED'
 def init(self):
  if self.state.exists():
   state=json.loads(self.state.read_text())
   if state.get('secured'):return {'status':self.start(),'initialized_before':True}
   raise RuntimeError('Previous incomplete initialization exists. Inspect state/data; refusing to overwrite it.')
  if DATA.exists() and any(DATA.iterdir()):raise RuntimeError('Nonempty data directory exists; refusing to initialize over it.')
  with socket.socket() as s:
   if s.connect_ex(('127.0.0.1',self.port))==0:raise RuntimeError('Port already used. No existing server will be modified.')
  self.config();DATA.mkdir(exist_ok=True)
  r=subprocess.run([str(self.bin/'mysqld'),'--no-defaults','--initialize-insecure','--basedir='+str(self.base),'--datadir='+str(DATA),'--lower-case-table-names=2','--log-error='+str(STORE/'server.err')],capture_output=True,text=True,timeout=90)
  if r.returncode:raise RuntimeError('Initialization failed. Project-local log retained; existing installation unchanged.')
  self.private_file(self.state,json.dumps({'secured':False,'version':VERSION}))
  self.start(bootstrap=True)
  self.must_sql("ALTER USER 'root'@'localhost' IDENTIFIED BY "+self.quote(self.env['MYSQL_ROOT_PASSWORD'])+';',bootstrap=True)
  self.must_sql(f'CREATE DATABASE `{self.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;\nCREATE USER {self.quote(self.user)}@\'127.0.0.1\' IDENTIFIED BY '+self.quote(self.env['DB_PASSWORD'])+f';\nGRANT SELECT,INSERT,UPDATE,DELETE ON `{self.database}`.* TO '+self.quote(self.user)+"@'127.0.0.1';")
  self.private_file(self.state,json.dumps({'secured':True,'version':VERSION,'database':self.database,'port':self.port,'seed_status':'NOT_LOADED'},indent=2)+'\n')
  self.stop();self.start();return {'status':'INITIALIZED_SECURED_RUNNING','version':VERSION,'database':self.database,'port':self.port}
 def seed(self):
  if not self.running():raise RuntimeError('Start the project DB first.')
  s=json.loads(self.state.read_text());n=int(self.must_sql('SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='+self.quote(self.database)+';'))
  if n:
   if s.get('seed_status')=='LOADED':return {'status':'ALREADY_LOADED','tables':n}
   raise RuntimeError('Existing/partial tables found. Refusing to overwrite or replay seed.')
  hashes={}
  for fn in ['01_schema_mysql8.sql','02_immutability_triggers_mysql8.sql','03_seed_mysql8.sql']:
   p=ROOT/'infra/db/original-v2'/fn;hashes[fn]=hashlib.sha256(p.read_bytes()).hexdigest()
   self.must_sql(p.read_text(encoding='utf-8'),database=self.database,timeout=120)
  s.update(seed_status='LOADED',source_hashes=hashes);self.private_file(self.state,json.dumps(s,indent=2)+'\n')
  return {'status':'LOADED','stages':list(hashes)}
 def status(self):
  if not self.running():return {'status':'STOPPED','port':self.port,'database':self.database}
  raw=self.must_sql("SELECT JSON_OBJECT('version',VERSION(),'port',@@port,'datadir',@@datadir,'character_set_server',@@character_set_server,'collation_server',@@collation_server,'time_zone',@@session.time_zone);")
  j=json.loads(raw);j['status']='RUNNING';j['database']=self.database;return j
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['init','start','stop','status','seed']);args=parser.parse_args()
 try:
  m=LocalMySQL();value=getattr(m,args.action)();print(json.dumps(value if isinstance(value,dict) else {'status':value},ensure_ascii=False,indent=2))
 except Exception as e:print(str(e),file=sys.stderr);sys.exit(1)
