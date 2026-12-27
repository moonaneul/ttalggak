"""SSAFY trace integrity and final-submission readiness are different gates."""
from collections import Counter, defaultdict
from pathlib import Path
import re

from common import git, read_json, state_dir
from trace import REQ, controllers, ddl, norm

MANIFEST = 'specs/ssafy-compliance.json'
FEATURES = {f'F{i}' for i in range(1301,1311)}
NONFUNCTIONAL = {f'NF{i}' for i in range(1301,1305)}
ARTIFACTS = {f'A{i:02}' for i in range(1,15)}
STATES = {'PASS','PARTIAL','FAIL','NOT_RUN','NOT_IMPLEMENTED','BLOCKED','UNKNOWN'}
MODEL_REPORTS = {
    'runner-java-change-real':('java-change-chrome.json',1),
    'runner-java-review-real':('java-review.json',1),
    'runner-java-races-real':('java-races.json',4),
}


def current_run(repo, head, run_dir=None, groups=None):
    """Resolve an exact-head full run inside the local evidence directory."""
    if not head:
        return None, set()
    if run_dir is None:
        previous = state_dir(repo)/'tests-full.json'
        if not previous.is_file():
            return None, set()
        report = read_json(previous)
        if not (report['head']==head==report.get('end_head') and report.get('tree_clean') and report.get('all_pass')):
            return None, set()
        directory = report.get('report_dir')
        if not directory:
            return None, set()
        run_dir = Path(directory)
        groups = report['results']
    run_dir=Path(run_dir).resolve()
    if (state_dir(repo)/'test-runs').resolve() not in run_dir.parents:
        return None, set()
    passing={x['name'] for x in groups or [] if x['status']=='PASS'}
    return run_dir, passing


def current_runtime_proof(repo, head, run_dir=None, groups=None):
    """Require exact-head full-run results and the model/browser assertions behind each group."""
    run_dir, passing = current_run(repo, head, run_dir, groups)
    if run_dir is None:
        return []
    verified=[]
    for name,(filename,count) in MODEL_REPORTS.items():
        path=run_dir/filename
        if not path.is_file() or name not in passing:
            continue
        record=read_json(path)
        if (record.get('exit_code')==0 and record.get('tests')==count
                and record.get('failures')==record.get('errors')==record.get('skipped')==0
                and record.get('model_http_confirmed') is True and record.get('vue_chrome_verified') is True):
            verified.append({'group':name,'report':str(path),'head':head,'tested_cases':count,
                             'live_model_calls':record.get('model_http_calls_ok',0),'chrome':True})
    return verified


def current_basic_proof(repo, head, run_dir=None, groups=None):
    """Collect passing Java test classes from the current full DB and Vue test run."""
    run_dir, passing = current_run(repo, head, run_dir, groups)
    if run_dir is None or not {'runner-java-core-stub', 'java-default', 'vue-types', 'vue-build', 'vue-browser'} <= passing:
        return set()
    proofs = {'runner-java-core-stub': 'java-core-cases.json', 'java-default': 'java-default-cases.json'}
    observed = defaultdict(set)
    passed = defaultdict(set)
    for group, filename in proofs.items():
        path = run_dir/filename
        if not path.is_file() or group not in passing:
            return set()
        cases = read_json(path)['cases']
        if any(case['status'] in {'FAIL', 'ERROR'} for case in cases):
            return set()
        for case in cases:
            name = case['class'].rsplit('.', 1)[-1]
            observed[name].add(case['method'])
            if case['status'] == 'PASS':
                passed[name].add(case['method'])
    return {name for name, methods in observed.items() if methods and methods == passed[name]}


