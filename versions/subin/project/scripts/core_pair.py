"""Run the unchanged Core test list in two independently provisioned MySQL databases."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile
import time

# Keep the browser test in the original module, where it can open ../frontend-vue.
# Split by measured Surefire cost, not by test count. All other classes stay in the first set.
SECONDARY = frozenset({'DASHBOARD', 'REVIEW', 'LIFECYCLE', 'CONTRACT_DRAFT', 'POLICY', 'FEEDBACK'})
BUDGET = 900


def split_classes(classes):
    if not SECONDARY.issubset(classes) or len(set(classes.values())) != len(classes):
        raise ValueError('core test list changed; review isolation and duplicates')
    return tuple(tuple(v for k, v in classes.items() if (k in SECONDARY) == secondary)
                 for secondary in (False, True))


def command_result(command, cwd, env, deadline):
    # A single wall-clock deadline, including the second database's preparation.
    if time.monotonic() >= deadline:
        return 124, b'Core deadline expired before Maven launch.'
    with subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as proc:
        try:
            text, _ = proc.communicate(timeout=max(0, deadline - time.monotonic()))
            return proc.returncode, text
        except subprocess.TimeoutExpired:
            # Maven on this Windows runner is a .cmd file. Stop only this child tree.
            if proc.poll() is None:
                try:
                    subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/taskkill.exe'),
                                    '/PID', str(proc.pid), '/T', '/F'],
                                   capture_output=True, timeout=8, check=True)
                finally:
                    if proc.poll() is None:
                        proc.kill()
            text, _ = proc.communicate(timeout=8)
            return 124, text + b'\nCore shared 900s deadline exceeded.'


def compare_inventory(default_cases, selected, observed):
    expected = Counter((row['class'], row['method']) for row in default_cases
                       if row['class'].rsplit('.', 1)[-1] in selected)
    actual = Counter((row['class'], row['method']) for row in observed)
    return dict(expected=sum(expected.values()), observed=sum(actual.values()),
                missing=sorted((expected - actual).elements()),
                unexpected=sorted((actual - expected).elements()), matched=expected == actual)


def run_core(backend, out, command, env, classes, make_database, read_cases):
    primary, secondary = split_classes(classes)
    begin = time.monotonic()
    deadline = begin + BUDGET

    def run(label, directory, environment, selected):
        argv = [x for x in command if not str(x).startswith('-Dtest=')]
        argv.extend(['-o', '-Dtest=' + ','.join(selected), 'test'])
        started = time.time()
        code, raw = command_result(argv, directory, environment, deadline)
        logs = raw.decode('utf-8', errors='replace').replace(environment['DB_PASSWORD'], '[redacted]')
        (out/f'core-{label}.log').write_text(logs, encoding='utf-8')
        report = read_cases(directory, started, set(selected))
        observed = {cls.rsplit('.', 1)[-1] for cls in report['classes']}
        missing = sorted(set(selected) - observed)
        if missing or report['failures'] or report['errors'] or not report['cases']:
            code = code or 1
        details = dict(expected=list(selected), missing=missing, exit_code=code,
                       elapsed_s=round(time.time() - started, 3), finished_s=round(time.monotonic() - begin, 3),
                       tests=report['tests'], failures=report['failures'], errors=report['errors'],
                       skipped=report['skipped'])
        (out/f'core-{label}.json').write_text(json.dumps(details, indent=2), encoding='utf-8')
        return code, logs, report

    def second():
        with tempfile.TemporaryDirectory(prefix='ddalkkak-core-') as folder:
            root = Path(folder)
            module = root/'backend-java'
            module.mkdir()
            shutil.copy2(backend/'pom.xml', module/'pom.xml')
            for src in ('src', '.mvn'):
                shutil.copytree(backend/src, module/src)
            with make_database(root) as other:
                if other['DB_PORT'] == env['DB_PORT']:
                    raise ValueError('independent loopback MySQL ports are required')
                other.update({f'RUN_{name}_INTEGRATION': 'true' for name in classes})
                return run('secondary', module, other, secondary)

    with ThreadPoolExecutor(max_workers=1) as executor:
        other = executor.submit(second)
        first = run('primary', backend, env, primary)
        results = [first, other.result()]
    merged = {k: sum((r[2][k] for r in results), [] if k in ('classes', 'cases') else 0)
              for k in ('classes', 'cases', 'tests', 'errors', 'failures', 'skipped')}
    combined = '\n'.join(r[1] for r in results)
    exit_code = next((code for code, _, _ in results if code), 0)
    # Full and java profiles already collected the disabled test names in this run.
    # Check the method multiset as well as the class set, including skipped methods.
    default = out / 'java-default-cases.json'
    if default.is_file():
        earlier = json.loads(default.read_text(encoding='utf-8'))
        inventory = compare_inventory(earlier['cases'], set(classes.values()), merged['cases'])
        (out/'core-inventory.json').write_text(json.dumps(inventory, indent=2), encoding='utf-8')
        if not inventory['matched']:
            exit_code = exit_code or 1
    return subprocess.CompletedProcess(command, exit_code), combined, merged
