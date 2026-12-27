import hashlib
import json
import os
import subprocess
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from backend import observe, since_start, code_impact
from common import REMOTE, ROOT, SUBIN, write_json
from context import IDS, classify, offline, save_cache, synchronize, load_cache
from guard import validate
from trace import validate as trace_validate


def commit(repo, path, data):
    p=repo/path; p.parent.mkdir(parents=True,exist_ok=True);p.write_text(data,encoding='utf-8')
    call(repo,'add',str(path));call(repo,'commit','-m','fixture')
    return call(repo,'rev-parse','HEAD')


def call(repo,*args):
    result = subprocess.run(['git','-C',str(repo),*args],capture_output=True,text=True,encoding='utf-8')
    if result.returncode:
        raise AssertionError(f'Fixture Git failed ({result.returncode}): {result.stderr.strip()}')
    return result.stdout.strip()


def metadata(docs):
    return {n:{'id':IDS[n],'md5':hashlib.md5(v).hexdigest(),'modified':'fixture','etag':'fixture'} for n,v in docs.items()}


class FakeDrive:
    def __init__(self,docs): self.docs=dict(docs)
    def snapshot(self): return dict(self.docs),metadata(self.docs)
    def replace(self,name,data,expected):
        if metadata(self.docs)[name]!=expected: raise ValueError('changed')
        self.docs[name]=data


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.cache=self.root/'cache';self.local=self.root/'local';self.local.mkdir()
        self.docs={n:b'# fixture\n' for n in IDS};self.docs['PROGRESS.md']='# fixture\n- 갱신 표식: DLK-20261210-120000-KST\n'.encode()
        self.write_local(self.docs);save_cache(self.cache,self.docs,metadata(self.docs),'fixture')

    def write_local(self,docs):
        for n,v in docs.items():(self.local/n).write_bytes(v)

    def test_H05_conflict_preserves_both(self):
        local={**self.docs,'AI.md':b'local'};remote={**self.docs,'AI.md':b'remote'}
        self.write_local(local);adapter=FakeDrive(remote)
        report=synchronize(self.cache,self.local,adapter,mode='push',apply=True)
        self.assertEqual(report['conflicts'],['AI.md']);self.assertFalse(report['applied'])
        saved=next((self.cache/'conflicts').iterdir());self.assertEqual((saved/'AI.md.local').read_bytes(),b'local');self.assertEqual((saved/'AI.md.remote').read_bytes(),b'remote')
        self.assertEqual((self.local/'AI.md').read_bytes(),b'local');self.assertEqual(adapter.docs['AI.md'],b'remote')

    def test_H06_verified_offline_cache(self):
        report=offline(self.cache);self.assertFalse(report['fresh']);self.assertIn('UNCONFIRMED',report['status'])
        self.assertEqual(report['marker'],'DLK-20261210-120000-KST')

    def test_reviewed_pull_and_push(self):
        updated={**self.docs,'AI.md':b'new','PROGRESS.md':self.docs['PROGRESS.md'].replace(b'120000',b'120001')}
        adapter=FakeDrive(updated);result=synchronize(self.cache,self.local,adapter,mode='pull',apply=True)
        self.assertTrue(result['applied']);self.assertEqual(load_cache(self.cache)[0],updated)
        latest={**updated,'AI.md':b'newer','PROGRESS.md':updated['PROGRESS.md'].replace(b'120001',b'120002')};self.write_local(latest)
        result=synchronize(self.cache,self.local,adapter,mode='push',apply=True)
        self.assertTrue(result['applied']);self.assertEqual(adapter.docs,latest);self.assertEqual(load_cache(self.cache)[0],latest)


