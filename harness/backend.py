"""Observe the peer's documentation and source separately, without changing HEAD."""
import json
import re
import subprocess
from pathlib import Path, PurePosixPath
from common import ROOT, allowed_remote, configuration, git, is_ancestor, now, read_json, state_dir, write_json


def read_ref(repo, ref):
    return git(repo, 'rev-parse', '--verify', ref, check=False)


def markdown(repo, sha):
    return sorted(p for p in git(repo, 'ls-tree', '-r', '--name-only', sha).splitlines()
                  if p.lower().endswith('.md'))


def changed_paths(repo, old, new):
    if not old or not read_ref(repo, old + '^{commit}'):
        return None
    return [line.split('\t') for line in git(repo, 'diff', '--name-status', '--no-renames', old, new).splitlines()]


def code_impact(path):
    if path.startswith('project/contracts/') or '/service-design-v3/DB/' in path or '/service-design-v3/API/' in path or 'openapi' in path.lower():
        return 'D', 'contract/DDL/API candidate; require compatibility review'
    if 'Controller.java' in path or 'Dtos.java' in path or 'Mapper' in path or 'Security' in path or 'Access' in path or '/auth/' in path:
        return 'D', 'public DTO, persistence or permission candidate; require review'
    if '/src/test/' in path or 'check_ai_contract' in path:
        return 'A', 'verification tooling/test; inspect CIs and execute'
    if path.startswith('project/backend-java/'):
        return 'C', 'Java implementation candidate; semantics unknown until reviewed'
    return 'B', 'non-Java or supporting file; inspect interface impact'


def refs_on_disk(repo):
    return dict((name.removeprefix('refs/remotes/origin/'), sha) for name, sha in
                (line.split(' ', 1) for line in git(repo, 'for-each-ref', '--format=%(refname) %(objectname)', 'refs/remotes/origin').splitlines())
                if name != 'refs/remotes/origin/HEAD')


def verify_reviewed_snapshot(repo, report, selection):
    source = selection['source']
    excluded = selection['excluded_document']
    develop = report['refs'].get('develop')
    peer = report.get('peer_sha')
    if not report['fresh'] or not develop or not peer:
        raise ValueError('reviewed snapshot requires live develop and peer refs')
    if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', source) or read_ref(repo, source + '^{commit}') != source:
        raise ValueError('reviewed source must be a complete local commit SHA')
    if not is_ancestor(repo, develop, source) or not is_ancestor(repo, peer, source):
        raise ValueError('reviewed source must include current develop and peer history')
    if PurePosixPath(excluded).suffix.lower() != '.pdf':
        raise ValueError('reviewed snapshot only permits omission of the specified PDF')

    diff = git(repo, 'diff', '--name-status', '--no-ext-diff', '--no-renames', '-z', source, report['head'], binary=True)
    entry = git(repo, '--literal-pathspecs', 'ls-tree', source, '--', excluded)
    if diff != b'D\0' + excluded.encode('utf-8') + b'\0' or not entry.startswith('100644 blob '):
        raise ValueError('candidate tree must differ from the reviewed source only by deleting the specified PDF')
    return {'source': source, 'excluded_document': excluded}


