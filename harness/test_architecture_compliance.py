from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import architecture
import compliance
from common import ROOT, read_json, write_json


class FitnessFixtures(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo=Path(folder.name)
        write_json(self.repo/architecture.RULES,read_json(ROOT/architecture.RULES))
        write_json(self.repo/architecture.BASELINE,{'basis':'fixture','entries':[]})
        self.path=lambda name: architecture.JAVA/'fixture'/name
        self.put(self.path('DraftController.java'),'package fixture; @RestController class DraftController { private DraftService service; }')
        self.put(self.path('DraftService.java'),'package fixture; class DraftService { private DraftMapper mapper; }')
        self.put(self.path('DraftMapper.java'),'package fixture; @Mapper interface DraftMapper {}')
        self.put(architecture.VUE/'team'/'main.ts',"import Tool from './Tool.vue'\n")
        self.put(architecture.VUE/'team'/'Tool.vue','<script setup>\n// fetch(\'/api/v1/drafts\') example\n</script>')
        self.put(architecture.AI/'main.py','from app.model_gateway import send\n')
        self.put(architecture.AI/'model_gateway.py','def send(): return None\n')
        payload=b'{"fixture":true}\n'
        v3=self.repo/'project/contracts/v3'
        v3.mkdir(parents=True)
        (v3/'fixture.json').write_bytes(payload)
        write_json(v3/'contract-lock.json',{'sha256':{'fixture.json':hashlib.sha256(payload).hexdigest()}})

    def put(self,path,source):
        dest=self.repo/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(source,encoding='utf-8')

    def test_clean_modules_and_comment(self):
        result=architecture.evaluate(self.repo)
        self.assertTrue(result['passed'],result['findings'])
        self.assertFalse(result['findings'])
        self.assertEqual(result['modules']['java']['type_edges'], 2)

    def test_controller_mapper_and_vue_cycle_fail_with_location(self):
        self.put(self.path('DraftController.java'),'package fixture;\n@RestController class DraftController { private DraftMapper mapper; }')
        self.put(architecture.VUE/'team'/'Tool.vue',"<script setup>\nimport './main'\n</script>")
        result=architecture.evaluate(self.repo)
        self.assertFalse(result['passed'])
        self.assertEqual({x['rule'] for x in result['findings']},{'ARCH-01','ARCH-02'})
        self.assertEqual(next(x for x in result['findings'] if x['rule']=='ARCH-01')['line'],2)

    def test_ai_db_and_team_demo_dependency_cannot_be_baselined(self):
        self.put(architecture.AI/'main.py','import sqlite3\n')
        self.put(architecture.VUE/'team'/'main.ts',"import '../demo/seed'\n")
        self.put(architecture.VUE/'demo'/'seed.ts','export const seed = []\n')
        findings=architecture.evaluate(self.repo)['findings']
        self.assertEqual({x['rule'] for x in findings},{'ARCH-03','ARCH-06'})
        write_json(self.repo/architecture.BASELINE,{'entries':[dict(x,review='unapproved fixture') for x in findings]})
        result=architecture.evaluate(self.repo)
        self.assertTrue(result['baseline_invalid'])
        self.assertFalse(result['passed'])

    def test_reviewed_boundary_and_resolved_debt(self):
        self.put(self.path('DraftController.java'),'package fixture; @RestController class DraftController { private DraftMapper mapper; }')
        finding=architecture.evaluate(self.repo)['findings'][0]
        write_json(self.repo/architecture.BASELINE,{'entries':[dict(finding,review='fixture review')]})
        self.assertTrue(architecture.evaluate(self.repo)['passed'])
        self.put(self.path('DraftController.java'),'package fixture; @RestController class DraftController { private DraftService service; }')
        result=architecture.evaluate(self.repo)
        self.assertEqual(result['resolved'],[finding['id']])


class ComplianceFixtures(unittest.TestCase):
    def test_development_does_not_claim_submission(self):
        result=compliance.evaluate(ROOT)
        self.assertFalse(result['errors'],result['errors'])
        self.assertTrue(result['passed'])
        self.assertFalse(result['submission_ready'])
        self.assertTrue({'F1304','F1308','A14'}.issubset(result['submission_blockers']))
        self.assertFalse(compliance.evaluate(ROOT,mode='submission')['passed'])

    def test_missing_official_id_is_a_development_error(self):
        manifest=deepcopy(read_json(ROOT/compliance.MANIFEST))
        manifest['features']=[item for item in manifest['features'] if item['id']!='F1308']
        def restricted_read(path):
            return manifest if path.name=='ssafy-compliance.json' else read_json(path)
        with patch('compliance.read_json',side_effect=restricted_read):
            report=compliance.evaluate(ROOT)
        self.assertFalse(report['passed'])
        self.assertIn('official features: missing, unsupported or duplicate IDs',report['errors'])

    def test_runtime_result_needs_head_group_and_model_browser_proof(self):
        with tempfile.TemporaryDirectory() as folder:
            repo=Path(folder)
            run=repo/'.harness/test-runs/fixture'
            base={'exit_code':0,'failures':0,'errors':0,'skipped':0,'model_http_confirmed':True,'vue_chrome_verified':True}
            groups=[]
            for group,(file,count) in compliance.MODEL_REPORTS.items():
                write_json(run/file,{**base,'tests':count})
                groups.append({'name':group,'status':'PASS'})
            write_json(repo/'.harness/tests-full.json',{'all_pass':True,'tree_clean':True,'head':'a','end_head':'a','report_dir':str(run),'results':groups})
            self.assertEqual(len(compliance.current_runtime_proof(repo,'a')),3)
            self.assertFalse(compliance.current_runtime_proof(repo,'b'))
            payload=read_json(run/'java-races.json')
            write_json(run/'java-races.json',{**payload,'vue_chrome_verified':False})
            self.assertEqual(len(compliance.current_runtime_proof(repo,'a')),2)

    def test_basic_feature_evidence_needs_current_database_and_vue_groups(self):
        with tempfile.TemporaryDirectory() as folder:
            repo=Path(folder)
            run=repo/'.harness/test-runs/fixture'
            groups=[{'name':name,'status':'PASS'} for name in ('runner-java-core-stub','java-default','vue-types','vue-build','vue-browser')]
            write_json(run/'java-core-cases.json',{'cases':[{'class':'fixture.PostingHttpIntegrationTest','method':'posting','status':'PASS'}]})
            write_json(run/'java-default-cases.json',{'cases':[{'class':'fixture.AccessPolicyTest','method':'access','status':'PASS'},{'class':'fixture.SkippedTest','method':'skipped','status':'SKIP'}]})
            summary={'all_pass':True,'tree_clean':True,'head':'a','end_head':'a','report_dir':str(run),'results':groups}
            write_json(repo/'.harness/tests-full.json',summary)
            self.assertEqual(compliance.current_basic_proof(repo,'a'),{'PostingHttpIntegrationTest','AccessPolicyTest'})
            self.assertFalse(compliance.current_basic_proof(repo,'b'))
            write_json(run/'java-core-cases.json',{'cases':[{'class':'fixture.PostingHttpIntegrationTest','method':'posting','status':'PASS'}, {'class':'fixture.PostingHttpIntegrationTest','method':'another','status':'SKIP'}]})
            self.assertEqual(compliance.current_basic_proof(repo,'a'),{'AccessPolicyTest'})
            write_json(repo/'.harness/tests-full.json',{**summary,'results':groups[:-1]})
            self.assertFalse(compliance.current_basic_proof(repo,'a'))
            write_json(repo/'.harness/tests-full.json',summary)
            write_json(run/'java-core-cases.json',{'cases':[{'class':'fixture.PostingHttpIntegrationTest','method':'posting','status':'FAIL'}]})
            self.assertFalse(compliance.current_basic_proof(repo,'a'))

    def test_feature_pass_requires_complete_cases_and_policy_checks(self):
        classes = {'DraftHttpIntegrationTest', 'PostingHttpIntegrationTest', 'LifecycleHttpIntegrationTest'}
        original_git = compliance.git

        def clean_git(repo, *args, **kwargs):
            if args == ('status', '--porcelain'):
                return ''
            return original_git(repo, *args, **kwargs)

        real_reports = [{'group': name} for name in compliance.MODEL_REPORTS]
        with patch('compliance.git', side_effect=clean_git), patch('compliance.current_runtime_proof', return_value=real_reports), patch('compliance.current_basic_proof', return_value=classes):
            report = compliance.evaluate(ROOT)
        rows = {r['id']: r['status'] for r in report['features']}
        self.assertEqual(rows['F1301'], 'PASS')
        self.assertEqual(rows['F1304'], 'PARTIAL')
        self.assertEqual(rows['F1305'], 'PARTIAL')
        self.assertFalse(report['submission_ready'])

    def test_reviewed_artifact_allows_only_status_manifest_to_change(self):
        with tempfile.TemporaryDirectory() as folder:
            repo=Path(folder)
            artifact=repo/'schema.sql'
            artifact.write_text('CREATE TABLE sample (id INT);')
            reviewed, head = 'a'*40, 'b'*40
            row={'final_artifact':'schema.sql','verified_git_sha':reviewed}

            def calls(*args, **kwargs):
                command=args[1:]
                if command==('rev-parse','--verify',f'{reviewed}^{{commit}}'):
                    return reviewed
                if command==('rev-parse','--verify',f'{reviewed}:schema.sql'):
                    return 'schema-blob'
                if command==('hash-object','--','schema.sql'):
                    return 'schema-blob'
                if command==('diff','--name-only',reviewed,head):
                    return compliance.MANIFEST
                raise AssertionError(command)

            with patch('compliance.git',side_effect=calls):
                self.assertTrue(compliance.reviewed_artifact_matches(repo,head,row))

            def source_changed(*args, **kwargs):
                if args[1:]==('diff','--name-only',reviewed,head):
                    return 'project/backend-java/src/Service.java'
                return calls(*args, **kwargs)

            with patch('compliance.git',side_effect=source_changed):
                self.assertFalse(compliance.reviewed_artifact_matches(repo,head,row))