def reviewed_artifact_matches(repo, head, row):
    """Permit a status-only manifest commit after the artifact was verified."""
    file = row.get('final_artifact', '')
    reviewed = row.get('verified_git_sha', '')
    if not isinstance(file, str) or not file or not isinstance(reviewed, str) or not re.fullmatch(r'[0-9a-f]{40}', reviewed) or not head:
        return False
    path = Path(file)
    if path.is_absolute() or '..' in path.parts or not (repo/path).is_file():
        return False
    if git(repo, 'rev-parse', '--verify', f'{reviewed}^{{commit}}', check=False) != reviewed:
        return False
    if reviewed != head:
        changed = set(git(repo, 'diff', '--name-only', reviewed, head, check=False).splitlines())
        if changed - {MANIFEST}:
            return False
    verified_blob = git(repo, 'rev-parse', '--verify', f'{reviewed}:{path.as_posix()}', check=False)
    current_blob = git(repo, 'hash-object', '--', path.as_posix(), check=False)
    return bool(verified_blob and verified_blob == current_blob)


def pinia_usage(repo, team):
    team_paths='project/frontend-vue/src/team'
    package='project/frontend-vue/package.json'
    current=read_json(repo/package)
    raw=git(repo,'show',f'{team}:{package}',check=False)
    import json
    other=json.loads(raw) if raw else {}
    frontend=repo/team_paths
    entry=(frontend/'main.ts').read_text(encoding='utf-8') if (frontend/'main.ts').is_file() else ''
    team_entry=git(repo,'show',f'{team}:{team_paths}/main.ts',check=False)
    local_stores = any('defineStore(' in p.read_text(encoding='utf-8') for p in frontend.rglob('*.ts'))
    team_stores = bool(git(repo,'grep','-l','-F','defineStore(',team,'--',team_paths,check=False))
    return {'subin':{'dependency':'pinia' in current.get('dependencies',{}),'registered':'createPinia(' in entry,'store_declared':local_stores},
            'team':{'ref':team,'dependency':'pinia' in other.get('dependencies',{}),'registered':'createPinia(' in team_entry,'store_declared':team_stores}}