def observe(repo=ROOT, *, offline=False, baseline=None, persist=False, output=None, config=None, reviewed_snapshot=None):
    repo = Path(repo).resolve()
    cfg = config or configuration(repo)
    state = state_dir(repo)
    history = Path(baseline) if baseline else state / 'observed.json'
    previous = read_json(history) if history.exists() else read_json(repo / 'harness/baseline.json')
    report = {'checked_at_kst': now(), 'fresh': False, 'head': read_ref(repo, 'HEAD'),
              'local_branch': git(repo, 'branch', '--show-current'), 'worktree': git(repo, 'status', '--porcelain').splitlines(),
              'previous_observation': previous.get('checked_at_kst'), 'warnings': []}
    default = ''
    refs = refs_on_disk(repo)
    if not offline:
        try:
            if not allowed_remote(git(repo, 'remote', 'get-url', 'origin')) and not cfg.get('fixture_remote'):
                raise ValueError('unexpected origin URL')
            remote_head = git(repo, 'ls-remote', '--symref', 'origin', 'HEAD', network=True, config=cfg)
            default = re.search(r'ref: refs/heads/([^\s]+)\s+HEAD', remote_head).group(1)
            git(repo, 'fetch', '--prune', 'origin', network=True, config=cfg)
            refs = refs_on_disk(repo)
            live = {ref.removeprefix('refs/heads/'): sha for sha, ref in
                    (line.split('\t') for line in git(repo, 'ls-remote', '--heads', 'origin', network=True, config=cfg).splitlines())}
            if live != refs or default not in refs:
                raise ValueError('remote changed during fetch; re-run before integrating')
            report['fresh'] = True
        except (OSError, ValueError, AttributeError, subprocess.TimeoutExpired) as exc:
            report['warnings'].append(str(exc))
    if not default:
        default = git(repo, 'symbolic-ref', '--short', 'refs/remotes/origin/HEAD', check=False).removeprefix('origin/') or previous.get('default_branch', 'master')
    report.update(default_branch=default, refs=refs, default_sha=refs.get(default),
                  subin_sha=refs.get('feature/subin-ai-vue'),
                  new_branches=sorted(set(refs) - set(previous.get('refs', {}))))
    report['team_vue_sha'] = refs.get('develop') or refs.get('integration/review-20261210')
    sha = report['default_sha']
    report['markdown'] = {}
    if sha:
        paths = markdown(repo, sha)
        preferred = cfg.get('peer_documents', ['PROGRESS.md', 'CHANGELOG.md'])
        for p in paths:
            blob = read_ref(repo, f'{sha}:{p}')
            commit, timestamp = git(repo, 'log', '-1', '--format=%H|%cI', sha, '--', p).split('|', 1)
            old_blob = previous.get('markdown', {}).get(p, {}).get('blob')
            report['markdown'][p] = {'blob': blob, 'commit': commit, 'updated': timestamp,
                                     'changed': blob != old_blob, 'previous_blob': old_blob}
        report['peer_documents'] = [name for name in preferred if name in paths]
        report['other_markdown_candidates'] = sorted(set(paths) - set(report['peer_documents']))
        report['removed_markdown'] = sorted(set(previous.get('markdown', {})) - set(paths))
        diff_paths = sorted(set(paths) | set(report['removed_markdown']))
        report['document_diff'] = git(repo, 'diff', '--no-ext-diff', '--unified=2', previous['default_sha'], sha, '--', *diff_paths) if diff_paths and previous.get('default_sha') and read_ref(repo, previous['default_sha'] + '^{commit}') else None
        report['document_state'] = 'FOUND' if report['peer_documents'] else 'DISCOVERY_REQUIRED'
    peer = cfg.get('peer_branch', 'auto')
    if peer == 'auto':
        branch = report['local_branch']
        if branch.startswith(('feature/subin-', 'local/work-a-')):
            peer = 'feature/haneul-backend' if 'feature/haneul-backend' in refs else 'feature/haneul-java'
        else:
            peer = 'feature/subin-ai-vue'
    report['peer_branch'] = peer
    report['peer_sha'] = refs.get(peer)
    report['last_observed_peer_sha'] = previous.get('peer_sha')
    integrated = read_json(repo / 'harness/baseline.json').get('last_integrated_peer_sha')
    develop = refs.get('develop')
    if develop:
        report['develop_progress_blob'] = read_ref(repo, f'{develop}:PROGRESS.md')
        report['develop_integrated'] = git(repo, 'merge-base', report['head'], develop, check=False) == develop
        if report['peer_sha']:
            integrated = git(repo, 'merge-base', report['head'], report['peer_sha'], check=False) or None
    report['last_integrated_peer_sha'] = integrated
    if report['peer_sha']:
        changes = changed_paths(repo, integrated, report['peer_sha'])
        report['peer_diff'] = changes
        code_changes = None if changes is None else [x for x in changes if x[-1].startswith('project/')]
        report['code_changes'] = code_changes
        report['observed_peer_diff'] = changed_paths(repo, previous.get('peer_sha'), report['peer_sha'])
        report['impacts'] = [dict(path=x[-1], status=x[0], category=code_impact(x[-1])[0], reason=code_impact(x[-1])[1]) for x in (code_changes or [])]
        report['peer_commits'] = git(repo, 'log', '--oneline', f'{integrated}..{report["peer_sha"]}') if changes is not None else None
    else:
        report['warnings'].append('configured peer branch absent; review branch candidates')
        report['peer_diff'] = report['code_changes'] = None
        report['impacts'] = []
    if report['peer_sha'] and report['code_changes'] is None:
        report['warnings'].append('integration baseline cannot be resolved')
    report['new_peer_candidates'] = [branch for branch in report['new_branches'] if branch.startswith(('feature/java-', 'feature/haneul-', 'integration/'))]
    current = read_ref(repo, 'HEAD:project/contracts/v3/CURRENT.json')
    if current:
        report['contract_blob'] = current
        report['contract'] = json.loads(git(repo, 'show', 'HEAD:project/contracts/v3/CURRENT.json'))
        report['peer_contract_blob'] = read_ref(repo, f'{report["peer_sha"]}:project/contracts/v3/CURRENT.json') if report['peer_sha'] else None
    snapshot = verify_reviewed_snapshot(repo, report, reviewed_snapshot) if reviewed_snapshot is not None else None
    report['reviewed_snapshot'] = snapshot
    ancestry_review = report['code_changes'] is None or bool(report['code_changes']) or report.get('develop_integrated') is False
    report['requires_review'] = (not report['fresh'] or bool(report['new_peer_candidates'])
                                 or report.get('document_state') != 'FOUND' or (ancestry_review and snapshot is None))
    if persist and report['fresh']:
        # Observing is never an integration approval; the integrated SHA remains pinned separately.
        write_json(state / 'observed.json', {key: report[key] for key in ('checked_at_kst', 'default_branch', 'default_sha', 'refs', 'markdown', 'peer_sha')})
    if output:
        write_json(output, report)
    return report


def since_start(before, after):
    keys = ('default_sha', 'peer_sha', 'team_vue_sha', 'subin_sha', 'peer_contract_blob')
    def reviewed_value(report, key):
        if key == 'team_vue_sha' and key not in report:
            return report.get('refs', {}).get('develop') or report.get('refs', {}).get('integration/review-20261210')
        return report.get(key)

    changed = {key: (reviewed_value(before, key), reviewed_value(after, key))
               for key in keys if reviewed_value(before, key) != reviewed_value(after, key)}
    return {'changed': changed, 'review_required': bool(changed) or not after.get('fresh')}
