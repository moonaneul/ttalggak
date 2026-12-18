"""Check a reviewed, local evidence bundle. This is not a semantic judge or a release authorization."""
import hashlib
import json
from collections import Counter
from pathlib import Path

STATES = {'PASS', 'FAIL', 'PARTIAL', 'BLOCKED', 'NOT_RUN'}


def require(value, why):
    if not value:
        raise ValueError(why)


def unique(pairs):
    data = {}
    for key, value in pairs:
        require(key not in data, 'duplicate key: '+key)
        data[key] = value
    return data


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def verify(report, manifest, criteria, head):
    root = manifest.resolve().parent
    require(report['head'] == head, 'wrong revision')
    require(len(criteria) == 104 and set(report['conditions']) == set(criteria), 'require all 104 criteria')
    hashes = {}

    def artifact(ref):
        rel = Path(ref['file'])
        require(not rel.is_absolute() and '..' not in rel.parts, 'invalid proof path')
        path = (root / rel).resolve(strict=True)
        require(path.is_relative_to(root) and path.is_file() and path != manifest.resolve(), 'invalid proof')
        if path not in hashes:
            require(path.stat().st_size, 'empty proof')
            with path.open('rb') as f:
                hashes[path] = hashlib.file_digest(f, 'sha256').hexdigest()
        require(hashes[path] == ref['sha256'], 'changed proof: '+str(rel))
        return path

    full = load(artifact(report['full']))
    require(full['head'] == full['end_head'] == head and full['profile'] == 'full' and full['tree_clean'],
            'run full on exactly this clean checkout')
    counts = Counter()
    reviewed = set()
    for key, row in report['conditions'].items():
        require(row['source'] == criteria[key], 'changed requirement '+key)
        state = row['status']
        require(state in STATES and row['observed'].strip(), 'missing review '+key)
        counts[state] += 1
        evidence = {artifact(ref) for ref in row['proof']}
        if state != 'PASS':
            require(row['remaining'].strip(), 'missing gap '+key)
            continue
        require(not row['remaining'] and evidence, 'incomplete '+key)
        require(row['role'].strip() and row['positive'].strip() and row['negative'].strip(), 'missing scenario '+key)
        require(row['positive'] != row['negative'], 'duplicate checks '+key)
        review = (row['observed'].strip(), frozenset(evidence))
        require(review not in reviewed, 'repeated review '+key)
        reviewed.add(review)
    independent = load(artifact(report['independent']))
    require(independent['head'] == head and independent['type'] == 'synthetic-held-out', 'wrong evaluation')
    plan = load(artifact(independent['plan']))
    outputs = [json.loads(s, object_pairs_hook=unique)
               for s in artifact(independent['output']).read_text(encoding='utf8').splitlines()]
    subjects = {key for key, val in plan.items() if val.get('role')}
    require(len({plan[k]['role'] for k in subjects}) >= 2, 'multiple personas required')
    require(len(outputs) == len({r['id'] for r in outputs}), 'duplicate outputs')
    results = {r['id']: r for r in outputs}
    require(set(results) == set(plan), 'missing or unexpected output for fixed plan')
    require(set(independent['reviews']) == subjects and subjects <= results.keys(), 'missing held-out review')
    if all(report['conditions']['FR-27-AC0'+i]['status'] == 'PASS' for i in '12'):
        for key in plan:
            if plan[key].get('input', {}).get('task') == 'CONSULT':
                output = results[key]
                require(output['http'] == 200 and output['pair'] is True and output['result'],
                        'invalid consultation regression '+key)
    for key in subjects:
        opinion, output = independent['reviews'][key], results[key]
        require(opinion['status'] in STATES and opinion['observed'].strip(), 'missing rationale '+key)
        if opinion['status'] == 'PASS':
            require(output['http'] == 200 and output['pair'] is True and output['result'], 'no valid result '+key)
            require(output.get('mode') == 'rules' or
                    (output.get('mode') == 'inference' and output.get('inference_build')), 'unidentified engine '+key)
    require(any(results[k].get('mode') == 'inference' and results[k].get('inference_build')
                for k in subjects), 'no model evidence')
    if any(r['status'] != 'PASS' for r in independent['reviews'].values()):
        require(not all(report['conditions']['FR-27-AC0'+i]['status'] == 'PASS' for i in '12'),
                'unresolved consultation failures')
    reached = counts['PASS'] >= 94
    independent_failures = sorted(k for k, v in independent['reviews'].items() if v['status'] == 'FAIL')
    return dict(head=head, counts=dict(counts), total=104, required=94, target_reached=reached,
                all_conditions_passed=counts['PASS'] == 104, technical_pass=full['all_pass'], independent_count=len(subjects), proof_files=len(hashes),
                gate_pass=reached and full['all_pass'] is True and counts['FAIL'] == 0 and not independent_failures,
                independent_failures=independent_failures,
                unverified=[k for k, v in report['conditions'].items() if v['status'] != 'PASS'],
                scope='User acceptance review. Submission and operational approval are separate.')


def check(repo, path, head):
    requirements = load(repo/'specs/trace.json')['requirements']
    rows = [x for r in requirements for x in r['acceptance_trace']]
    require(len(rows) == 104, 'check the approved scope before changing this audit')
    try:
        return verify(load(path), path, {x['id']: x['expected'] for x in rows}, head)
    except (AttributeError, TypeError, IndexError) as ex:
        raise ValueError('malformed evidence bundle') from ex
