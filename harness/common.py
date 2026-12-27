"""Shared offline-safe utilities; never log credentials or subprocess environments."""
import hashlib
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
KST = timezone(timedelta(hours=9))
REMOTE = 'https://lab.ssafy.com/melody0404/ttalggak_Final_PJT_Planning.git'
SUBIN = 'refs/heads/feature/subin-ai-vue'


def now():
    return datetime.now(KST).isoformat(timespec='seconds')


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        output.write((json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def configuration(repo=ROOT):
    repo = Path(repo).resolve()
    cfg = read_json(repo / 'harness/config.example.json')
    local = repo / '.harness/local.json'
    if local.exists():
        cfg.update(read_json(local))
    return cfg


def state_dir(repo=ROOT):
    return Path(repo).resolve() / '.harness'


def git(repo, *arguments, network=False, check=True, binary=False, config=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never', GIT_OPTIONAL_LOCKS='0')
    options = ['-c', 'core.quotepath=false']
    if network and os.name == "nt":
        options += ['-c', 'credential.https://lab.ssafy.com.provider=gitlab',
                    '-c', 'credential.https://lab.ssafy.com.gitLabAuthModes=pat',
                    '-c', 'credential.https://lab.ssafy.com.useHttpPath=true',
                    '-c', 'credential.credentialStore=wincredman']
    if network:
        username = (config or {}).get('git_username') or os.getenv('DDALKKAK_GIT_USERNAME')
        if username:
            options += ['-c', f'credential.https://lab.ssafy.com.username={username}']
    # A push also waits for the pre-push hook to inspect the complete outgoing history.
    timeout = 360 if network and arguments[0] == 'push' else 75
    run = subprocess.run(['git', '-C', str(repo), *options, *arguments], env=env,
                         capture_output=True, timeout=timeout)
    if run.returncode and check:
        raise ValueError(f'git {arguments[0]} failed (exit {run.returncode}); raw output omitted')
    return run.stdout if binary else run.stdout.decode('utf-8', errors='replace').rstrip('\n\r')


def is_ancestor(repo, former, later):
    r = subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor', former, later],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r.returncode == 0


def allowed_remote(url):
    return url in (REMOTE, REMOTE.removesuffix('.git'))
