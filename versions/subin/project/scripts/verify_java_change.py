"""Run team service tests with a fresh loopback MySQL and optional real model."""
from argparse import ArgumentParser
from contextlib import ExitStack, contextmanager, nullcontext
from contextvars import copy_context
from pathlib import Path
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
from threading import Lock
import time
from urllib.error import URLError
from urllib.request import urlopen

from model_lease import ModelLeaseBusy, take_model_lease

parser = ArgumentParser()
parser.add_argument('--workspace', type=Path, default=Path('C:/ssafy_workspace/ttalggak'))
parser.add_argument('--repository', type=Path, help='Explicit checkout to test; defaults to workspace/repository.')
parser.add_argument('--report-dir', type=Path, help='Separate report directory; defaults to workspace/reports.')
parser.add_argument('--mysql', type=Path, default=Path('C:/ssafy/.tools/mysql-8.4.13-winx64'))
parser.add_argument('--java', type=Path, default=Path('C:/ssafy/.tools/jdk-21.0.13+9'))
parser.add_argument('--runtime', type=Path)
parser.add_argument('--maven', type=Path, required=True)
parser.add_argument('--maven-cache', type=Path, required=True)
parser.add_argument('--device', default='Vulkan1')
parser.add_argument('--lease-wait', type=int, default=0, choices=range(0, 241), metavar='SECONDS')
parser.add_argument('--suite', choices=('change', 'races', 'review', 'consult', 'recommend', 'compare', 'delivery-stub', 'social', 'core', 'team', 'fixture'), default='change')
args = parser.parse_args()
if args.suite in ('races', 'review', 'consult', 'recommend', 'compare') and not args.runtime:
    parser.error('--runtime is required for real-model suites')
if args.suite in ('delivery-stub','social','core','team','fixture') and args.runtime:
    parser.error('Synthetic suites do not accept a model runtime')
root = args.report_dir.resolve() if args.report_dir else args.workspace.resolve() / 'reports'
root.mkdir(parents=True, exist_ok=True)
project = (args.repository.resolve(strict=True) if args.repository else args.workspace.resolve() / 'repository') / 'project'
backend = project / 'backend-java'
sql_dir = project / 'docs' / 'service-design-v3' / 'DB'
mysql = args.mysql.resolve(strict=True)
java = args.java.resolve(strict=True)
chrome = args.runtime and os.getenv('RUN_CHANGE_CHROME') == 'true'
run_name = ('java-change-chrome' if chrome else 'java-change-real' if args.runtime else 'java-change-stub'
            ) if args.suite == 'change' else 'java-' + args.suite
result = root / (run_name + '.json')

def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


@contextmanager
def start_ai():
    os.environ['SSAFY_AI_RUNTIME_DIR'] = str(args.runtime.resolve(strict=True))
    sys.path.insert(0, str(project / 'ai-preview'))
    from pipeline import MODEL_TOKENS, ask_local_json
    import run_ai
    from model_test_relay import model_relay

    run_ai.ROOT = root
    class ModelManager:
        def __init__(self, stack):
            self.stack = stack
            self.lease_context = copy_context()
            self.restart_lock = Lock()

        def restart(self):
            # The test relay can request a restart from an HTTP thread.
            # Carry the original lease context without opening a second lock.
            with self.restart_lock:
                self.lease_context.run(self._restart)

        def _restart(self):
            self.stack.close()
            self.port, self.metadata = self.stack.enter_context(
                run_ai.model_server('vulkan', 'balanced', args.device, context_size=8192, slots=1,
                                    on_ready=self.process_ready))
            self.token = MODEL_TOKENS[self.port]

        def process_ready(self, process):
            self.process = process

        def stop_process(self):
            self.process.terminate()
            self.process.wait(timeout=6)

    deadline = time.monotonic() + args.lease_wait
    with ExitStack() as lease, ExitStack() as models:
        while True:
            try:
                lease.enter_context(take_model_lease(checkout=project.parent))
                break
            except ModelLeaseBusy:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise
                time.sleep(min(3, remaining))
        manager = ModelManager(models)
        manager.restart()
        if args.suite == 'change':
            # Use the same pre-bind checks as start_local_ai.py. This occurs
            # before the HTTP log and the timed Java requests begin.
            from prepare_consult_model import prepare_service
            prepare_service(manager.port, manager.token)
        elif args.suite in {'consult', 'compare', 'review', 'races'}:
            from prepare_consult_model import prepare_indexed_consult
            prepare_indexed_consult(manager.port, manager.token)
        elif args.suite == 'recommend':
            schema = {'type': 'object', 'properties': {'ready': {'type': 'boolean'}}, 'required': ['ready']}
            warmup = ask_local_json({'ready': True}, schema, 'Return the received JSON object.',
                                    manager.port, max_tokens=24, timeout=30)
            if warmup != {'ready': True}:
                raise RuntimeError('CONSULT model warm-up did not return expected JSON')
        if args.suite in {'races', 'consult', 'recommend', 'compare'}:
            relay = model_relay(manager, timeout_hold_seconds=18 if args.suite == 'races' else 28)
        else:
            relay = nullcontext((manager.token, manager.port))
        with relay as (key, model_port), start_service(key, model_port, manager.metadata) as service:
            yield service


