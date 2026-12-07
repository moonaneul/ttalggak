"""Windows/macOS entry point; run from any working directory."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from service_env import build_ai_environment
ROOT = Path(__file__).resolve().parents[1]
actions = ['setup-ai','ai','ai-test','java','java-db','java-v3','db-v3-prepare','java-test','java-db-test','db-start','db-stop','db-status','db-verify','check']
if len(sys.argv) != 2 or sys.argv[1] not in actions: raise SystemExit('Usage: python scripts/dev.py ' + '|'.join(actions))
action = sys.argv[1]; env = os.environ.copy()
env['UV_CACHE_DIR'] = str(ROOT / '.tools/uv-cache'); env['UV_PYTHON_INSTALL_DIR'] = str(ROOT / '.tools/python')
env['MAVEN_USER_HOME'] = str(ROOT / '.tools/maven-user')
# A project-local JDK takes precedence; no global Java/IDE configuration is changed.
local_jdks = list((ROOT / '.tools/jdk').glob('*/Contents/Home')) + list((ROOT / '.tools/jdk').glob('*/bin/../'))
if local_jdks:
    env['JAVA_HOME'] = str(local_jdks[0].resolve()); env['PATH'] = str(local_jdks[0] / 'bin') + os.pathsep + env.get('PATH','')
def execute(args,cwd=ROOT): return subprocess.call([str(x) for x in args],cwd=cwd,env=env)
if action=='db-v3-prepare':raise SystemExit(execute([sys.executable,ROOT/'scripts/prepare_v3_db.py']))
if action.startswith('db-'):
    script = 'verify_mysql.py' if action=='db-verify' else 'mysql_local.py'
    extra = [] if action=='db-verify' else [action.removeprefix('db-')]
    raise SystemExit(execute([sys.executable,ROOT/'scripts'/script]+extra))
if action == 'check': raise SystemExit(execute([sys.executable,ROOT/'scripts/check_env.py']))
if action.startswith('ai') or action=='setup-ai':
    env = build_ai_environment(env, {})
    uv = ROOT / '.tools' / ('uv.exe' if os.name=='nt' else 'uv')
    if not uv.exists(): raise SystemExit('Run scripts/bootstrap_uv.py first.')
    if action=='setup-ai': cmd=[uv,'--system-certs','sync','--frozen']
    elif action=='ai-test': cmd=[uv,'--system-certs','run','--frozen','pytest','-q']
    else:
        envfile = ROOT/'.env'
        if not envfile.exists(): raise SystemExit('Run scripts/init_env.py first.')
        values = dict(line.split('=',1) for line in envfile.read_text(encoding='utf-8').splitlines() if '=' in line and not line.lstrip().startswith('#'))
        port = int(os.environ.get('AI_PORT',values.get('AI_PORT','8000')))
        if not 1 <= port <= 65535: raise SystemExit('Invalid AI_PORT')
        env = build_ai_environment(env, values)
        cmd=[uv,'--system-certs','run','--frozen','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)]
    raise SystemExit(execute(cmd,ROOT/'ai-service'))
wrapper = ROOT / 'backend-java' / ('mvnw.cmd' if os.name=='nt' else 'mvnw')
args = [wrapper,'-B','-ntp','-Dmaven.repo.local='+str(ROOT/'.tools/m2')]
if action in ['java-test','java-db-test']:
    if action=='java-db-test': env['RUN_MYSQL_INTEGRATION']='true'
    args += ['clean','verify']
else: args += ['spring-boot:run','-Dspring-boot.run.profiles='+('db,v3' if action=='java-v3' else 'db' if action=='java-db' else 'dev')]
raise SystemExit(execute(args,ROOT/'backend-java'))
