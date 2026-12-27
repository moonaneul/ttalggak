"""Common CLI for Work, Codex, Claude, PowerShell and manual developers."""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from common import ROOT, configuration, git, now, read_json, state_dir, write_json
from backend import observe, since_start
from context import DriveApi, offline, seed, synchronize
from guard import safe_push
from trace import validate
from java_evidence import surefire_cases, summarize
from architecture import evaluate as architecture_check
from compliance import evaluate as compliance_check


def configured(cfg, name):
    value = os.getenv('DDALKKAK_' + name.upper()) or cfg.get(name)
    if value:
        return str(Path(value).expanduser()) if name not in {'pnpm','node'} else str(value)
    return None


def runtime_executable(cfg, name):
    path = configured(cfg, name)
    return path if path and Path(path).is_file() else shutil.which(name)


def version(command, env=None):
    try:
        result = subprocess.run(command, capture_output=True, timeout=15, env=env)
        out = (result.stdout+result.stderr).decode('utf-8', errors='replace').strip()
        return {'ok':result.returncode == 0,'version':out.splitlines()[0][:200] if out else ''}
    except (OSError, subprocess.TimeoutExpired):
        return {'ok':False}


def environment(repo, cfg):
    paths = {name: configured(cfg,name) for name in ('python','java','maven','maven_cache','mysql','runtime','node','pnpm','chrome','playwright')}
    paths['python'] = paths['python'] or shutil.which('python')
    for name in ('node', 'pnpm'):
        paths[name] = runtime_executable(cfg, name)
    java = Path(paths['java'] or '.')/'bin/java.exe'
    mysql = Path(paths['mysql'] or '.')/'bin/mysqld.exe'
    runtime = Path(paths['runtime'] or '.')
    commands = {'git':['git','--version'],'python':[paths['python'] or 'python','--version'],
                'java':[str(java),'-version'],'maven':[paths['maven'] or 'mvn','--version'],
                'node':[paths['node'] or 'node','--version'],'pnpm':[paths['pnpm'] or 'pnpm','--version'],
                'mysql':[str(mysql),'--version'],'codex':['codex','--version'],'claude':['claude','--version']}
    tool_env = dict(os.environ)
    if paths['java']:
        tool_env['JAVA_HOME'] = paths['java']
    results = {key:version(value, tool_env) for key,value in commands.items()}
    results['maven']['team_version'] = results['maven'].get('version','').find('3.10.2') >= 0
    results['java']['team_version'] = '21.' in results['java'].get('version','')
    model = runtime/'Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
    llama = list((runtime/'vulkan').rglob('llama-server.exe'))
    ports = {}
    for p in (3306,8000,8080,5173):
        with socket.socket() as connection:
            connection.settimeout(.3)
            ports[str(p)] = 'LISTENING' if connection.connect_ex(('127.0.0.1',p))==0 else 'FREE'
    return {'repo':str(repo),'paths':paths,'tools':results,'model_exists':model.is_file(),
            'llama_executable_exists':bool(llama),'nvidia':version(['nvidia-smi','--query-gpu=name,memory.total','--format=csv,noheader']),
            'ports':ports,'env_presence':{n:bool(os.getenv(n)) for n in ('AI_SERVICE_TOKEN','DB_PASSWORD','DDALKKAK_DRIVE_ACCESS_TOKEN')},
            'note':'integration tests generate temporary database and tokens; existing services are untouched'}


def context_status(repo, *, remote=False):
    cache = state_dir(repo)/'context'
    token = os.getenv('DDALKKAK_DRIVE_ACCESS_TOKEN')
    if remote and token:
        try:
            return synchronize(cache,None,DriveApi(token),mode='pull',apply=True)
        except (OSError,ValueError) as exc:
            result = offline(cache)
            result['remote_error'] = str(exc)
            return result
    return offline(cache)


