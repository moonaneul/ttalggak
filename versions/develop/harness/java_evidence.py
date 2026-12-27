"""Extract current-run Surefire method outcomes without copying properties or logs."""
import json
import re
from collections import Counter, defaultdict
from xml.etree import ElementTree


def surefire_cases(backend, started, filters=None):
    classes = []
    cases = []
    for path in sorted((backend/'target/surefire-reports').glob('TEST-*.xml')):
        if path.stat().st_mtime < started:
            continue
        name = path.stem.removeprefix('TEST-')
        if filters is not None and name.rsplit('.', 1)[-1] not in filters:
            continue
        report = ElementTree.parse(path).getroot()
        classes.append(name)
        for item in report.findall('testcase'):
            skipped = item.find('skipped')
            if skipped is not None:
                message = skipped.get('message', '')
                # Retain only the declared condition, never arbitrary skipped messages.
                env = re.search(r'\bRUN_[A-Z0-9_]+\b', message)
                status, reason = 'SKIP', env[0] if env else 'OTHER_CONDITION'
            elif item.find('failure') is not None:
                status, reason = 'FAIL', None
            elif item.find('error') is not None:
                status, reason = 'ERROR', None
            else:
                status, reason = 'PASS', None
            cases.append({'class': name, 'method': item.attrib['name'], 'status': status, 'condition': reason})
    return {'classes': classes, 'cases': cases, 'tests': len(cases),
            'failures': sum(x['status']=='FAIL' for x in cases),
            'errors': sum(x['status']=='ERROR' for x in cases),
            'skipped': sum(x['status']=='SKIP' for x in cases)}


def summarize(repo, run_dir, head):
    """Combine only the method evidence produced in this run, retaining skipped profiles."""
    observations = defaultdict(list)
    default = run_dir/'java-default-cases.json'
    default_data = json.loads(default.read_text(encoding='utf-8')) if default.is_file() else {'cases': []}
    for file in sorted(run_dir.glob('java-*-cases.json')):
        result = json.loads(file.read_text(encoding='utf-8'))
        for case in result['cases']:
            key = (case['class'], case['method'])
            observations[key].append({'status':case['status'], 'file':file.name, 'condition':case['condition']})
    unique = []
    for (cls,method), results in sorted(observations.items()):
        statuses = {entry['status'] for entry in results}
        status = 'FAIL' if statuses.intersection({'FAIL','ERROR'}) else 'PASS' if 'PASS' in statuses else 'SKIP'
        unique.append({'class':cls,'method':method,'status':status,'observations':results})
    lookup = {(case['class'],case['method']):case for case in unique}
    by_condition = Counter(case['condition'] for case in default_data['cases'] if case['status']=='SKIP')
    still_skipped = [case for case in unique if case['status']=='SKIP']
    review = json.loads((repo/'specs/sdd3-review-index.json').read_text(encoding='utf-8'))
    acceptance = []
    for aid, row in review['acceptance'].items():
        links = [lookup[(ref['class'],ref['method'])] for ref in row['tests'] if (ref['class'],ref['method']) in lookup]
        statuses = {x['status'] for x in links}
        status = row['if_unexecuted']
        if 'FAIL' in statuses:
            status = 'FAIL'
        elif 'PASS' in statuses:
            status = row['target'] if len(links)==len(row['tests']) and statuses=={'PASS'} else 'PARTIAL'
        acceptance.append({'id':aid, 'status':status, 'scope':row['scope'], 'tests':links})
    return {'head':head,'default_skip_by_condition':dict(by_condition),
            'java_counts':dict(Counter(case['status'] for case in unique)), 'remaining_skip':still_skipped,
            'acceptance_counts':dict(Counter(x['status'] for x in acceptance)), 'acceptance':acceptance}
