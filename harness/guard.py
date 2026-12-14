"""Local pre-push gate. Server-side protection and explicit human review still apply."""
import os
import re
import sys
from pathlib import PurePosixPath
from common import ROOT, SUBIN, allowed_remote, configuration, git, is_ancestor, read_json, state_dir
from context import SECRET
from backend import observe, since_start

ZERO = re.compile(r'^0+$')
HEX = re.compile(r'^[0-9a-f]{40,64}$')
DENIED_SUFFIX = {'.gguf', '.pt', '.safetensors', '.zip', '.pdf', '.pem', '.key', '.p12', '.log', '.dump', '.sqlite', '.db'}


def scan_outgoing(repo, remote, local):
    inspected = set()
    for commit in git(repo, 'rev-list', f'{remote}..{local}').splitlines():
        paths = git(repo, 'diff-tree', '--no-commit-id', '--name-only', '-r', '-m', commit).splitlines()
        for path in paths:
            obj = git(repo, 'rev-parse', '--verify', f'{commit}:{path}', check=False)
            if not obj:
                continue  # a deletion does not upload content
            p = PurePosixPath(path)
            names = set(part.lower() for part in p.parts)
            if names & {'.harness', 'node_modules', '.venv', '.tools', 'reports', 'storage', 'local-config', 'context-history'} or p.suffix.lower() in DENIED_SUFFIX:
                raise ValueError(f'local or restricted artifact in outgoing history: {path}')
            if p.name.startswith('.env') and p.name != '.env.example' or 'credential' in p.name.lower() or 'private_key' in p.name.lower():
                raise ValueError(f'possible secret file in outgoing history: {path}')
            if obj in inspected:
                continue
            inspected.add(obj)
            size = int(git(repo, 'cat-file', '-s', obj))
            if size > 2_000_000:
                raise ValueError(f'large outgoing artifact: {path}')
            content = git(repo, 'cat-file', 'blob', obj, binary=True)
            if SECRET.search(content):
                raise ValueError(f'possible credential in outgoing history: {path}; value omitted')
    return len(inspected)


def validate(repo, remote_name, remote_url, lines):
    updates = [line.split() for line in lines if line.strip()]
    if remote_name != 'origin' or not allowed_remote(remote_url):
        raise ValueError('unapproved destination remote')
    if len(updates) != 1 or len(updates[0]) != 4:
        raise ValueError('exactly one ref update is required')
    _, source, destination, old = updates[0]
    if destination != SUBIN or any(ZERO.match(x) for x in (source, old)):
        raise ValueError('only existing SUBIN branch fast-forward updates are allowed')
    if not HEX.fullmatch(source) or not HEX.fullmatch(old) or not is_ancestor(repo, old, source):
        raise ValueError('non-fast-forward or missing commits')
    return {'destination': destination, 'before': old, 'after': source,
            'scanned_blobs': scan_outgoing(repo, old, source)}


def safe_push(repo, expected, *, apply=False):
    cfg = configuration(repo)
    if git(repo, 'status', '--porcelain'):
        raise ValueError('uncommitted work exists; review before pushing')
    head = git(repo, 'rev-parse', 'HEAD')
    if head != expected:
        raise ValueError('HEAD differs from explicitly reviewed SHA')
    url = git(repo, 'remote', 'get-url', '--push', 'origin')
    if not allowed_remote(url):
        raise ValueError('unapproved push URL')
    remote = git(repo, 'ls-remote', '--heads', 'origin', SUBIN, network=True, config=cfg).split()
    if len(remote) != 2 or remote[1] != SUBIN:
        raise ValueError('SUBIN remote ref unavailable')
    old = remote[0]
    result = validate(repo, 'origin', url, [f'HEAD {head} {SUBIN} {old}'])
    result['applied'] = False
    if apply and old != head:
        status = read_json(state_dir(repo) / 'finish.json')
        if status.get('head') != head or not status.get('ready_for_reviewed_push'):
            raise ValueError('finish-task did not approve this checked HEAD')
        from architecture import evaluate as architecture_check
        from compliance import evaluate as compliance_check
        quality=status.get('quality',{})
        if (quality.get('head')!=head or not quality.get('architecture') or not quality.get('development_compliance')
                or not architecture_check(repo)['passed'] or not compliance_check(repo)['passed']):
            raise ValueError('current architecture and development compliance must pass finish-task')
        snapshot = status.get('reviewed_snapshot')
        current_state=observe(repo,config=cfg,reviewed_snapshot=snapshot)
        if (current_state['head'] != head or current_state['worktree'] or current_state['reviewed_snapshot'] != snapshot
                or since_start(status['remote_basis'],current_state)['review_required'] or current_state['requires_review']):
            raise ValueError('remote basis changed or cannot be verified since finish-task')
        git(repo, 'push', 'origin', f'{head}:{SUBIN}', network=True, config=cfg)
        current = git(repo, 'ls-remote', '--heads', 'origin', SUBIN, network=True, config=cfg).split()
        if len(current) != 2 or current[0] != head:
            raise ValueError('remote post-push SHA mismatch')
        result['applied'] = True
    return result


if __name__ == '__main__':
    try:
        report = validate(ROOT, sys.argv[1], sys.argv[2], sys.stdin.readlines())
        print('딸깍 pre-push: checked one SUBIN ref and', report['scanned_blobs'], 'blobs')
    except (ValueError, IndexError, OSError) as exc:
        print(f'딸깍 pre-push rejected: {exc}', file=sys.stderr)
        raise SystemExit(1)
