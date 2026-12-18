import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from user_acceptance import unique, verify
from java_evidence import parameterized_coverage


class AcceptanceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/'report.json'
        self.source = {f'FR-{i:02}-AC0{j}':str((i,j)) for i in range(1,53) for j in [1,2]}
        self.rows = {k:dict(source=v, status='PASS', observed='review '+v, positive='saved', negative='denied',
                            role='owner', remaining='', proof=[self.artifact(k, [k])]) for k,v in self.source.items()}
        self.reviews = {k:dict(status='PASS', observed='read '+k) for k in ['B','C']}
        self.record = dict(head='same', conditions=self.rows, full=self.artifact('full', dict(
            head='same', end_head='same', profile='full', tree_clean=True, all_pass=True)))

    def artifact(self, name, data):
        content = json.dumps(data).encode() if not isinstance(data, bytes) else data
        (self.root/name).write_bytes(content)
        return dict(file=name, sha256=hashlib.sha256(content).hexdigest())

    def run_gate(self, extra_inputs=None):
        plan = self.artifact('inputs', {k:{'role':k} for k in self.reviews} | (extra_inputs or {}))
        output = self.artifact('observed', b'\n'.join(json.dumps(dict(id=k, result=['x'], http=200,
            pair=True, mode='inference', inference_build='test')).encode() for k in self.reviews))
        self.record['independent'] = self.artifact('review', dict(
            head='same', type='synthetic-held-out', reviews=self.reviews, plan=plan, output=output))
        return verify(self.record, self.path, self.source, 'same')

    def test_94_and_93(self):
        for i, row in enumerate(self.rows.values()):
            row.update(status='PARTIAL', remaining='needs evidence')
            if i == 9:
                self.assertTrue(self.run_gate()['target_reached'])
            if i == 10:
                self.assertFalse(self.run_gate()['target_reached'])
                break

    def test_changed_proof(self):
        self.artifact('FR-01-AC01', ['changed'])
        self.assertRaises(ValueError, self.run_gate)

    def test_changed_revision(self):
        self.record.update(head='old')
        self.assertRaises(ValueError, self.run_gate)

    def test_missing_or_duplicate(self):
        self.rows.pop('FR-27-AC01')
        self.assertRaises(ValueError, self.run_gate)
        self.assertRaises(ValueError, unique, [('AC',1),('AC',2)])

    def test_missing_negative(self):
        self.rows['FR-01-AC01']['negative'] = ''
        self.assertRaises(ValueError, self.run_gate)

    def test_one_persona(self):
        self.reviews.pop('B')
        self.assertRaises(ValueError, self.run_gate)

    def test_broken_sentence_cannot_pass(self):
        self.reviews['B'].update(status='FAIL', observed='unfinished question')
        self.assertRaises(ValueError, self.run_gate)
        self.rows['FR-27-AC02'].update(status='PARTIAL', remaining='question')
        self.assertFalse(self.run_gate()['gate_pass'])

    def test_regression_cannot_disappear(self):
        self.assertRaisesRegex(ValueError, 'missing or unexpected output', self.run_gate,
                               {'original': {'input': {'task': 'CONSULT'}}})

    def test_open_failure_is_not_release(self):
        self.rows['FR-01-AC01'].update(status='FAIL', remaining='bug')
        self.assertFalse(self.run_gate()['gate_pass'])

    def test_parameterized_placeholder_needs_both_rows_together(self):
        f = self.root/'project/backend-java/src/test/java/one/Example.java'
        f.parent.mkdir(parents=True)
        f.write_text('@ValueSource(strings = {"a","b"}) void auth(String name) {}', encoding='utf8')
        def case(suffix, status='PASS', filename='run'):
            return {'class':'one.Example', 'method':'auth(String)'+suffix, 'status':status,
                    'observations':[{'status':status, 'file':filename}]}
        a = [case('', 'SKIP'), case('[1]')]
        self.assertFalse(parameterized_coverage(self.root, a))
        self.assertFalse(parameterized_coverage(self.root, a+[case('[2]', 'FAIL')]))
        self.assertFalse(parameterized_coverage(self.root, a+[case('[2]', filename='other')]))
        self.assertEqual(parameterized_coverage(self.root, a+[case('[2]')])[0]['passed_indices'], [1, 2])
