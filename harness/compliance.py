"""SSAFY trace integrity and final-submission readiness are different gates."""
from collections import Counter
from pathlib import Path
import re

from common import git, read_json, state_dir
from trace import REQ, controllers, ddl, norm
from release_proof import verify as verify_technical_files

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


def evidence_directory(repo, head, run_dir, groups):
    """Use only evidence from the current execution or a passing clean run for this SHA."""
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
    return run_dir, {row['name'] for row in groups or [] if row['status']=='PASS'}


def current_runtime_proof(repo, head, run_dir=None, groups=None):
    run_dir, passing = evidence_directory(repo, head, run_dir, groups)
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


def current_team_browser_proof(repo, head, run_dir, groups):
    directory, passing = evidence_directory(repo, head, run_dir, groups)
    group = 'runner-java-core-stub'
    if directory is None or group not in passing:
        return None
    result, cases = directory/'java-core.json', directory/'java-core-cases.json'
    if not result.is_file() or not cases.is_file():
        return None
    summary = read_json(result)
    test = 'teamBasicChromeAgainstServer'
    if (summary.get('exit_code') != 0 or not summary.get('team_basic_chrome_verified')
            or not any(row['class']=='com.ssafy.scope.auth.AuthHttpIntegrationTest'
                       and row['method']==test and row['status']=='PASS'
                       for row in read_json(cases)['cases'])):
        return None
    policy = {row['method'] for row in read_json(cases)['cases']
              if row['class']=='com.ssafy.scope.auth.PolicyAccountHttpIntegrationTest' and row['status']=='PASS'}
    withdrawal = (summary.get('team_withdrawal_chrome_verified') is True
                  and {'withdrawalErasesMutablePrivateDataAndRevokesAllAuthentication',
                       'activeContractWithdrawalCanBeRequestedButNotSilentlyEndContract'} <= policy)
    return {'group':group,'head':head,'report':str(result),'cases':str(cases),'test':test,'chrome':True,
            'withdrawal_verified':withdrawal,
            'profile_edit_reloaded':summary.get('team_profile_chrome_verified') is True,
            'posting_delete_verified':summary.get('team_delete_chrome_verified') is True}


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
    runtime=current_runtime_proof(repo,head,run_dir,groups) if run_head in {None,head} else []
    full_model_proof=len(runtime)==len(MODEL_REPORTS)
    team_browser=current_team_browser_proof(repo,head,run_dir,groups) if run_head in {None,head} else None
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
        elif team_browser and ident in {'F1301','F1302','F1303','F1305','F1306','F1309'}:
            row['status']='PASS'
            row['evidence']=[team_browser]
            for check in row['checks']:
                check['status']='PASS'
        elif team_browser and ident=='F1304' and team_browser['posting_delete_verified']:
            row['evidence']=[team_browser]
            row['checks'][1]['status']='PASS'
            row['checks'][1]['label']='공고 삭제 확인과 목록 비노출, 지원 이력 보존은 현재 Java·Chrome에서 확인'
            directory, passing = evidence_directory(repo, head, run_dir, groups)
            proof = directory / 'java-compare.json' if directory else None
            if (proof and proof.is_file() and 'runner-java-compare-real' in passing
                    and read_json(proof).get('five_ai_same_project_verified') is True):
                row['status']='PASS'
                row['checks'][2].update(status='PASS', label='확정 계약이 있는 공고의 삭제 거절과 계약 원문 해시 보존 확인')
                row['evidence'].append({'group':'runner-java-compare-real','head':head,'report':str(proof)})
        elif team_browser and ident=='F1308' and team_browser['withdrawal_verified']:
            row['status']='PARTIAL'
            row['evidence']=[team_browser]
            row['checks'][1]['status']='PASS'
            row['checks'][1]['label']='Chrome 본인 탈퇴·재접근 차단, Java 세션·토큰 폐기 및 진행 계약 중 신청 확인'
        elif team_browser and ident=='F1307':
            row['evidence']=[team_browser]
            if team_browser['profile_edit_reloaded']:
                row['status']='PASS'
                for check in row['checks']:
                    check['status']='PASS'
                row['checks'][-1]['label']='개발자 프로필 저장·수정 후 재조회 및 비밀번호 갱신 후 재로그인 확인'
            else:
                row['checks'][-1]['status']='PARTIAL'
                row['checks'][-1]['label']='비밀번호 갱신 및 재로그인 확인. 최신 팀 개발자 프로필 화면의 수정·재조회는 미실측'
        elif row['status']=='PASS':
            # A hand-edited status alone cannot enable submission.
            errors.append(f'{ident}: PASS needs validated runtime evidence')
            row['status']='UNKNOWN'
    # Export follows a complete run. Do not reuse a previous run while
    # another full suite is being evaluated.
    verified_files = {}
    if (run_dir is None and run_head in {None,head} and full_model_proof and team_browser):
        verified_files = verify_technical_files(repo, head)
    for row in content['artifacts']:
        pages(row)
        row['available_sources']=[p for p in row['sources'] if evidence_path(p)]
        if row['status'] not in {'READY','UPDATE_REQUIRED','INCOMPLETE','MISSING','BLOCKED'}:
            errors.append(row['id']+': invalid artifact state')
        if row['sources'] and not row['available_sources']:
            row['status']='MISSING'
        if (row['id'] in verified_files and row['status']=='UPDATE_REQUIRED'
                and row['available_sources']):
            row.update(verified_files[row['id']])
            row['status']='READY'
            row['verification_scope']='technical files only; no policy, external or school approval'
        if row['status']=='READY':
            file=row.get('final_artifact')
            if not file or row.get('verified_git_sha')!=head or not evidence_path({'path':file}):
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
    for item in content['technology']:
        if item['id']=='TECH-PINIA' and team_browser and all(content['pinia']['subin'].values()):
            item.update(status='PASS',source_available=True,evidence=team_browser)
        if item['id']=='TECH-ROUTER' and team_browser and (repo/'project/frontend-vue/src/team/main.ts').is_file():
            item.update(status='PASS',source_available=True,evidence=team_browser)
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
