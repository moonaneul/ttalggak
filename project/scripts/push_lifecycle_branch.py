"""Publish the verified recruitment lifecycle slice on its own branch; use the user's existing Git authentication."""
from pathlib import Path
import subprocess,json,zipfile,hashlib,urllib.parse,os,re
R=Path(__file__).resolve().parents[2];repo=R/'project/.tools/gitlab/ttalggak';branch='feature/java-11-recruitment-lifecycle';base='origin/feature/java-10-backend-integration';expected='7d9b936249164f22a5a852bf8e169375686e4c02'
assert (repo/'.git').exists(),'Authenticated clone required'
def git(*args,check=True):
 r=subprocess.run(['git','-C',str(repo),*args],capture_output=True,text=True,env={**os.environ,'GIT_TERMINAL_PROMPT':'0'})
 if check and r.returncode:raise RuntimeError('Git operation failed: '+args[0]+'; check authentication or branch state')
 return r
u=urllib.parse.urlsplit(git('remote','get-url','origin').stdout.strip());assert u.hostname=='lab.ssafy.com' and u.path=='/melody0404/ttalggak_Final_PJT_Planning.git' and u.password is None
assert not git('status','--porcelain').stdout.strip(),'Clone has changes; refusing to overwrite'
git('fetch','origin');assert git('rev-parse',base).stdout.strip()==expected,'Base changed: review before syncing'
def tree(ref):
 raw=subprocess.check_output(['git','-C',str(repo),'ls-tree','-z',ref]);return dict(x.split(b'\t',1)[::-1] for x in raw.split(b'\0') if x)
original=tree('origin/master');master=git('rev-parse','origin/master').stdout.strip()
existing=git('show-ref','--verify','--quiet','refs/heads/'+branch,check=False).returncode==0
if existing:
 git('switch',branch);assert git('merge-base','HEAD',base).stdout.strip()==expected
else:
 assert git('show-ref','--verify','--quiet','refs/remotes/origin/'+branch,check=False).returncode!=0,'Remote feature exists; inspect before creating'
 git('switch','-c',branch,base)
source=R/'output/02_개발_최신/딸깍_Java_백엔드_최신.zip'
with zipfile.ZipFile(source) as z:
 assert z.testzip() is None and json.loads(z.read('현재단계.json'))['phase']=='11'
 manifest=json.loads(z.read('파일검증_SHA256.json'))
 for name,digest in manifest.items():
  path=Path(name);assert path.parts[0]=='project' and '..' not in path.parts and not path.is_absolute()
  assert not set(path.parts)&{'.tools','.venv','target','storage','.git','__pycache__'} and path.name!='.env'
  raw=z.read(name);assert hashlib.sha256(raw).hexdigest()==digest
  assert not re.search(rb'glpat-[A-Za-z0-9_-]{15,}',raw),'Credential-like value detected'
  target=repo/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);mode=(z.getinfo(name).external_attr>>16)&0o777;target.chmod(mode or 0o644)
 (repo/'개발_시작안내.txt').write_bytes(z.read('먼저읽기.txt'))
git('add','--','project','개발_시작안내.txt')
changed=git('diff','--cached','--name-only','-z').stdout.split('\0')
assert all(not n or n.startswith('project/') or n=='개발_시작안내.txt' for n in changed)
if git('diff','--cached','--quiet',check=False).returncode!=0:git('commit','-m','feat(recruitment): version posting changes and application reconfirmation with AI invalidation')
current=tree('HEAD');assert all(current.get(n)==v for n,v in original.items()),'Original planning root files changed'
for name,digest in manifest.items():assert hashlib.sha256((repo/name).read_bytes()).hexdigest()==digest
assert not git('status','--porcelain').stdout.strip(),'Clone contains uncommitted changes'
git('push','-u','origin',branch)
sha=git('rev-parse','HEAD').stdout.strip();remote=git('ls-remote','origin','refs/heads/'+branch).stdout.split()[0];assert sha==remote
assert git('ls-remote','origin','refs/heads/master').stdout.split()[0]==master,'Default branch changed independently; inspect status'
url='https://lab.ssafy.com/melody0404/ttalggak_Final_PJT_Planning/-/tree/'+urllib.parse.quote(branch,safe='')
report={'status':'PUSHED','branch':branch,'base_branch':base.removeprefix('origin/'),'commit':sha,'remote_sha_verified':True,'url':url,'default_branch_modified':False,'original_planning_files_preserved':len(original),'source_manifest_files_verified':len(manifest),'clone_clean':True}
(R/'output/02_개발_최신/GitLab_연결현황.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
