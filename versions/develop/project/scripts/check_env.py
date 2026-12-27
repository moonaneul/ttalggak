"""Read-only tool/version inventory. No passwords, full environment dump, or DB writes."""
from pathlib import Path
import argparse,json,os,platform,re,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];target=json.loads((ROOT/'environment/versions.json').read_text(encoding='utf-8'))
p=argparse.ArgumentParser();p.add_argument('--out');p.add_argument('--strict',action='store_true');a=p.parse_args()
def run(args):
 try:
  r=subprocess.run([str(x) for x in args],capture_output=True,text=True,timeout=15,errors='replace');return (r.stdout+'\n'+r.stderr).strip() if r.returncode==0 else None
 except (OSError,subprocess.TimeoutExpired):return None
rows=[]
def add(name,expected,observed,matched,required=True):rows.append({'tool':name,'expected':expected,'observed':observed,'status':'MATCH' if matched else 'NOT_FOUND' if observed is None else 'MISMATCH','required':required})
local_java=list((ROOT/'.tools/jdk').glob('*/Contents/Home/bin/java'))
java=local_java[0] if local_java else Path(os.environ['JAVA_HOME'])/'bin'/('java.exe' if os.name=='nt' else 'java') if os.environ.get('JAVA_HOME') else shutil.which('java')
s=run([java,'-version']) if java else None
add('Java','Temurin '+target['java']['target_release'],s,bool(s and '21.0.13.1' in s and '+2' in s and ('Temurin' in s or 'Adoptium' in s)))
uv=ROOT/'.tools'/('uv.exe' if os.name=='nt' else 'uv');s=run([uv,'--version']) if uv.exists() else None;add('uv',target['uv'],s,bool(s and s.split()[1]==target['uv']))
py=ROOT/'ai-service/.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python');s=run([py,'--version']) if py.exists() else None;add('AI Python',target['python'],s,bool(s and target['python'] in s))
for name in ['fastapi','pydantic','uvicorn']:
 s=run([py,'-c',f'import importlib.metadata;print(importlib.metadata.version("{name}"))']) if py.exists() else None;add(name,target[name],s,s==target[name])
wrapper=ROOT/'backend-java/.mvn/wrapper/maven-wrapper.properties';s=wrapper.read_text(encoding='utf-8') if wrapper.exists() else None
add('Maven Wrapper',target['maven'],'pinned distribution + checksum' if s else None,bool(s and f'apache-maven-{target["maven"]}-bin.zip' in s and 'distributionSha256Sum=' in s))
for name,key in [('node','node_optional'),('npm','npm_optional')]:
 exe=shutil.which(name+('.cmd' if os.name=='nt' and name=='npm' else ''));s=run([exe,'--version']) if exe else None;add(name,target[key],s,bool(s and s.lstrip('v')==target[key]),False)
git=shutil.which('git');s=run([git,'--version']) if git else None;add('Git','installed; exact patch not a project dependency',s,bool(s))
db_ok=False;db_observed=None;db_status='NOT_CHECKED_SERVER'
if platform.system()=='Darwin' and (ROOT/'.tools/mysql-local/state.json').exists():
 try:
  from mysql_local import LocalMySQL
  m=LocalMySQL();result=m.must_sql("SELECT JSON_OBJECT('package_version',@@version_with_update,'time_zone',@@time_zone,'database',DATABASE(),'charset',@@character_set_connection);",database=m.database,app=True);observed=json.loads(result)
  db_ok=observed['package_version']==target['mysql'] and observed['time_zone']=='+00:00' and observed['charset']=='utf8mb4'
  db_observed=observed;db_status='MATCH' if db_ok else 'MISMATCH'
 except Exception:db_status='NOT_RUNNING_OR_UNREACHABLE'
rows.append({'tool':'MySQL server','expected':target['mysql'],'observed':db_observed,'status':db_status,'required':True,'note':'Actual application-user server connection. This check does not replace fixture/permission/concurrency tests.'})

report={'host_os':platform.system(),'architecture':platform.machine(),'scope':'project toolchain inventory, not application readiness or peer verification','checks':rows,'core_toolchain_match':all(x['status']=='MATCH' for x in rows if x['required'] and x['tool']!='MySQL server'),'database_verified':db_ok,'peer_verified':False}
text=json.dumps(report,ensure_ascii=False,indent=2)
if a.out:
 dest=Path(a.out);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(text+'\n',encoding='utf-8')
print(text)
raise SystemExit(1 if a.strict and any(x['required'] and x['status']!='MATCH' for x in rows) else 0)
