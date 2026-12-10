"""Eight-document cache and explicit Drive API adapter. No credentials on disk."""
import hashlib
import json
import os
import re
import secrets
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from common import digest, now, read_json, write_json

IDS = {'AGENTS.md':'1yTLyumNAby0URsE6LVVOp4xL-WaVW128', 'PROJECT.md':'1KpvdmTbzVZ0rfshCe-jLoeEzjImfx86u',
       'REQUIREMENTS.md':'1ICJWgF0NnU18a8s1zHAWxvh8vCaUMbo8', 'DESIGN.md':'1pHTsN3t_tMOAiRTY568iCN6vXIZo5Opi',
       'AI.md':'1NLOtCd3-hgCamjyA-zj0jTR7qCwDMQny', 'SECURITY.md':'1n6EBU43KZKijDnHkURhxI8g1zaB44usn',
       'PLAN.md':'1Cat6QBCfjsb2fmB7yuq2Gv4-7Rghqxr9', 'PROGRESS.md':'1ChwUQCp_GKZIcZsAk7tIeLkdJ2CmXjIR'}
FOLDER = '1W6L55Qm8L-HKS6m4v8LXHPk-FAqbb52d'
MARKER = re.compile(r'^- 갱신 표식: (DLK-\d{8}-\d{6}-KST)\s*$', re.M)
SECRET = re.compile(
    rb'-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|\b(?:sk-(?:proj-)?[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|glpat-[A-Za-z0-9_-]{16,}|AIza[A-Za-z0-9_-]{30,}|(?:AKIA|ASIA)[A-Z0-9]{16})\b|'
    rb'''(?im:^\s*(?:[a-z0-9_]*(?:password|passwd|api_key|secret|token))\s*[:=]\s*["']?[A-Za-z0-9/_+=.-]{24,}["']?\s*$)'''
)


def read_docs(folder):
    folder = Path(folder)
    docs = {}
    for name in IDS:
        file = folder / name
        if file.is_symlink() or not file.is_file():
            raise ValueError(f'missing or non-regular document: {name}')
        docs[name] = file.read_bytes()
        docs[name].decode('utf-8')
        if SECRET.search(docs[name]):
            raise ValueError(f'credential-like content in {name}; not shown')
    if not marker(docs):
        raise ValueError('missing PROGRESS marker')
    return docs


def marker(docs):
    result = MARKER.search(docs['PROGRESS.md'].decode('utf-8'))
    return result.group(1) if result else None


def verify(docs, meta):
    if set(meta) != set(IDS):
        raise ValueError('incomplete eight-file metadata')
    for name, content in docs.items():
        record = meta[name]
        if record['id'] != IDS[name] or record['md5'] != hashlib.md5(content).hexdigest():
            raise ValueError(f'identity or checksum mismatch: {name}')
        if SECRET.search(content):
            raise ValueError(f'credential-like content in {name}; not shown')
    if not marker(docs):
        raise ValueError('missing marker')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class DriveApi:
    def __init__(self, token):
        if not token:
            raise ValueError('DDALKKAK_DRIVE_ACCESS_TOKEN not set')
        self.token = token
        self.opener = build_opener(NoRedirect())

    def request(self, url, *, method='GET', data=None, etag=None):
        headers = {'Authorization': 'Bearer ' + self.token}
        if data is not None:
            headers['Content-Type'] = 'text/markdown'
        if etag:
            headers['If-Match'] = etag
        try:
            with self.opener.open(Request(url, data=data, method=method, headers=headers), timeout=25) as r:
                return r.read(1_000_001), r.headers.get('ETag')
        except (HTTPError, URLError, TimeoutError) as exc:
            raise ValueError(f'Drive request failed ({getattr(exc, "code", type(exc).__name__)})') from None

    def read_one(self, name):
        ident = IDS[name]
        url = 'https://www.googleapis.com/drive/v3/files/' + ident
        fields = '?fields=id,name,parents,md5Checksum,modifiedTime,version'
        def metadata():
            payload, etag = self.request(url + fields)
            value = json.loads(payload)
            if value.get('name') != name or FOLDER not in value.get('parents', []):
                raise ValueError(f'Drive name/parent mismatch: {name}')
            return {'id': value['id'], 'md5': value['md5Checksum'], 'modified': value['modifiedTime'],
                    'version': value.get('version'), 'etag': etag}
        before = metadata()
        body, _ = self.request(url + '?alt=media')
        after = metadata()
        if before != after:
            raise ValueError(f'Drive changed during read: {name}')
        return body, after

    def snapshot(self):
        docs, meta = {}, {}
        for name in IDS:
            docs[name], meta[name] = self.read_one(name)
        verify(docs, meta)
        return docs, meta

    def replace(self, name, data, expected):
        _, current = self.read_one(name)
        if current != expected or not expected.get('etag'):
            raise ValueError(f'cannot conditionally replace {name}: version changed or ETag unavailable')
        self.request('https://www.googleapis.com/upload/drive/v3/files/' + IDS[name] + '?uploadType=media',
                     method='PATCH', data=data, etag=expected['etag'])
        body, meta = self.read_one(name)
        if body != data or meta['id'] != IDS[name]:
            raise ValueError(f'write read-back mismatch: {name}')


