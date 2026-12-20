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
        self.reviews = {k:dict(status='PASS', observed='read '+k) for k in ['B','C']+[str(i) for i in range(38)]}
        self.record = dict(head='same', conditions=self.rows, full=self.artifact('full', dict(
            head='same', end_head='same', profile='full', tree_clean=True, all_pass=True)))

    def artifact(self, name, data):
        content = json.dumps(data).encode() if not isinstance(data, bytes) else data
        (self.root/name).write_bytes(content)
        return dict(file=name, sha256=hashlib.sha256(content).hexdigest())

    def run_gate(self, extra_inputs=None, change=None):
        inputs, outputs = {}, []
        for i, k in enumerate(self.reviews):
            answers = [dict(question_id='q-detail',answer_text='네')] if i<13 else []
            req = dict(task='CONSULT', request_id=k, context={'draft':i}, sources=[],
                       payload={'answers':answers,'brief':'요청 '+k})
            inputs[k] = {'role':'client'+str(i%10),'input':req}
            content = json.dumps(req, ensure_ascii=False, separators=(',', ':')).encode()
            outputs.append(dict(id=k, task='CONSULT', request_sha256=hashlib.sha256(content).hexdigest(),
                response_id=k, echo=req['context'], result=['x'], http=200, ms=1300,
                pair=True, mode='inference', inference_build='test', build='test'))
        if change:
            change(inputs, outputs)
        plan = self.artifact('inputs', inputs | (extra_inputs or {}))
        output = self.artifact('observed', b'\n'.join(json.dumps(r).encode() for r in outputs))
        self.record['independent'] = self.artifact('review', dict(
            head='same', type='synthetic-held-out', reviews=self.reviews, plan=plan, output=output))
        return verify(self.record, self.path, self.source, 'same')

    def test_99_of_104_required_even_with_blocked_or_missing(self):
        for i, status in enumerate(['BLOCKED', 'NOT_RUN', 'PARTIAL', 'BLOCKED', 'PARTIAL', 'NOT_RUN']):
            list(self.rows.values())[i].update(status=status, remaining='needs evidence')
            result = self.run_gate()
            self.assertEqual((result['required'], result['total']), (99, 104))
            self.assertEqual(result['target_reached'], i < 5)

    def test_independent_partial_keeps_acceptance_open(self):
        self.reviews['B'].update(status='PARTIAL', observed='missing condition')
        self.rows['FR-27-AC02'].update(status='PARTIAL', remaining='unverified dialogue')
        result = self.run_gate()
        self.assertTrue(result['target_reached'])
        self.assertEqual(result['independent_incomplete'], ['B'])
        self.assertFalse(result['gate_pass'])

    def test_two_separate_targets_and_unresolved_issues(self):
        self.reviews = {str(i):dict(status="PASS", observed="checked") for i in range(40)}
        self.rows["FR-27-AC01"].update(status="PARTIAL",remaining="missing review")
        for i in range(3):
            self.reviews[str(i)].update(status="PARTIAL")
            result = self.run_gate()
            self.assertEqual(result["independent_required"],38)
            self.assertEqual(result["independent_model_passed"],39-i)
            self.assertEqual(result["both_targets_reached"],i<2)
            self.assertFalse(result["gate_pass"])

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
        with self.assertRaisesRegex(ValueError,'distinct roles|multiple personas'):
            self.run_gate(change=lambda inputs, _: [v.update(role='same') for v in inputs.values()])

    def test_incomplete_or_mismatched_consultation(self):
        for key,val in [('response_id','old'),('echo',{}),('request_sha256','bad'),('ms',22001),
                        ('build','changed')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.run_gate(change=lambda _, rows: rows[0].update({key:val}))
        def duplicate(inputs, outputs):
            request = inputs['C']['input']
            request['payload'].update(brief='요청 B')
            outputs[1]['request_sha256'] = hashlib.sha256(json.dumps(
                request, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()
        with self.assertRaisesRegex(ValueError,'reused consultation'):
            self.run_gate(change=duplicate)
        self.reviews.pop('B')
        self.assertRaisesRegex(ValueError,'exactly 40',self.run_gate)

    def test_rule_fallback_stays_in_denominator(self):
        result = self.run_gate(change=lambda _, rows: [r.update(mode='rules') for r in rows[:3]])
        self.assertEqual(result['independent_model_passed'],37)
        self.assertFalse(result['both_targets_reached'])
        self.assertFalse(result['gate_pass'])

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
