from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from common import ROOT, write_json, read_json
import release_proof as bind


class TechnicalDeliverables(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.repo = Path(box.name).resolve()
        self.head = 'a' * 40
        self.state = self.repo / '.harness'
        self.run = self.state/'test-runs'/'example'
        self.report = dict(profile='full', tree_clean=True, head=self.head,
                           end_head=self.head, all_pass=True, report_dir=str(self.run),
                           results=[dict(name=name,status='PASS') for name in sorted(bind.GROUPS)])
        self._summary()
        write_json(self.run/'java-core.json', dict(
            database='new isolated local MySQL', tests=2, failures=0, errors=0, skipped=0,
            exit_code=0, missing_classes=[], team_basic_chrome_verified=True,
            team_profile_chrome_verified=True, team_delete_chrome_verified=True))
        for db in ('primary', 'secondary'):
            write_json(self.run/f'core-{db}.json', dict(tests=1, failures=0, errors=0,
                       skipped=0, exit_code=0, missing=[]))
        write_json(self.run/'core-inventory.json', dict(observed=2, expected=2,
                   missing=[], unexpected=[], matched=True))
        self.part=''.join(f'isolated-db {script} batch={i} seconds=0.1\n'
                          for script in bind.INSTALL
                          for i in range(1, 19 if script.startswith('01_') else 2))
        (self.run/'runner-java-core-stub.log').write_text(self.part * 2, encoding='utf8')
        self.git_status = ''
        self.files = {k:k.encode() for k in bind.FILES}
        for mock in [patch.object(bind,'git',side_effect=self.git),
                     patch.object(bind,'materials',side_effect=lambda repo:self.files)]:
            mock.start()
            self.addCleanup(mock.stop)
        self.ok = bind.register(self.repo)
        self.dest = self.state/'deliverables'/self.head/self.run.name

    def git(self, repo, command, *args):
        if command=='ls-files':
            return 'H project/file'
        return self.head if command=='rev-parse' else self.git_status

    def _summary(self):
        write_json(self.run/'summary.json', self.report)
        write_json(self.state/'tests-full.json', self.report)

    def current(self):
        return bind.verify(self.repo, self.head)

    def test_register_is_repeatable_and_never_covers_policy(self):
        self.assertEqual(set(self.ok), {'A07','A08','A09','A10'})
        self.assertEqual(bind.register(self.repo), self.ok)
        self.assertEqual(self.current(), self.ok)

    def test_stale_head_dirty_tree_and_failed_full_are_rejected(self):
        self.assertEqual(bind.verify(self.repo, 'f'*40), {})
        self.git_status = 'M app'
        self.assertFalse(self.current())
        self.git_status = ''
        self.report['all_pass'] = False
        self._summary()
        self.assertFalse(self.current())
        with self.assertRaises(ValueError):
            bind.register(self.repo)

    def test_forged_digest_does_not_replace_source_comparison(self):
        (self.dest/bind.FILES['A07']).write_bytes(b'xyz')
        record=read_json(self.dest/'record.json')
        record['files']['A07']=bind.digest(b'xyz')
        write_json(self.dest/'record.json',record)
        self.assertNotIn('A07', self.current())
        self.assertIn('A09', self.current())
        with self.assertRaises(ValueError):
            bind.register(self.repo)

    def test_new_run_cannot_inherit_or_mix_old_run(self):
        self.report['at_kst']='new'
        self._summary()
        self.assertFalse(self.current())
        self.report['results'] = [r for r in self.report['results'] if r['name']!='vue-browser']
        self._summary()
        with self.assertRaises(ValueError):
            bind.register(self.repo)

    def test_changed_source_rejected_even_with_intact_sidecar(self):
        self.files['A08'] = b'new vue'
        self.assertNotIn('A08', self.current())
        self.assertIn('A07', self.current())

    def test_each_database_needs_exact_batches(self):
        for bad in (self.part, self.part*3, self.part+self.part.replace('batch=9 ', 'batch=10 ')):
            (self.run/'runner-java-core-stub.log').write_text(bad,encoding='utf8')
            with self.assertRaises(ValueError):
                bind.full_report(self.repo,self.head)

    def test_missing_core_test_must_block_registration(self):
        f=self.run/'core-secondary.json'
        write_json(f, {**read_json(f),'tests':2})
        with self.assertRaises(ValueError):
            bind.full_report(self.repo,self.head)


    def test_missing_sql_stage_and_corrupt_record_fail_closed(self):
        record=self.dest/'record.json'
        record.write_text('{','utf8')
        self.assertFalse(self.current())
        (self.run/'runner-java-core-stub.log').write_text('','utf8')
        with self.assertRaises(ValueError):
            bind.full_report(self.repo,self.head)


class RealSources(unittest.TestCase):
    def test_reproducible_files_are_built_from_the_reviewed_inputs(self):
        from zipfile import ZipFile
        from io import BytesIO
        result = bind.materials(ROOT)
        for code, name in [('A07', 'project/backend-java/pom.xml'),
                           ('A08', 'project/frontend-vue/src/team/main.ts')]:
            with ZipFile(BytesIO(result[code])) as package:
                self.assertIsNone(package.testzip())
                self.assertEqual(package.read(name),(ROOT/name).read_bytes())
        self.assertNotIn(b'02_delta_from_planning', result['A09'])
        self.assertIn(b'10_policy_lifecycle_delta.sql', result['A09'])
        with ZipFile(BytesIO(result['A10'])) as data:
            self.assertEqual(set(data.namelist()), {'README.md', 'fixture_synthetic.sql',
                                                    'required_skills.sql', 'demo_optional.sql'})
        with patch.dict(bind.SYNTHETIC, {'demo_optional.sql':'0'*64}):
            with self.assertRaises(ValueError):
                bind.materials(ROOT)