def evaluate(repo, *, mode='development', run_dir=None, run_head=None, groups=None):
    content=read_json(repo/MANIFEST)
    source=content['reference']
    head=git(repo,'rev-parse','HEAD',check=False) or None
    specs={x['id']:x for x in read_json(repo/REQ)['requirements']}
    routes=controllers(repo)
    tables=ddl(repo)
    feature_ids=[x['id'] for x in content['features']]
    nonfunctional_ids=[x['id'] for x in content['nonfunctional']]
    artifact_ids=[x['id'] for x in content['artifacts']]
    errors=[]
    for label,ids,expected in (('official features',feature_ids,FEATURES),('nonfunctional',nonfunctional_ids,NONFUNCTIONAL),('artifacts',artifact_ids,ARTIFACTS)):
        if set(ids)!=expected or len(ids)!=len(expected):
            errors.append(f'{label}: missing, unsupported or duplicate IDs')
    if set(content['tiers']['basic'])!=FEATURES:
        errors.append('basic tier must match official required IDs')
    origin_confirmed=source.get('reviewed_locally') is True and bool(re.fullmatch(r'[0-9a-f]{64}',source.get('sha256','')))
    max_page=source['pdf_pages']

    def evidence_path(item):
        path=Path(item['path'])
        if path.is_absolute() or '..' in path.parts:
            return False
        if 'ref' in item:
            ref=item['ref']
            return bool(re.fullmatch(r'[0-9a-f]{40}',ref) and git(repo,'rev-parse','--verify',f'{ref}:{path.as_posix()}',check=False))
        return (repo/path).is_file()

    def pages(row):
        listing=row['page'] if isinstance(row['page'],list) else [row['page']]
        if not listing or any(not isinstance(n,int) or not 1<=n<=max_page for n in listing):
            errors.append(row['id']+': invalid PDF page reference')

    for row in content['features']+content['nonfunctional']:
        pages(row)
        if row['status'] not in STATES or not row['requirements'] or any(x not in specs for x in row['requirements']):
            errors.append(row['id']+': status or FR/AC linkage invalid')
        row['acceptance_ids']=[ac['id'] for req in row['requirements'] if req in specs for ac in specs[req]['acceptance_criteria']]
    clean = not git(repo, 'status', '--porcelain', check=False)
    runtime=current_runtime_proof(repo,head,run_dir,groups) if clean and run_head in {None,head} else []
    full_model_proof=len(runtime)==len(MODEL_REPORTS)
    basic_proof = current_basic_proof(repo,head,run_dir,groups) if full_model_proof else set()
    for row in content['features']:
        ident=row['id']
        if row['mandatory'] is not True or not row['checks'] or any(c['status'] not in STATES for c in row['checks']):
            errors.append(ident+': missing mandatory completion checks')
        for path in row['code']+row['tests']+row.get('runtime_code',[])+row.get('runtime_fixtures',[]):
            if not evidence_path({'path':path}):
                errors.append(f'{ident}: evidence file missing: {path}')
        for table in row['tables']:
            if table not in tables:
                errors.append(f'{ident}: active table missing: {table}')
        for descriptor in row['routes']:
            method,path=descriptor.split(' ',1)
            if (method,norm(path)) not in routes:
                errors.append(f'{ident}: reviewed runtime route missing: {descriptor}')
        for screen in row['team_screens']:
            screen['available']=evidence_path({'path':screen['path'],'ref':screen['sha']})
        if ident=='F1310' and full_model_proof:
            row['status']='PASS'
            row['evidence']=runtime
            for check in row['checks']:
                check['status']='PASS'
        elif ident!='F1310' and all(check['status']=='PASS' for check in row['checks']) and row['tests'] and {Path(path).stem for path in row['tests']} <= basic_proof:
            row['status']='PASS'
            row['evidence']={'head':head, 'java_test_classes':sorted({Path(path).stem for path in row['tests']})}
        elif row['status']=='PASS':
            # A hand-edited status alone cannot enable submission.
            errors.append(f'{ident}: PASS needs validated runtime evidence')
            row['status']='UNKNOWN'
    for row in content['artifacts']:
        pages(row)
        row['available_sources']=[p for p in row['sources'] if evidence_path(p)]
        if row['status'] not in {'READY','UPDATE_REQUIRED','INCOMPLETE','MISSING','BLOCKED'}:
            errors.append(row['id']+': invalid artifact state')
        if row['sources'] and not row['available_sources']:
            row['status']='MISSING'
        if row['status']=='READY':
            file=row.get('final_artifact')
            if not clean or not file or not reviewed_artifact_matches(repo,head,row):
                row['status']='INCOMPLETE'
            elif row['id']=='A14' and not re.fullmatch(r'Final_(?:[^_]+_){4}[^_.]+\.zip',Path(file).name):
                row['status']='INCOMPLETE'
    for item in content['technology']:
        pages(item)
        if item['status'] not in STATES:
            errors.append(item['id']+': invalid technology status')
        item['source_available']=evidence_path(item['source'])
    team=next(x['source']['ref'] for x in content['technology'] if x['id']=='TECH-PINIA')
    content['pinia']=pinia_usage(repo,team)
    if full_model_proof:
        content['tiers']['advanced'][0]['status']='PASS'
    blockers=[x['id'] for x in content['features'] if x['status']!='PASS']
    blockers.extend(x['id'] for x in content['artifacts'] if x['status']!='READY')
    blockers.extend(x['id'] for x in content['technology'] if not x.get('optional') and (x['status']!='PASS' or not x['source_available']))
    if not origin_confirmed:
        blockers.append('OFFICIAL_SOURCE')
    if not full_model_proof:
        blockers.append('CURRENT_FULL_MODEL_BROWSER_EVIDENCE')
    return {**content,'head':head,'mode':mode,'errors':errors,'feature_counts':dict(Counter(x['status'] for x in content['features'])),
            'submission_blockers':blockers,'submission_ready':not errors and not blockers,
            'passed':not errors and (mode=='development' or not blockers)}
