"""Install the pinned uv executable in .tools; verify the official PyPI wheel hash."""
import hashlib
import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import zipfile
ROOT = Path(__file__).resolve().parents[1]
VERSION = json.loads((ROOT / 'environment/versions.json').read_text(encoding='utf-8'))['uv']
tool = ROOT / '.tools' / ('uv.exe' if os.name == 'nt' else 'uv')
if tool.exists() and subprocess.run([str(tool),'--version'],capture_output=True,text=True).stdout.split()[1] == VERSION:
    print('Pinned uv already available.'); raise SystemExit(0)
folder = tool.parent; folder.mkdir(exist_ok=True)
curl = shutil.which('curl.exe' if os.name == 'nt' else 'curl')
if not curl: raise SystemExit('Install curl, then rerun. See environment guide.')
meta = folder / 'uv-release.json'
subprocess.run([curl,'--fail','--location','--silent','--show-error',f'https://pypi.org/pypi/uv/{VERSION}/json','-o',str(meta)],check=True)
info = json.loads(meta.read_text(encoding='utf-8')); arm = platform.machine().lower() in ['arm64','aarch64']
tag = ('win_arm64' if arm else 'win_amd64') if os.name == 'nt' else ('macosx_11_0_arm64' if arm else 'macosx_10_12_x86_64') if platform.system() == 'Darwin' else ('manylinux_2_17_aarch64' if arm else 'manylinux_2_17_x86_64')
files = [x for x in info['urls'] if tag in x['filename'] and x['filename'].endswith('.whl')]
if len(files) != 1: raise SystemExit(f'No unique official uv wheel for {tag}. Use official uv {VERSION} installer.')
release = files[0]; archive = folder / 'uv-pinned.whl'
subprocess.run([curl,'--fail','--location','--silent','--show-error',release['url'],'-o',str(archive)],check=True)
if hashlib.sha256(archive.read_bytes()).hexdigest() != release['digests']['sha256']: raise SystemExit('Download checksum mismatch')
with zipfile.ZipFile(archive) as z:
    members = [n for n in z.namelist() if n.endswith('/' + tool.name)]
    if len(members) != 1: raise SystemExit('Unexpected executable archive layout')
    tool.write_bytes(z.read(members[0])); tool.chmod(0o755)
print('Verified uv installed inside this project only.')