def fixture_git_environment(env):
    # Work can inject a Git config value that is empty. Windows Python may omit it in subprocesses.
    # Temporary fixture repositories have their own Git config and must not consume that index.
    return {key:value for key,value in env.items()
            if key.upper() != 'GIT_CONFIG_COUNT' and not key.upper().startswith(('GIT_CONFIG_KEY_', 'GIT_CONFIG_VALUE_'))}


def test_runner(repo, cfg, profile, *, browser=False, mode="development"):
    state = state_dir(repo)
    tested_head=git(repo,'rev-parse','HEAD')
    initial_clean=not git(repo,'status','--porcelain')
    run_dir = state/'test-runs'/now().replace(':','').replace('+','_')
    run_dir.mkdir(parents=True, exist_ok=False)
    p = repo/'project'
    python = configured(cfg,'python') or sys.executable
    java = configured(cfg,'java')
    maven = configured(cfg,'maven')
    cache = configured(cfg,'maven_cache')
    mysql = configured(cfg,'mysql')
    runtime = configured(cfg,'runtime')
    env = {**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'}
    # Do not inherit opt-in tests pointing to other databases, or external API credentials.
    for k in list(env):
        if k.startswith(('RUN_','CHANGE_TEST_','TEST_MODEL_','DB_','V3_DB_','SPRING_DATASOURCE_','AI_','APP_SOCIAL_','OPENAI_','ANTHROPIC_','GOOGLE_API_')) or k=='SPRING_PROFILES_ACTIVE':
            del env[k]
    if java:
        env['JAVA_HOME'] = java
        env['JDK_BIN'] = str(Path(java)/'bin')
    if browser:
        for key,name in [('DL_CHROME','chrome'),('DL_PLAYWRIGHT','playwright')]:
            if configured(cfg,name): env[key]=configured(cfg,name)
        env.update(RUN_CHANGE_CHROME='true',RUN_REVIEW_CHROME='true',RUN_CHANGE_FAILURE_CHROME='true',RUN_TEAM_BROWSER='true')
    results=[]

    def run(name, command, cwd, *, custom_env=None, timeout=360):
        entry={'name':name,'log':str(run_dir/(name+'.log'))}
        if any(x is None for x in command):
            entry.update(status='BLOCKED',reason='missing local path configuration')
        else:
            try:
                with (run_dir/(name+'.log')).open('wb') as log:
                    result=subprocess.run([str(x) for x in command],cwd=cwd,env=custom_env or env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
                entry.update(status='PASS' if result.returncode==0 else 'FAIL',exit=result.returncode)
            except (OSError,subprocess.TimeoutExpired) as exc:
                entry.update(status='BLOCKED',reason=type(exc).__name__)
        results.append(entry)

    if profile in {'architecture','full'}:
        architecture=architecture_check(repo)
        write_json(run_dir/'architecture.json',architecture)
        results.append({'name':'architecture','status':'PASS' if architecture['passed'] else 'FAIL',
                        'proof':str(run_dir/'architecture.json'),'existing':sum(r['state']=='EXISTING' for r in architecture['findings']),
                        'new':sum(r['state']=='NEW' for r in architecture['findings'])})
    if profile in {'smoke','contract','full'}:
        static=validate(repo)
        write_json(run_dir/'trace-check.json',static)
        snapshot=read_json(repo/'specs/trace.json')
        stale=any(static[key]!=snapshot.get(key) for key in ('source_files','requirements','summary','findings'))
        results.append({'name':'static-trace','status':'PASS' if not static['errors'] and not stale else 'FAIL',
                        'findings':len(static['findings']),'snapshot_stale':stale})
        run('v3',[python,'-B','-m','pytest','-q','tests'],p/'contracts/v3')
    if profile in {'contract','full'}:
        if cache and java:
            artifacts=('tools/jackson/core/jackson-core/3.1.8/jackson-core-3.1.8.jar','tools/jackson/core/jackson-databind/3.1.8/jackson-databind-3.1.8.jar','com/fasterxml/jackson/core/jackson-annotations/2.21/jackson-annotations-2.21.jar')
            paths=[Path(cache)/item for item in artifacts]
            if all(x.is_file() for x in paths):
                with TemporaryDirectory(prefix='ttalggak-contract-',dir=run_dir) as temporary:
                    temp=Path(temporary)
                    shutil.copytree(p/'contracts/v3',temp/'contracts/v3')
                    (temp/'scripts').mkdir(); (temp/'docs/service-design-v3/verification').mkdir(parents=True)
                    checker=temp/'scripts/check_ai_contract_v3.py'
                    shutil.copy2(p/'scripts/check_ai_contract_v3.py',checker)
                    run('java-python-contract',[python,'-B',checker],temp,custom_env={**env,'JACKSON_CLASSPATH':os.pathsep.join(map(str,paths)),'PYTHON_FOR_CONTRACT':python})
            else: results.append({'name':'java-python-contract','status':'BLOCKED','reason':'Jackson binary JARs missing'})
        else: results.append({'name':'java-python-contract','status':'BLOCKED','reason':'Java or Maven cache not configured'})
    if profile in {'smoke','ai','security','full'}:
        run('fastapi',[python,'-B','-m','pytest','-q'],p/'ai-service')
    if profile in {'ai','security','full'}:
        run('preview',[python,'-B','verify_followup.py'],p/'ai-preview')
        run('guard',[python,'-B','run_ai.py','guard'],p/'ai-preview')
    if profile in {'vue','full'}:
        pnpm=runtime_executable(cfg, 'pnpm')
        # Offline workstations may have a fully installed dependency tree but no global pnpm.
        node=runtime_executable(cfg,'node')
        run('vue-session',[node,'tests/unified-session.mjs'],p/'frontend-vue')
        local=not pnpm or not shutil.which(pnpm)
        run('vue-types',[node,'node_modules/vue-tsc/bin/vue-tsc.js','--noEmit'] if local else [pnpm,'exec','vue-tsc','--noEmit'],p/'frontend-vue')
        run('vue-build',[node,'node_modules/vite/bin/vite.js','build'] if local else [pnpm,'build'],p/'frontend-vue')
        if browser:
            run('vue-browser',[runtime_executable(cfg, 'node'),'tests/restaurant-demo.mjs'],p/'frontend-vue')
            run('vue-team-account',[runtime_executable(cfg, 'node'),'tests/team-account.mjs'],p/'frontend-vue')
    if profile in {'java','full'}:
        run('seed-resume',[python,'-B','-m','unittest','-v','test_seed_demo'],p/'scripts')
        started = time.time()
        run('java-default',[maven,'-o','-B',f'-Dmaven.repo.local={cache}','test'],p/'backend-java')
        write_json(run_dir/'java-default-cases.json', surefire_cases(p/'backend-java', started))
    synthetic = [('core',False),('change',False),('delivery-stub',False),('social',False),('fixture',False)]
    real = [('change',True),('review',True),('races',True)]
    if browser:
        real.extend([('consult', True), ('recommend', True), ('compare', True)])
    suites = {'java': synthetic, 'real': real, 'social': [('social',False)], 'full': synthetic + real}
    if profile in suites:
        for suite, actual in suites[profile]:
            command=[python,'-B',p/'scripts/verify_java_change.py','--repository',repo,'--report-dir',run_dir,'--mysql',mysql,'--java',java,'--suite',suite,'--maven',maven,'--maven-cache',cache]
            if actual: command+=['--runtime',runtime,'--lease-wait','180']
            run('runner-java-'+suite+('-real' if actual else '-stub'),command,p,timeout=1050 if suite=='core' else 480)
    if profile in {'harness','full'}:
        run('harness',[python,'-B','-m','unittest','discover','-s','harness','-p','test_*.py','-v'],repo,custom_env=fixture_git_environment(env))
    if profile in {'compliance','full'}:
        same_tree = initial_clean and git(repo,'rev-parse','HEAD')==tested_head and not git(repo,'status','--porcelain')
        compliance=compliance_check(repo,mode=mode,
                                    run_dir=run_dir if profile=='full' and same_tree else None,
                                    run_head=tested_head,groups=results)
        write_json(run_dir/'compliance.json',compliance)
        results.append({'name':'compliance','status':'PASS' if compliance['passed'] else 'FAIL',
                        'proof':str(run_dir/'compliance.json'),'submission_ready':compliance['submission_ready'],
                        'submission_blockers':compliance['submission_blockers']})
    end_head=git(repo,'rev-parse','HEAD')
    tree_clean=initial_clean and not git(repo,'status','--porcelain')
    if profile in {'java','full'}:
        write_json(run_dir/'acceptance-evidence.json',summarize(repo,run_dir,tested_head))
    report={'head':tested_head,'end_head':end_head,'tree_clean':tree_clean,'profile':profile,'mode':mode,'report_dir':str(run_dir),'at_kst':now(),'results':results,
            'user_acceptance':'SEPARATE_REVIEW_REQUIRED','all_pass':tested_head==end_head and bool(results) and all(r['status']=='PASS' for r in results)}
    write_json(run_dir/'summary.json',report)
    # Keep each profile independently; do not overwrite earlier evidence.
    write_json(state/f'tests-{profile}.json',report)
    return report


def start(repo, cfg, args):
    state=state_dir(repo); state.mkdir(exist_ok=True)
    backup=state/'session.json'
    if backup.exists():
        # An unfinished session is retained; do not silently replace it.
        old=read_json(backup)
        if old.get('status')=='ACTIVE' and not args.new:
            raise ValueError('active session exists; use context restore or --new to archive it')
        write_json(state/'sessions'/('previous-'+now().replace(':','').replace('+','_')+'.json'),old)
    context=context_status(repo,remote=not args.offline)
    remote=observe(repo,offline=args.offline,persist=True,output=state/'start-remote.json',config=cfg)
    requirements=validate(repo)
    selected=[row for row in requirements['requirements'] if row['id'] in args.feature]
    if len(selected)!=len(set(args.feature)):
        raise ValueError('unknown feature ID')
    record={'status':'ACTIVE','purpose':args.purpose,'features':args.feature,'acceptance_ids':[a for row in selected for a in row['acceptance_ids']],
            'started_at_kst':now(),'head':remote['head'],'branch':remote['local_branch'],'remote':remote,
            'context':context,'environment':environment(repo,cfg),'trace_errors':requirements['errors'],
            'completed':[],'in_progress':[],'failed':[],'unresolved':[],'next_command':'harness/main.py run-tests --profile smoke'}
    write_json(backup,record)
    return {k:v for k,v in record.items() if k not in {'remote','environment'}}


def finish(repo,cfg,args):
    state=state_dir(repo)
    session=read_json(state/'session.json')
    if bool(args.reviewed_source) != bool(args.excluded_document):
        raise ValueError('use --reviewed-source and --excluded-document together')
    snapshot = {'source': args.reviewed_source, 'excluded_document': args.excluded_document} if args.reviewed_source else None
    context=context_status(repo,remote=not args.offline)
    old_marker=session['context'].get('marker') or session['context'].get('remote_marker')
    new_marker=context.get('marker') or context.get('remote_marker')
    context_changed=old_marker!=new_marker
    remote=observe(repo,offline=args.offline,persist=True,output=state/'finish-remote.json',config=cfg,reviewed_snapshot=snapshot)
    changes=since_start(session['remote'],remote)
    test_reports=[]
    for profile in args.require:
        path=state/f'tests-{profile}.json'
        if path.exists(): test_reports.append(read_json(path))
    head=remote['head']
    status={'head':head,'at_kst':now(),'remote_changes':changes,'worktree':remote['worktree'],'tested_profiles':args.require,
            'remote_basis':{k:remote.get(k) for k in ('default_sha','peer_sha','team_vue_sha','subin_sha','peer_contract_blob')},
            'context':context,'context_changed_during_task':context_changed,'reviewed_snapshot':remote['reviewed_snapshot'],
            'tests_current_and_passing':len(test_reports)==len(args.require) and all(t['head']==head and t.get('tree_clean') and t['all_pass'] for t in test_reports),
            'missing_or_failed':[p for p in args.require if not any(t['profile']==p and t['head']==head and t.get('tree_clean') and t['all_pass'] for t in test_reports)]}
    architecture=architecture_check(repo)
    compliance=compliance_check(repo)
    review=read_json(state/'user-acceptance.json') if (state/'user-acceptance.json').is_file() else {}
    status['user_acceptance']=review if review.get('head')==head and not remote['worktree'] else {'status':'NOT_RUN'}
    status['quality']={'head':head,'architecture':architecture['passed'],'development_compliance':compliance['passed'],
                       'submission_ready':compliance['submission_ready'],
                       'blocking_architecture':[r['id'] for r in architecture['findings'] if r['blocks']],
                       'submission_blockers':compliance['submission_blockers']}
    status['ready_for_reviewed_push']=architecture['passed'] and compliance['passed'] and bool(args.require) and status['tests_current_and_passing'] and not remote['worktree'] and not changes['review_required'] and not remote['requires_review'] and not context_changed
    status['changed_files']=git(repo,'diff','--name-only',session['head'],head).splitlines()
    session.update(status='FINISHED',completed=args.completed,failed=args.failed,unresolved=args.unresolved,
                   next_command=args.next_command,finish=status)
    write_json(state/'session.json',session);write_json(state/'finish.json',status)
    return status


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('check-environment')
    backend=sub.add_parser('check-backend-updates');backend.add_argument('--offline',action='store_true');backend.add_argument('--baseline',type=Path);backend.add_argument('--record',action='store_true')
    context=sub.add_parser('sync-context');context.add_argument('--mode',choices=['offline','check','pull','push','seed'],default='offline');context.add_argument('--local',type=Path);context.add_argument('--metadata',type=Path);context.add_argument('--apply',action='store_true')
    review=sub.add_parser('review-acceptance',help='check a local user-review bundle against all 104 conditions')
    review.add_argument('--manifest',required=True,type=Path)
    trace=sub.add_parser('trace');trace.add_argument('--id');trace.add_argument('--output',type=Path)
    begin=sub.add_parser('start-task');begin.add_argument('--purpose',required=True);begin.add_argument('--feature',action='append',default=[]);begin.add_argument('--offline',action='store_true');begin.add_argument('--new',action='store_true')
    tests=sub.add_parser('run-tests');tests.add_argument('--profile',choices=['smoke','java','ai','vue','contract','real','social','security','harness','architecture','compliance','full'],default='smoke');tests.add_argument('--browser',action='store_true');tests.add_argument('--mode',choices=['development','submission'],default='development')
    all_services=sub.add_parser('start-all',help='isolated service smoke tests; owns and stops its processes');all_services.add_argument('--browser',action='store_true')
    end=sub.add_parser('finish-task');end.add_argument('--require',action='append',default=[]);end.add_argument('--completed',action='append',default=[]);end.add_argument('--failed',action='append',default=[]);end.add_argument('--unresolved',action='append',default=[]);end.add_argument('--next-command',default='');end.add_argument('--offline',action='store_true')
    end.add_argument('--reviewed-source', help='Full SHA of the locally reviewed integration containing develop and peer')
    end.add_argument('--excluded-document', help='The single restricted PDF omitted from that integration tree')
    push=sub.add_parser('safe-push');push.add_argument('--expected',required=True);push.add_argument('--apply',action='store_true')
    checkpoint=sub.add_parser('checkpoint');checkpoint.add_argument('--completed',action='append',default=[]);checkpoint.add_argument('--in-progress',action='append',default=[]);checkpoint.add_argument('--failed',action='append',default=[]);checkpoint.add_argument('--unresolved',action='append',default=[]);checkpoint.add_argument('--next-command',required=True)
    sub.add_parser('restore');sub.add_parser('install-hook').add_argument('--windows-python',action='store_true', help='Use native Git for Windows with python.exe on PATH (no MSYS shell)')
    args=parser.parse_args();repo=ROOT;cfg=configuration(repo);state=state_dir(repo)
    try:
        if args.action=='check-environment': result=environment(repo,cfg)
        elif args.action=='check-backend-updates':
            result=observe(repo,offline=args.offline,baseline=args.baseline,persist=args.record,output=state/'backend-report.json',config=cfg)
            result.pop('document_diff',None);result['full_report']=str(state/'backend-report.json')
        elif args.action=='sync-context':
            directory=state/'context'
            if args.mode=='offline': result=offline(directory)
            elif args.mode=='seed':
                if not args.apply or not args.local or not args.metadata: raise ValueError('seed requires verified --local, --metadata, --apply')
                result=seed(directory,args.local,args.metadata)
            else: result=synchronize(directory,args.local,DriveApi(os.getenv('DDALKKAK_DRIVE_ACCESS_TOKEN')),mode=args.mode,apply=args.apply)
        elif args.action=='review-acceptance':
            from user_acceptance import check
            if git(repo,'status','--porcelain'):
                raise ValueError('review a clean checkout')
            result=check(repo,args.manifest,git(repo,'rev-parse','HEAD'))
            write_json(state/'user-acceptance.json',result)
        elif args.action=='trace':
            result=validate(repo)
            if args.output: write_json(args.output,result)
            if args.id:
                selected=[row for row in result['requirements'] if row['id']==args.id]
                if not selected: raise ValueError('unknown requirement ID')
                result={'requirement':selected[0],'errors':result['errors']}
            else: result={'summary':result['summary'],'errors':result['errors'],'findings':result['findings']}
        elif args.action=='start-task': result=start(repo,cfg,args)
        elif args.action in {'run-tests','start-all'}: result=test_runner(repo,cfg,'real' if args.action=='start-all' else args.profile,browser=args.browser,mode=getattr(args,'mode','development'))
        elif args.action=='finish-task': result=finish(repo,cfg,args)
        elif args.action=='safe-push': result=safe_push(repo,args.expected,apply=args.apply)
        elif args.action=='checkpoint':
            result=read_json(state/'session.json')
            if result.get('status')!='ACTIVE': raise ValueError('no active task')
            result.update(completed=args.completed,in_progress=args.in_progress,failed=args.failed,unresolved=args.unresolved,
                          next_command=args.next_command,checkpoint_at_kst=now(),changed_files=git(repo,'status','--porcelain').splitlines())
            write_json(state/'session.json',result)
        elif args.action=='restore': result=read_json(state/'session.json')
        else:
            hooks=git(repo,'config','--get','core.hooksPath',check=False)
            if hooks: raise ValueError('custom hooks path exists; review manually')
            target=Path(git(repo,'rev-parse','--absolute-git-dir'))/'hooks/pre-push'
            if args.windows_python and (os.name != 'nt' or not shutil.which('python.exe')):
                raise ValueError('the native Windows hook requires python.exe on PATH')
            source=repo/'harness'/('pre-push-python' if args.windows_python else 'pre-push')
            if target.exists() and target.read_bytes()!=source.read_bytes(): raise ValueError('active pre-push hook exists; preserve it')
            python=configured(cfg,'python') or sys.executable
            existing=git(repo,'config','--get','ddalkkak.harnessPython',check=False)
            if existing and existing!=python: raise ValueError('existing harness Python config differs')
            if not target.exists(): shutil.copy2(source,target);target.chmod(0o755)
            if not existing: git(repo,'config','--local','ddalkkak.harnessPython',python)
            result={'status':'installed','path':str(target)}
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return int(result.get('gate_pass') is False or bool(result.get('errors')) or bool(result.get('conflicts')) or ('all_pass' in result and not result['all_pass'])
                   or (args.action=='check-backend-updates' and not args.offline and not result['fresh']))
    except (ValueError,OSError,KeyError,subprocess.TimeoutExpired) as exc:
        print(json.dumps({'status':'BLOCKED','reason':str(exc)},ensure_ascii=False));return 1


if __name__=='__main__':
    raise SystemExit(main())
