"""Run the team's CHANGE tests with a fresh loopback MySQL and optional real model."""
from argparse import ArgumentParser
from contextlib import contextmanager, nullcontext
from pathlib import Path
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen
from xml.etree import ElementTree

parser = ArgumentParser()
parser.add_argument('--workspace', type=Path, default=Path('C:/ssafy_workspace/ttalggak'))
parser.add_argument('--runtime', type=Path)
parser.add_argument('--maven', type=Path, required=True)
parser.add_argument('--maven-cache', type=Path, required=True)
parser.add_argument('--device', default='Vulkan1')
args = parser.parse_args()
root = args.workspace.resolve() / 'reports'
root.mkdir(parents=True, exist_ok=True)
project = args.workspace.resolve() / 'repository' / 'project'
backend = project / 'backend-java'
sql_dir = project / 'docs' / 'service-design-v3' / 'DB'
mysql = Path('C:/ssafy/.tools/mysql-8.4.13-winx64')
java = Path('C:/ssafy/.tools/jdk-21.0.13+9')
chrome = args.runtime and os.getenv('RUN_CHANGE_CHROME') == 'true'
run_name = 'java-change-chrome' if chrome else 'java-change-real' if args.runtime else 'java-change-stub'
result = root / (run_name + '.json')

def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


