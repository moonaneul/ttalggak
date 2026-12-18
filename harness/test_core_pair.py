"""Offline runner checks. No database, service, Maven or Git processes."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import ast
import importlib.util
import json
import threading

SCRIPTS = Path(__file__).resolve().parents[1] / 'project/scripts'
_spec = importlib.util.spec_from_file_location('core_pair', SCRIPTS/'core_pair.py')
core = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(core)


def current_groups():
    tree = ast.parse((SCRIPTS/'verify_java_change.py').read_text(encoding='utf-8'))
    return next(ast.literal_eval(node.value) for node in ast.walk(tree)
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == 'core_suites')


class CoreRunnerTests(TestCase):
    def test_inventory_is_not_just_a_count(self):
        a = {'class':'team.First', 'method':'check'}
        b = {'class':'team.Last', 'method':'check'}
        wanted = {'First', 'Last'}
        self.assertTrue(core.compare_inventory([a,b], wanted, [b,a])['matched'])
        self.assertFalse(core.compare_inventory([a,b], wanted, [a,a])['matched'])

    def test_both_parts_share_deadline_and_cannot_hide_a_failed_shard(self):
        groups = current_groups()
        expected = set(groups.values())
        first, second = core.split_classes(groups)
        self.assertEqual(18, len(expected))
        self.assertIn('AuthCapabilitiesHttpIntegrationTest', expected)
        self.assertIn('ReferenceProjectHttpIntegrationTest', expected)
        self.assertEqual(900, core.BUDGET)
        self.assertEqual(expected, set(first) | set(second))
        self.assertFalse(set(first) & set(second))
        self.assertIn('AuthHttpIntegrationTest', first)
        with TemporaryDirectory() as temp:
            work = Path(temp)
            module = work/'main'
            for folder in ('src', '.mvn'):
                (module/folder).mkdir(parents=True)
            (module/'pom.xml').write_text('fixture')
            observations = {}
            joined = threading.Barrier(2)
            cleaned = []

            @contextmanager
            def fake_db(root):
                try:
                    yield {'DB_PORT':'second','DB_PASSWORD':'synthetic'}
                finally:
                    cleaned.append(root)

            def execute(argv, directory, env, deadline):
                names = next(x.split('=')[1] for x in argv if x.startswith('-Dtest='))
                observations[env['DB_PORT']] = (directory, deadline, tuple(names.split(',')))
                joined.wait(timeout=5)
                return (2 if env['DB_PORT']=='second' else 0), b'synthetic'

            def read_cases(_module, _started, names):
                cases = [{'class':n, 'method':'canary'} for n in sorted(names)]
                return dict(cases=cases, classes=list(names), tests=len(cases), failures=0, errors=0, skipped=0)

            with mock.patch.object(core, 'command_result', execute):
                result, log, report = core.run_core(module, work, ['test-double'],
                    {'DB_PORT':'first','DB_PASSWORD':'synthetic'}, groups, fake_db, read_cases)
            self.assertNotEqual(observations['first'][0], observations['second'][0])
            self.assertEqual(observations['first'][1], observations['second'][1])
            self.assertEqual(first, observations['first'][2])
            self.assertEqual(second, observations['second'][2])
            self.assertEqual(2, result.returncode)
            self.assertEqual(expected, set(report['classes']))
            self.assertNotIn('synthetic', log)
            self.assertEqual(1, len(cleaned))
            self.assertFalse(cleaned[0].exists())