class GitTests(unittest.TestCase):
    def setUp(self):
        # Never inherit external remotes, hooks, credentials or telemetry from a workstation.
        from unittest.mock import patch
        local = {key: value for key, value in os.environ.items()
                 if not key.upper().startswith(('GIT_', 'GCM_', 'DDALKKAK_GIT_'))}
        local.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                     GIT_ALLOW_PROTOCOL='ext' if os.name=='nt' else 'file',
                     GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never',
                     GCM_TELEMETRY_DISABLED='1', DOTNET_CLI_TELEMETRY_OPTOUT='1')
        isolated = patch.dict(os.environ, local, clear=True)
        isolated.start()
        self.addCleanup(isolated.stop)
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.repo=self.root/'repo';self.repo.mkdir();self.bare=self.root/'remote';self.bare.mkdir()
        call(self.repo,'init','-b','master');call(self.bare,'init','--bare','-b','master')
        call(self.repo,'config','user.name','Fixture');call(self.repo,'config','user.email','fixture@example.test')
        self.base=commit(self.repo,'PROGRESS.md','baseline')
        call(self.repo,'branch','feature/haneul-java');call(self.repo,'branch','feature/subin-ai-vue')
        # The Win32 sandbox cannot start MSYS sh for Git's local path transport.
        # Only this disposable fixture gets the built-in, shell-free transport.
        # The command and relative repository are literals, never environment input.
        if os.name == 'nt':
            self.assertEqual(self.bare.resolve(),(self.repo/'../remote').resolve())
            origin = 'ext::git %s ../remote'
        else:
            origin = str(self.bare)
        call(self.repo,'remote','add','origin',origin)
        call(self.repo,'push','origin','--all')
        call(self.repo,'remote','set-head','origin','-a')
        self.assertEqual(call(self.bare,'rev-parse','HEAD'),self.base)
        (self.repo/'harness').mkdir();self.cfg={'fixture_remote':True,'peer_branch':'feature/haneul-java','peer_documents':['PROGRESS.md']}
        self.baseline={'default_branch':'master','default_sha':self.base,'refs':{'master':self.base,'feature/haneul-java':self.base,'feature/subin-ai-vue':self.base},'markdown':{'PROGRESS.md':{'blob':call(self.repo,'rev-parse','HEAD:PROGRESS.md')}},'peer_sha':self.base,'last_integrated_peer_sha':self.base}
        write_json(self.repo/'harness/baseline.json',self.baseline)

    def test_develop_and_peer_updates_are_checked_from_both_work_branches(self):
        cfg = dict(self.cfg, peer_branch='auto')
        call(self.repo, 'branch', 'develop')
        call(self.repo, 'checkout', '-b', 'feature/haneul-backend')
        backend = commit(self.repo, 'project/backend-java/A.java', 'backend')
        call(self.repo, 'push', 'origin', 'develop', 'feature/haneul-backend')
        call(self.repo, 'checkout', 'feature/subin-ai-vue')
        frontend = commit(self.repo, 'project/frontend-vue/B.ts', 'frontend')
        call(self.repo, 'push', 'origin', 'feature/subin-ai-vue')
        for branch, other, path in [('feature/subin-ai-vue', backend, 'project/backend-java/A.java'),
                                    ('feature/haneul-backend', frontend, 'project/frontend-vue/B.ts')]:
            call(self.repo, 'checkout', branch)
            report = observe(self.repo, config=cfg)
            self.assertTrue(report['fresh'])
            self.assertEqual(report['team_vue_sha'], self.base)
            self.assertEqual(report['peer_sha'], other)
            self.assertEqual(report['code_changes'], [['A', path]])
            self.assertTrue(report['requires_review'])

    def test_H01_H02_H03_H10_real_git_fixture(self):
        initial=observe(self.repo,config=self.cfg,persist=True)
        self.assertTrue(initial['fresh']);self.assertFalse(initial['markdown']['PROGRESS.md']['changed'])
        newer=commit(self.repo,'PROGRESS.md','new docs');call(self.repo,'push','origin','master')
        second=observe(self.repo,config=self.cfg,persist=True)
        self.assertTrue(second['markdown']['PROGRESS.md']['changed']);self.assertEqual(second['default_sha'],newer);self.assertEqual(second['code_changes'],[])
        call(self.repo,'checkout','feature/haneul-java')
        peer=commit(self.repo,'project/contracts/v3/changed.schema.json','{}');call(self.repo,'push','origin','feature/haneul-java')
        third=observe(self.repo,config=self.cfg,persist=True)
        self.assertFalse(third['markdown']['PROGRESS.md']['changed']);self.assertEqual(third['peer_sha'],peer)
        self.assertTrue(third['requires_review']);self.assertEqual(third['impacts'][0]['category'],'D')
        self.assertTrue(since_start(second,third)['review_required'])
        self.assertFalse(observe(self.repo,offline=True,config=self.cfg)['fresh'])

    def test_team_vue_ref_move_requires_review(self):
        branch = 'integration/review-20261210'
        call(self.repo,'push','origin','HEAD:refs/heads/'+branch)
        initial = observe(self.repo,config=self.cfg,persist=True)
        self.assertEqual(initial['team_vue_sha'], self.base)
        change = commit(self.repo,'project/frontend-vue/index.html','fixture')
        call(self.repo,'push','origin','HEAD:refs/heads/'+branch)
        later = observe(self.repo,config=self.cfg)
        self.assertEqual(later['team_vue_sha'], change)
        self.assertEqual(since_start(initial,later)['changed'], {'team_vue_sha':(self.base,change)})

    def test_H07_guard_destinations_ancestry_and_history(self):
        new=commit(self.repo,'safe.txt','safe')
        allowed=f'HEAD {new} {SUBIN} {self.base}'
        self.assertEqual(validate(self.repo,'origin',REMOTE,[allowed])['after'],new)
        for destination in ('refs/heads/master','refs/heads/main','refs/heads/feature/haneul-java'):
            with self.assertRaises(ValueError): validate(self.repo,'origin',REMOTE,[f'HEAD {new} {destination} {self.base}'])
        for line in (f'HEAD {"0"*40} {SUBIN} {self.base}',f'HEAD {self.base} {SUBIN} {new}',f'HEAD {new} {SUBIN} {"0"*40}'):
            with self.assertRaises(ValueError):validate(self.repo,'origin',REMOTE,[line])
        with self.assertRaises(ValueError):validate(self.repo,'origin',REMOTE,[allowed,allowed])
        with self.assertRaises(ValueError):validate(self.repo,'origin',str(self.bare),[allowed])
        # A transient secret-like fixture still fails after its removal from HEAD.
        forbidden=commit(self.repo,'.env','fixture only');call(self.repo,'rm','.env');call(self.repo,'commit','-m','remove fixture')
        with self.assertRaises(ValueError):validate(self.repo,'origin',REMOTE,[f'HEAD {call(self.repo,"rev-parse","HEAD")} {SUBIN} {self.base}'])
        self.assertEqual(call(self.bare,'rev-parse',SUBIN),self.base)

    def test_reviewed_snapshot_preserves_team_tree_without_transferring_pdf_history(self):
        excluded = 'docs/team-review.pdf'
        project = 'project/backend-java/A.java'
        peer_branch = 'feature/haneul-java'
        call(self.repo, 'checkout', '-b', 'develop')
        develop = commit(self.repo, excluded, 'restricted fixture')
        call(self.repo, 'push', 'origin', 'develop')
        call(self.repo, 'checkout', peer_branch)
        call(self.repo, 'merge', '--ff-only', develop)
        peer = commit(self.repo, project, 'team code')
        call(self.repo, 'push', 'origin', peer_branch)
        call(self.repo, 'checkout', 'feature/subin-ai-vue')
        candidate = commit(self.repo, project, 'team code')
        snapshot = {'source': peer, 'excluded_document': excluded}

        self.assertTrue(observe(self.repo, config=self.cfg)['requires_review'])
        report = observe(self.repo, config=self.cfg, reviewed_snapshot=snapshot)
        self.assertFalse(report['requires_review'])
        self.assertFalse(report['develop_integrated'])
        self.assertEqual(report['reviewed_snapshot'], snapshot)
        self.assertEqual(validate(self.repo, 'origin', REMOTE, [f'HEAD {candidate} {SUBIN} {self.base}'])['after'], candidate)
        with self.assertRaisesRegex(ValueError, 'restricted artifact'):
            validate(self.repo, 'origin', REMOTE, [f'HEAD {peer} {SUBIN} {self.base}'])
        with self.assertRaisesRegex(ValueError, 'tree must differ'):
            observe(self.repo, config=self.cfg, reviewed_snapshot={**snapshot, 'excluded_document': 'docs/other.pdf'})
        with self.assertRaisesRegex(ValueError, 'requires live'):
            observe(self.repo, config=self.cfg, offline=True, reviewed_snapshot=snapshot)

        call(self.repo, 'checkout', peer_branch)
        commit(self.repo, project, 'new team code')
        call(self.repo, 'push', 'origin', peer_branch)
        call(self.repo, 'checkout', 'feature/subin-ai-vue')
        with self.assertRaisesRegex(ValueError, 'current develop and peer history'):
            observe(self.repo, config=self.cfg, reviewed_snapshot=snapshot)

    def test_real_pre_push_hook_against_local_bare(self):
        for file in ('guard.py','common.py','context.py','backend.py'):
            shutil.copy2(ROOT/'harness'/file,self.repo/'harness'/file)
        hook=self.repo/'.git/hooks/pre-push'
        launcher='pre-push-python' if os.name=='nt' else 'pre-push'
        shutil.copy2(ROOT/'harness'/launcher,hook);hook.chmod(0o755)
        call(self.repo,'config','ddalkkak.harnessPython',sys.executable)
        new=commit(self.repo,'safe.txt','safe')
        env = dict(os.environ, PATH=str(Path(sys.executable).parent)+os.pathsep+os.environ['PATH'])
        result=subprocess.run(['git','-C',str(self.repo),'push','--force','origin','HEAD:'+SUBIN],env=env,capture_output=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn(b'unapproved destination remote',result.stderr)
        self.assertEqual(call(self.bare,'rev-parse',SUBIN),self.base)


class EnvironmentTests(unittest.TestCase):
    def test_fixture_git_does_not_inherit_incomplete_numbered_config(self):
        from main import fixture_git_environment
        original = {'PATH': 'runtime', 'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_KEY_0': 'core.hooksPath'}
        self.assertEqual(fixture_git_environment(original), {'PATH': 'runtime'})
        self.assertEqual(original['GIT_CONFIG_COUNT'], '1')

    def test_stale_runtime_path_falls_back_to_current_path(self):
        from unittest.mock import patch
        from main import runtime_executable
        with patch.dict(os.environ, {}, clear=True), patch('main.shutil.which', return_value='current-node'):
            self.assertEqual(runtime_executable({'node':'no-such-runtime-20261211'},'node'),'current-node')


class TraceTests(unittest.TestCase):
    def test_H09_project_trace_and_lock(self):
        report=trace_validate(ROOT)
        self.assertEqual(report['summary']['requirements'],52)
        self.assertFalse(report['errors'],report['errors'])
        snapshot=json.loads((ROOT/'specs/trace.json').read_text(encoding='utf-8'))
        for key in ('source_files','requirements','summary','findings'):
            self.assertEqual(report[key],snapshot[key],f'stale trace snapshot: {key}')
        row=next(x for x in report['requirements'] if x['id']=='FR-22')
        self.assertTrue(row['acceptance_ids'] and row['apis'] and row['tables'] and row['test_candidates'])


if __name__=='__main__':unittest.main()