@contextmanager
def start_ai():
    os.environ['SSAFY_AI_RUNTIME_DIR'] = str(args.runtime.resolve(strict=True))
    sys.path.insert(0, str(project / 'ai-preview'))
    from pipeline import MODEL_TOKENS
    import run_ai

    run_ai.ROOT = root
    with run_ai.model_server('vulkan', 'balanced', args.device, context_size=8192, slots=1) as (model_port, model):
        port = free_port()
        token = secrets.token_urlsafe(32)
        env = {**os.environ, 'AI_SERVICE_TOKEN': token, 'AI_LOCAL_MODEL_PORT': str(model_port),
               'AI_LOCAL_MODEL_TOKEN': MODEL_TOKENS[model_port]}
        path = root / (run_name + '-ai.log')
        with path.open('w', encoding='utf-8') as log:
            service = subprocess.Popen(
                [sys.executable, '-B', '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
                 '--port', str(port), '--no-access-log'],
                cwd=project / 'ai-service', env=env, stdout=log, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            try:
                for _ in range(100):
                    if service.poll() is not None:
                        raise RuntimeError('FastAPI could not start')
                    try:
                        with urlopen(f'http://127.0.0.1:{port}/health', timeout=1):
                            break
                    except (URLError, TimeoutError):
                        time.sleep(.2)
                else:
                    raise RuntimeError('FastAPI did not become healthy')
                yield {'RUN_CHANGE_REAL_MODEL': 'true', 'CHANGE_TEST_AI_TOKEN': token,
                       'CHANGE_TEST_AI_URL': f'http://127.0.0.1:{port}'}, model['model'], path
            finally:
                if service.poll() is None:
                    service.terminate()
                    service.wait(timeout=15)


port = free_port()
with tempfile.TemporaryDirectory(prefix='ddalkkak-change-isolated-') as temp:
    test_dir = Path(temp)
    datadir = test_dir / 'data'
    log = test_dir / 'mysql.log'
    server_command = [str(mysql/'bin/mysqld.exe'), '--no-defaults', f'--basedir={mysql}', f'--datadir={datadir}', '--lower-case-table-names=1', f'--log-error={log}']
    subprocess.run([*server_command, '--initialize-insecure'], check=True, capture_output=True, timeout=90)
    proc = subprocess.Popen([*server_command, '--bind-address=127.0.0.1', f'--port={port}', '--mysqlx=OFF'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    cli = [str(mysql/'bin/mysql.exe'), '--no-defaults', '--protocol=TCP', '--host=127.0.0.1', f'--port={port}', '--user=root', '--batch', '--default-character-set=utf8mb4']
    password = secrets.token_urlsafe(24)
    def sql(text, db=False):
        call = subprocess.run([*cli, *(['--database=ddalkkak_auth_test'] if db else [])], input=text.encode('utf-8'), capture_output=True, timeout=40)
        if call.returncode:
            raise RuntimeError(call.stderr.decode('utf-8', errors='replace').replace(password, '[redacted]'))
    try:
        for _ in range(60):
            if proc.poll() is not None:
                raise RuntimeError('Isolated MySQL exited before readiness')
            try:
                sql('SELECT 1;')
                break
            except RuntimeError:
                time.sleep(.3)
        else:
            raise RuntimeError('Isolated MySQL is unavailable')
        sql('CREATE DATABASE ddalkkak_auth_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;')
        for filename in ('01_schema_mysql84.sql', '03_immutability.sql', '04_matching_delta.sql',
                         '05_review_delta.sql', '06_change_delta.sql', '07_delivery_delta.sql',
                         '08_direct_invitation_delta.sql'):
            sql((sql_dir / filename).read_text(encoding='utf-8'), db=True)
        sql((project/'docs/service-design-v3/verification/fixture_synthetic.sql').read_text(encoding='utf-8'), db=True)
        sql(f"CREATE USER 'auth_test'@'127.0.0.1' IDENTIFIED BY '{password}'; GRANT SELECT,INSERT,UPDATE,DELETE ON ddalkkak_auth_test.* TO 'auth_test'@'127.0.0.1';")
        env = {**os.environ, 'JAVA_HOME': str(java), 'RUN_CHANGE_INTEGRATION': 'true', 'AI_WORKER_ENABLED': 'false', 'DB_HOST': '127.0.0.1', 'DB_PORT': str(port), 'DB_NAME': 'ddalkkak_auth_test', 'DB_USERNAME': 'auth_test', 'DB_PASSWORD': password}
        with start_ai() if args.runtime else nullcontext(({}, 'peer synthetic HTTP stub', None)) as (ai_env, model, ai_log):
            test = 'ChangeHttpIntegrationTest'
            if args.runtime:
                test += '#realModelStoresAndReturnsChangeAnalysis'
            run = subprocess.run(
                [str(args.maven), '-B', '-q', f'-Dmaven.repo.local={args.maven_cache}', f'-Dtest={test}', 'test'],
                cwd=backend, env={**env, **ai_env}, capture_output=True, timeout=210,
            )
            log_text = (run.stdout + run.stderr).decode('utf-8', errors='replace').replace(password, '[redacted]')
            if ai_env:
                log_text = log_text.replace(ai_env['CHANGE_TEST_AI_TOKEN'], '[redacted]')
            (root / (run_name + '.log')).write_text(log_text, encoding='utf-8')
            report = ElementTree.parse(backend/'target/surefire-reports/TEST-com.ssafy.scope.agreement.ChangeHttpIntegrationTest.xml').getroot()
            stats = {key: int(report.attrib[key]) for key in ('tests', 'failures', 'errors', 'skipped')}
            stats.update(exit_code=run.returncode, ai=model, database='new isolated local MySQL')
            if ai_log:
                marker = re.search(r'CHANGE_REAL_MODEL request_id=([a-f0-9-]+) persisted=true', log_text)
                calls = ai_log.read_text(encoding='utf-8')
                stats['model_http_confirmed'] = bool(marker and f'request_id={marker[1]} outcome=OK model_called=True' in calls)
                stats['model_http_calls_ok'] = calls.count('outcome=OK model_called=True')
                stats['vue_chrome_verified'] = 'TEAM_CHANGE_CHROME_PASS session request analysis evidence 1440 390' in log_text
        result.write_text(json.dumps(stats, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(stats))
        if run.returncode or stats['tests'] <= stats['skipped'] or (args.runtime and not stats['model_http_confirmed']):
            raise SystemExit(1)
    finally:
        if proc.poll() is None:
            admin = mysql / 'bin' / 'mysqladmin.exe'
            try:
                subprocess.run(
                    [str(admin), *cli[1:-2], 'shutdown'],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=20,
                )
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=20)