def load_cache(directory):
    directory = Path(directory)
    state = read_json(directory / 'snapshot.json')
    docs = read_docs(directory / state['folder'])
    verify(docs, state['files'])
    if marker(docs) != state['marker']:
        raise ValueError('cache marker mismatch')
    return docs, state


def save_cache(directory, docs, meta, source):
    directory = Path(directory)
    verify(docs, meta)
    directory.mkdir(parents=True, exist_ok=True)
    # Lock prevents overlapping local sync processes. A snapshot becomes current only after read-back.
    with (directory / 'sync.lock').open('x'):
        pass
    try:
        folder = 'snapshots/' + marker(docs) + '-' + secrets.token_hex(5)
        target = directory / folder
        target.mkdir(parents=True, exist_ok=False)
        for name, data in docs.items():
            (target / name).write_bytes(data)
        verify(read_docs(target), meta)
        state = {'verified_at_kst': now(), 'source': source, 'marker': marker(docs), 'files': meta, 'folder': folder}
        write_json(directory / 'snapshot.json', state)
        load_cache(directory)
        return state
    finally:
        (directory / 'sync.lock').unlink(missing_ok=True)


def seed(directory, source, metadata):
    docs = read_docs(source)
    meta = read_json(metadata)
    if Path(directory, 'snapshot.json').exists():
        old, _ = load_cache(directory)
        if marker(docs) < marker(old) or (marker(docs) == marker(old) and docs != old):
            raise ValueError('refusing older cache marker')
    return save_cache(directory, docs, meta, 'verified Work Drive read-back; independent API not tested')


def classify(base, local, remote):
    return {name: ('same' if local[name] == remote[name] else 'local' if remote[name] == base[name]
                   else 'remote' if local[name] == base[name] else 'conflict') for name in IDS}


def synchronize(directory, local_folder, adapter, *, mode='check', apply=False):
    directory = Path(directory)
    base, snapshot = load_cache(directory)
    local = read_docs(local_folder) if local_folder else base
    remote, meta = adapter.snapshot()
    if marker(remote) < marker(base):
        raise ValueError('remote marker older than last verified cache')
    differences = classify(base, local, remote)
    conflicts = [name for name, result in differences.items() if result == 'conflict']
    record = {'fresh': True, 'remote_marker': marker(remote), 'cache_marker': snapshot['marker'],
              'differences': differences, 'conflicts': conflicts, 'applied': False}
    if conflicts:
        if apply:
            stamp = now().replace(':', '').replace('+', '_')
            preserved = directory / 'conflicts' / stamp
            preserved.mkdir(parents=True, exist_ok=False)
            for name in conflicts:
                (preserved / (name + '.local')).write_bytes(local[name])
                (preserved / (name + '.remote')).write_bytes(remote[name])
        return record
    if apply and mode == 'pull':
        if any(v == 'local' for v in differences.values()):
            raise ValueError('local edits exist; publish or reconcile first')
        if local_folder:
            for name, data in remote.items():
                destination = Path(local_folder) / name
                if destination.read_bytes() != local[name]:
                    raise ValueError(f'local changed during pull: {name}')
                temporary = destination.with_suffix('.md.next')
                temporary.write_bytes(data)
                os.replace(temporary, destination)
        save_cache(directory, remote, meta, 'independent Drive read')
        record['applied'] = True
    elif apply and mode == 'push':
        if not local_folder or any(v == 'remote' for v in differences.values()):
            raise ValueError('remote update exists or local folder absent; reconcile first')
        changed = [n for n, status in differences.items() if status == 'local']
        if changed and marker(local) <= marker(remote):
            raise ValueError('advance PROGRESS marker before publishing')
        if any(not meta[n].get('etag') for n in changed):
            raise ValueError('Drive did not provide conditional update tokens; no writes performed')
        # PROGRESS is the last commit marker. A retry must re-check every identity and checksum.
        for name in sorted(changed, key=lambda n: n == 'PROGRESS.md'):
            adapter.replace(name, local[name], meta[name])
        readback, final_meta = adapter.snapshot()
        if readback != local:
            raise ValueError('Drive final read-back differs')
        save_cache(directory, readback, final_meta, 'independent Drive write/read-back')
        record['applied'] = True
    return record


def offline(directory):
    _, state = load_cache(directory)
    return {'fresh': False, 'status': 'VERIFIED_CACHE_REMOTE_UNCONFIRMED',
            'marker': state['marker'], 'verified_at_kst': state['verified_at_kst'], 'source': state['source'],
            'documents': str(Path(directory) / state['folder'])}