@contextmanager
def start_service(key, model_port, model):
        port = free_port()
        token = secrets.token_urlsafe(32)
        env = {**os.environ, 'AI_SERVICE_TOKEN': token, 'AI_LOCAL_MODEL_PORT': str(model_port),
               'AI_LOCAL_MODEL_TOKEN': key}
        if isinstance(model, dict) and model.get('model_file') and model.get('release'):
            env['AI_MODEL_BUILD']=Path(model['model_file']).name+':'+model['release']
        test_env = {'CHANGE_TEST_AI_TOKEN': token, 'CHANGE_TEST_AI_URL': f'http://127.0.0.1:{port}'}
        if args.suite == 'races':
            test_env.update(RUN_CHANGE_MODEL_RACES='true', TEST_MODEL_RELAY_URL=f'http://127.0.0.1:{model_port}',
                            TEST_MODEL_RELAY_TOKEN=key)
            env['AI_LOCAL_MODEL_TIMEOUT_SECONDS'] = '9'
        elif args.suite == 'review':
            test_env['RUN_REVIEW_REAL_MODEL'] = 'true'
        elif args.suite in {'consult', 'recommend', 'compare'}:
            test_env.update({
                f'RUN_{args.suite.upper()}_REAL_MODEL': 'true',
                'TEST_MODEL_RELAY_URL': f'http://127.0.0.1:{model_port}',
                'TEST_MODEL_RELAY_TOKEN': key,
                'CONSULT_TEST_SNAPSHOTS': str(test_dir / 'ai-snapshots'),
            })
        else:
            test_env['RUN_CHANGE_REAL_MODEL'] = 'true'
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
                yield test_env, model['model'], path
            finally:
                if service.poll() is None:
                    service.terminate()
                    service.wait(timeout=15)


def schema_batches(text, limit=12):
    # Only the initial CREATE TABLE/INDEX and ALTER file is split. Each new
    # local client must repeat its charset and UTC session setup.
    starts = [m.start() for m in re.finditer(r'^(?:CREATE (?:UNIQUE )?(?:TABLE|INDEX)|ALTER TABLE) ', text, re.M)]
    if not starts:
        yield text
        return
    setup = text[:starts[0]]
    if [s.strip() for s in setup.splitlines() if s.strip() and not s.lstrip().startswith('--')] != [
            'SET NAMES utf8mb4;', "SET time_zone = '+00:00';"] or 'DELIMITER' in text.upper():
        yield text
        return
    boundaries = starts[::limit] + [len(text)]
    for start, end in zip(boundaries, boundaries[1:]):
        yield setup + text[start:end]


