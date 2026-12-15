"""Build and verify only the four reproducible technical deliverables after a clean full run.

An attestation must be outside the Git tree it names. Never edit the official
manifest to insert its own future commit hash or let metadata claim approval.
"""
from collections import OrderedDict
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from common import ROOT, git, read_json, state_dir, write_json

FILES = {'A07': 'SpringBoot.zip', 'A08': 'Vue.zip', 'A09': 'DB_Schema.sql',
         'A10': 'synthetic-data.zip'}
DESIGN = 'project/docs/service-design-v3/'
INSTALL = ('01_schema_mysql84.sql', '03_immutability.sql', '04_matching_delta.sql',
           '05_review_delta.sql', '06_change_delta.sql', '07_delivery_delta.sql',
           '08_direct_invitation_delta.sql', '09_social_signup_delta.sql',
           '10_policy_lifecycle_delta.sql')
# Exact previously inspected synthetic inputs. A changed dataset needs review.
SYNTHETIC = {
    'verification/fixture_synthetic.sql': '78115af207b8b7b66bc9893072affbdaa37ebe20df1954b454293c47c6ccdadf',
    'required_skills.sql': '6e70bc91e479b99b6e457c98ab667068ae748f321ecddf4108cd99b3b4425865',
    'demo_optional.sql': '66012ea906279f114fd7625aed7ba7c3071bc0a04f2c89ab3b47c39dc0313558',
}
DATA_NOTE = """# 합성 자료만 포함한 시험 데이터

빈 격리 MySQL 8.4에 A09를 적용한 뒤 다음 중 한 경로만 선택한다.
* 제약 검증용 DB에 fixture_synthetic.sql을 적용한다. 회원 2명의 별도 시나리오다.
* 시연용 DB에 required_skills.sql, demo_optional.sql 순서로 적용한다.
  합성 개발자 100명과 경험 391건, 추천 자격자 85명이 기준이다.
두 DB를 합치거나 기존 DB에 실행하지 않는다. 실제 고객이나 포트폴리오 자료는 없다.
별도 외부 자료, 인증 정보, 모델 파일의 배포 권한을 부여하지 않는다.
"""
GROUPS = {'java-default', 'runner-java-core-stub', 'vue-types', 'vue-build',
          'vue-browser', 'vue-team-account', 'runner-java-change-real',
          'runner-java-review-real', 'runner-java-races-real', 'runner-java-compare-real',
          'runner-java-recommend-real', 'runner-java-consult-real', 'harness',
          'compliance', 'architecture'}


def digest(data):
    return sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def plain(path, root):
    check(path.resolve() == root.resolve() / path.relative_to(root)
          and not path.is_symlink(), 'unsafe path in local proof')
    return path


def clean(repo, head):
    check(re.fullmatch('[0-9a-f]{40}', head or '') and
          git(repo, 'rev-parse', 'HEAD') == head and not git(repo, 'status', '--porcelain'),
          'expected the same clean commit')
    flags = git(repo, 'ls-files', '-v', '-z', '--', 'project/backend-java',
                'project/frontend-vue', DESIGN).strip('\0').split('\0')
    check(all(f.startswith('H ') for f in flags), 'masked checkout or conflicted index')


def full_report(repo, head):
    clean(repo, head)
    state = plain(state_dir(repo), repo)
    latest = read_json(plain(state/'tests-full.json', repo))
    run = Path(latest['report_dir'])
    check(run.parent == state/'test-runs' and run.name not in ('', '.', '..'),
          'unexpected full report path')
    summary = plain(run/'summary.json', repo)
    check(read_json(summary) == latest and latest['head'] == latest['end_head'] == head
          and latest['profile'] == 'full' and latest['tree_clean'] is True
          and latest['all_pass'] is True and all(r['status'] == 'PASS' for r in latest['results'])
          and GROUPS <= {r['name'] for r in latest['results']}, 'full Chrome run required')
    core = plain(run/'java-core.json', repo)
    result = read_json(core)
    check(result['database'] == 'new isolated local MySQL' and result['tests'] > 0
          and not result['missing_classes']
          and result['errors'] == result['failures'] == result['skipped'] == result['exit_code'] == 0
          and all(result[k] is True for k in ('team_basic_chrome_verified',
                  'team_profile_chrome_verified', 'team_delete_chrome_verified')),
          'missing Java or team UI evidence')
    log = plain(run/'runner-java-core-stub.log', repo)
    # Core creates two independent DBs sequentially, then merges the two
    # disjoint test inventories. Both must show every install step in order.
    installs = re.findall(rb'(?m)^isolated-db ([^ ]+\.sql) batch=(\d+) ', log.read_bytes())
    batches = [(INSTALL[0], i) for i in range(1, 19)] + [(name, 1) for name in INSTALL[1:]]
    check([(name.decode('ascii'), int(batch)) for name, batch in installs] == batches * 2,
          'expected two complete core installations in order')
    hashes = {}
    count = 0
    for part in ('primary', 'secondary'):
        detail = plain(run/('core-'+part+'.json'), repo)
        row = read_json(detail)
        check(row['exit_code'] == row['failures'] == row['errors'] == row['skipped'] == 0
              and not row['missing'] and row['tests'] > 0, 'incomplete core partition')
        count += row['tests']
        hashes[part] = digest(detail.read_bytes())
    inventory = plain(run/'core-inventory.json', repo)
    cases = read_json(inventory)
    check(cases['matched'] is True and not cases['missing'] and not cases['unexpected']
          and cases['observed'] == cases['expected'] == result['tests'] == count,
          'core test inventory differs')
    return dict(head=head, run=run.name, summary=digest(summary.read_bytes()),
                java=digest(core.read_bytes()), setup=digest(log.read_bytes()),
                partitions=hashes, inventory=digest(inventory.read_bytes()))