@contextmanager
def isolated_database(test_dir):
    port = free_port()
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
                         '08_direct_invitation_delta.sql', '09_social_signup_delta.sql', '10_policy_lifecycle_delta.sql'):
            script = (sql_dir / filename).read_text(encoding='utf-8')
            batches = schema_batches(script) if filename == '01_schema_mysql84.sql' else (script,)
            for batch, statement in enumerate(batches, 1):
                start = time.monotonic()
                try:
                    sql(statement, db=True)
                finally:
                    print(f'isolated-db {filename} batch={batch} seconds={time.monotonic()-start:.3f}',
                          file=sys.stderr, flush=True)
        sql((project/'docs/implementation/02_profile/기술_기준데이터.sql').read_text(encoding='utf-8'), db=True)
        sql((project/'docs/service-design-v3/verification/fixture_synthetic.sql').read_text(encoding='utf-8'), db=True)
        if args.suite in {'core', 'compare'}:
            sql((project/'docs/implementation/16_feedback/demo.sql').read_text(encoding='utf-8'), db=True)
        sql(f"CREATE USER 'auth_test'@'127.0.0.1' IDENTIFIED BY '{password}'; GRANT SELECT,INSERT,UPDATE,DELETE ON ddalkkak_auth_test.* TO 'auth_test'@'127.0.0.1';")
        env = {**{name:value for name,value in os.environ.items() if not name.startswith(('APP_SOCIAL_', 'SPRING_DATASOURCE_', 'V3_DB_', 'DB_')) and name!='SPRING_PROFILES_ACTIVE'}, 'JAVA_HOME': str(java), 'RUN_CHANGE_INTEGRATION': 'true',
               'RUN_DELIVERY_INTEGRATION': 'true', 'AI_WORKER_ENABLED': 'false', 'DB_HOST': '127.0.0.1',
               'DB_PORT': str(port), 'DB_NAME': 'ddalkkak_auth_test', 'V3_DB_NAME': 'ddalkkak_auth_test',
               'DB_USERNAME': 'auth_test', 'DB_PASSWORD': password,
               'DOCUMENT_STORAGE_DIRECTORY': str(test_dir / 'private-documents')}
        yield env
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


with tempfile.TemporaryDirectory(prefix='ddalkkak-change-isolated-') as temp:
    test_dir = Path(temp)
    with isolated_database(test_dir) as env:
        password = env['DB_PASSWORD']
        core_suites = {
            'AUTH': 'AuthHttpIntegrationTest',
            'POLICY': 'PolicyAccountHttpIntegrationTest',
            'AUTH_CAPABILITIES': 'AuthCapabilitiesHttpIntegrationTest',
            'PROFILE': 'ProfileHttpIntegrationTest',
            'DRAFT': 'DraftHttpIntegrationTest',
            'CONSULTATION': 'ConsultationHttpIntegrationTest',
            'POSTING': 'PostingHttpIntegrationTest',
            'MATCHING': 'MatchingHttpIntegrationTest',
            'LIFECYCLE': 'LifecycleHttpIntegrationTest',
            'REVIEW': 'ReviewHttpIntegrationTest',
            'CONTRACT_DRAFT': 'ContractDraftHttpIntegrationTest',
            'AGREEMENT': 'AgreementHttpIntegrationTest',
            'DIRECT': 'DirectInvitationHttpIntegrationTest',
            'DASHBOARD': 'DashboardHttpIntegrationTest',
            'SETTLEMENT': 'SettlementHttpIntegrationTest',
            'DOCUMENT': 'DocumentHttpIntegrationTest',
            'FEEDBACK': 'FeedbackHttpIntegrationTest',
            'REFERENCE': 'ReferenceProjectHttpIntegrationTest',
        }
        if args.suite == 'core':
            env.update({f'RUN_{name}_INTEGRATION': 'true' for name in core_suites})
        if args.suite == 'social':
            env['RUN_SOCIAL_DB_INTEGRATION'] = 'true'
        if args.suite == 'fixture':
            # This test asserts the initial member and workspace counts, before any HTTP tests write data.
            package = subprocess.check_output(
                [str(mysql / 'bin/mysqld.exe'), '--no-defaults', '--version-with-update'],
                text=True, timeout=10,
            )
            env.update(RUN_MYSQL_INTEGRATION='true', MYSQL_TEST_FIXTURE='v3',
                       APP_DATABASE_EXPECTED_PACKAGE_VERSION='8.4.13.1')
            if os.name == 'nt' and 'Ver 8.4.13.0 for Win64' in package:
                env.update(MYSQL_TEST_FIXTURE='v3-windows', APP_DATABASE_EXPECTED_PACKAGE_VERSION='8.4.13.0')
            print('MySQL fixture:', env['MYSQL_TEST_FIXTURE'], env['APP_DATABASE_EXPECTED_PACKAGE_VERSION'], flush=True)
        if args.suite == 'team':
            env.update(RUN_AUTH_INTEGRATION='true', RUN_TEAM_BROWSER='true')
        with start_ai() if args.runtime else nullcontext(({}, 'no AI call' if args.suite in ('social', 'fixture') else 'peer synthetic HTTP stub', None)) as (ai_env, model, ai_log):
            test_class = 'SocialSignupDatabaseTest' if args.suite=='social' else 'DeliveryHttpIntegrationTest' if args.suite in ('review', 'delivery-stub') else 'ChangeHttpIntegrationTest'
            method = {'change': 'realModelStoresAndReturnsChangeAnalysis', 'races': 'realModelRace*',
                      'review': 'realReviewGuideKeepsCriteriaAndDeliveryHistory'}.get(args.suite)
            test = f'{test_class}#{method}' if method and args.runtime else test_class
            browser_classes = {'consult': 'ConsultationChromeIntegrationTest',
                               'recommend': 'RecommendationChromeIntegrationTest',
                               'compare': 'ComparisonChromeIntegrationTest'}
            if args.suite in browser_classes:
                test_class = test = browser_classes[args.suite]
            if args.suite == 'fixture':
                test_class = test = 'MySqlFixtureIntegrationTest'
            if args.suite == 'team':
                test_class = 'AuthHttpIntegrationTest'
                test = test_class+'#teamBasicChromeAgainstServer'
            if args.suite == 'core':
                test = ','.join(core_suites.values())
            command = [str(args.maven), '-B', '-q', f'-Dmaven.repo.local={args.maven_cache}', f'-Dtest={test}']
            if args.suite == 'core':
                # Reclaim old Spring containers so unrelated scheduler instances cannot touch this fixture.
                command.append('-Dspring.test.context.cache.maxSize=1')
            sys.path.insert(0, str(project.parent/'harness'))
            from java_evidence import surefire_cases
            classes = set(core_suites.values()) if args.suite=='core' else {test_class}
            if args.suite == 'core':
                from core_pair import run_core
                run, log_text, cases = run_core(backend, root, command, env, core_suites,
                                                isolated_database, surefire_cases)
            else:
                started = time.time()
                run = subprocess.run(
                    [*command, 'test'],
                    cwd=backend, env={**env, **ai_env}, capture_output=True,
                    timeout=275 if args.suite=='compare' else 210,
                )
                log_text = (run.stdout + run.stderr).decode('utf-8', errors='replace').replace(password, '[redacted]')
                cases = surefire_cases(backend, started, classes)
            if ai_env:
                log_text = log_text.replace(ai_env['CHANGE_TEST_AI_TOKEN'], '[redacted]')
                if 'TEST_MODEL_RELAY_TOKEN' in ai_env:
                    log_text = log_text.replace(ai_env['TEST_MODEL_RELAY_TOKEN'], '[redacted]')
            (root / (run_name + '.log')).write_text(log_text, encoding='utf-8')
            (root/(run_name+'-cases.json')).write_text(json.dumps(cases, indent=2)+'\n', encoding='utf-8')
            stats = {key: cases[key] for key in ('tests', 'failures', 'errors', 'skipped')}
            stats['missing_classes'] = sorted(classes - {name.rsplit('.',1)[-1] for name in cases['classes']})
            stats.update(exit_code=run.returncode, ai=model, database='new isolated local MySQL')
            if args.suite in {'team','core'}:
                stats['team_basic_chrome_verified'] = 'TEAM_BASIC_CHROME_PASS' in log_text
                stats['team_profile_chrome_verified'] = 'TEAM_PROFILE_CHROME_PASS' in log_text
                stats['team_delete_chrome_verified'] = 'TEAM_DELETE_CHROME_PASS' in log_text
                stats['team_withdrawal_chrome_verified'] = 'TEAM_WITHDRAWAL_CHROME_PASS' in log_text
            if ai_log:
                calls = ai_log.read_text(encoding='utf-8')
                if args.suite == 'races':
                    stats['model_http_confirmed'] = all(mark in log_text for mark in (
                        'REAL_RACE_VERSION', 'REAL_RACE_CONSENT', 'REAL_RACE_KILL_RETRY', 'REAL_RACE_TIMEOUT'))
                    stats['model_failures'] = calls.count('outcome=MODEL_UNAVAILABLE model_called=True')
                    stats['model_timeouts'] = calls.count('outcome=MODEL_TIMEOUT model_called=True')
                elif args.suite in browser_classes:
                    task = args.suite.upper()
                    requests = set(re.findall(rf'{task}_REAL_MODEL request_id=([a-f0-9-]+) persisted=true', log_text))
                    stats[args.suite + '_persisted_successes'] = len(requests)
                    stats['model_failures'] = calls.count('outcome=MODEL_UNAVAILABLE model_called=True')
                    stats['model_timeouts'] = calls.count('outcome=MODEL_TIMEOUT model_called=True')
                    stats['model_http_confirmed'] = (len(requests) == (2 if task in {'CONSULT', 'COMPARE'} else 1)
                        and all(f'task={task} request_id={item} outcome=OK model_called=True' in calls for item in requests)
                        and stats['model_failures'] == stats['model_timeouts'] == 1)
                    if task == 'CONSULT':
                        short = set(re.findall(r'PERSISTED_SHORT_CONSULT ([a-f0-9-]{36})', log_text))
                        stats['short_answer_persisted_successes'] = len(short)
                        stats['model_http_confirmed'] = (stats['model_http_confirmed']
                            and len(short) == 2 and short.isdisjoint(requests)
                            and all(f'task=CONSULT request_id={item} outcome=OK model_called=True' in calls
                                    for item in short))
                else:
                    kind = 'REVIEW' if args.suite == 'review' else 'CHANGE'
                    marker = re.search(rf'{kind}_REAL_MODEL request_id=([a-f0-9-]+) persisted=true', log_text)
                    stats['model_http_confirmed'] = bool(marker and f'request_id={marker[1]} outcome=OK model_called=True' in calls)
                if args.suite == 'compare':
                    chain = dict(re.findall(r'CHAIN_REAL_MODEL task=([A-Z_]+) request_id=([a-f0-9-]+)', log_text))
                    stats['five_ai_same_project_verified'] = ('TEAM_AI_CHAIN_PASS' in log_text
                        and set(chain) == {'CONSULT','RECOMMEND','CHANGE','REVIEW_GUIDE'}
                        and all(f'task={task} request_id={item} outcome=OK model_called=True' in calls for task,item in chain.items()))
                    stats['model_http_confirmed'] = stats['model_http_confirmed'] and stats['five_ai_same_project_verified']
                stats['model_http_calls_ok'] = calls.count('outcome=OK model_called=True')
                proof = {'review': 'TEAM_REVIEW_CHROME_PASS', 'races': 'TEAM_CHANGE_FAILURE_CHROME_PASS',
                         'consult': 'TEAM_CONSULT_CHROME_PASS', 'recommend': 'TEAM_RECOMMEND_CHROME_PASS',
                         'compare': 'TEAM_COMPARE_CHROME_PASS'}
                stats['vue_chrome_verified'] = proof.get(args.suite, 'TEAM_CHANGE_CHROME_PASS') in log_text
        result.write_text(json.dumps(stats, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(stats))
        if (run.returncode or stats['missing_classes'] or stats['tests'] <= stats['skipped']
                or (args.runtime and not stats['model_http_confirmed'])
                or (args.suite in {'team','core'} and env.get('RUN_TEAM_BROWSER')=='true' and not stats['team_basic_chrome_verified'])
                or ((chrome or args.suite in browser_classes) and not stats['vue_chrome_verified'])):
            raise SystemExit(1)