def snapshot(repo, prefix):
    paths = git(repo, 'ls-files', '-z', '--', prefix).strip('\0').split('\0')
    check(paths and all(x.startswith(prefix) for x in paths), 'untracked source')
    out = {}
    for name in sorted(paths):
        f = plain(repo/name, repo)
        check(f.is_file() and '..' not in Path(name).parts and '\\' not in name
              and not set(Path(name).parts) & {'node_modules', '.git', '.harness', 'target', 'dist'}
              and not f.name.lower().startswith('.env')
              and f.suffix.lower() not in {'.pem', '.key', '.pfx', '.jks', '.gguf', '.jar'},
              'unsupported source file')
        out[name] = f.read_bytes()
    return out


def archive(files):
    buffer = BytesIO()
    with ZipFile(buffer, 'w') as z:
        for name, data in sorted(files.items()):
            z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    return buffer.getvalue()


def materials(repo):
    backend = snapshot(repo, 'project/backend-java/')
    vue = snapshot(repo, 'project/frontend-vue/')
    check('project/backend-java/pom.xml' in backend and 'project/frontend-vue/package.json' in vue
          and 'project/frontend-vue/src/team/main.ts' in vue, 'missing application entry')
    required = {'DB/'+s for s in INSTALL} | set(SYNTHETIC)
    tracked = set(git(repo, 'ls-files', '-z', '--', DESIGN).strip('\0').split('\0'))
    check({DESIGN+f for f in required} <= tracked, 'untracked installation input')
    ddl = OrderedDict()
    for script in INSTALL:
        path = DESIGN+'DB/'+script
        ddl[script] = plain(repo/path, repo).read_text(encoding='utf8').rstrip() + '\n'
    schema = '-- Apply to an explicitly selected, empty MySQL 8.4 schema.\n'
    schema += ''.join('\n-- '+key+'\n'+text for key,text in ddl.items())
    data = {'README.md': DATA_NOTE.encode('utf8')}
    for rel, known in SYNTHETIC.items():
        content = plain(repo/(DESIGN+rel), repo).read_bytes()
        check(digest(content) == known, 'unreviewed dataset')
        data[Path(rel).name] = content
    return {'A07': archive(backend), 'A08': archive(vue),
            'A09': schema.encode('utf8'), 'A10': archive(data)}


def folder(repo, proof):
    return plain(state_dir(repo)/'deliverables'/proof['head']/proof['run'], repo)


def register(repo):
    head = git(repo, 'rev-parse', 'HEAD')
    proof = full_report(repo, head)
    target = folder(repo, proof)
    files = materials(repo)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with TemporaryDirectory(dir=target.parent) as directory:
            temp = Path(directory)
            for key, name in FILES.items():
                (temp/name).write_bytes(files[key])
            write_json(temp/'record.json', dict(proof=proof, files={k: digest(v) for k,v in files.items()}))
            check(full_report(repo, head) == proof, 'run changed during export')
            temp.rename(target)
    verified = verify(repo, head)
    check(verified.keys() == FILES.keys(), 'prior export differs, preserved for inspection')
    return verified


def verify(repo, head):
    if not re.fullmatch('[0-9a-f]{40}', head or '') or not (state_dir(repo)/'deliverables'/head).is_dir():
        return {}
    try:
        proof = full_report(repo, head)
        dest = folder(repo, proof)
        record = read_json(plain(dest/'record.json', repo))
        check(record['proof'] == proof, 'stale evidence')
        found = {}
        for key, expected in materials(repo).items():
            file = plain(dest/FILES[key], repo)
            if (file.is_file() and file.stat().st_size == len(expected)
                    and digest(expected) == record['files'].get(key)
                    and file.read_bytes() == expected):
                found[key] = dict(final_artifact=file.relative_to(repo).as_posix(),
                                  verified_git_sha=head, verified_sha256=digest(expected),
                                  verified_run=proof['run'])
        clean(repo, head)
        return found
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RuntimeError):
        return {}


if __name__ == '__main__':
    import json
    print(json.dumps(register(ROOT), indent=2))
