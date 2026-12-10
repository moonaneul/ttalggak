"""Publish the verified baseline and matching slice after the user authenticates Git in macOS Keychain."""
from pathlib import Path
import subprocess,json,zipfile,hashlib,urllib.parse,os,re
R=Path(__file__).resolve().parents[2];P=R/'project';repo=P/'.tools/gitlab/ttalggak';branch='feature/java-04b-ai-matching-applications'
if not (repo/'.git').exists():raise SystemExit('Authenticate by cloning the repository first; no token is accepted by this script.')
def git(*args,check=True):
 r=subprocess.run(['git','-C',str(repo),*args],capture_output=True,text=True,env={**os.environ,'GIT_TERMINAL_PROMPT':'0'})
 if check and r.returncode:raise RuntimeError('Git command failed: '+args[0]+'; check local Git authentication or repository state')
 return r
remote=git('remote','get-url','origin').stdout.strip();u=urllib.parse.urlsplit(remote);assert u.hostname=='lab.ssafy.com' and u.path=='/melody0404/ttalggak_Final_PJT_Planning.git' and u.password is None
assert not git('status','--porcelain').stdout.strip(),'Clone has local changes; refusing to overwrite'
git('fetch','origin');default=git('symbolic-ref','refs/remotes/origin/HEAD').stdout.strip().removeprefix('refs/remotes/')
existing=git('show-ref','--verify','--quiet','refs/heads/'+branch,check=False).returncode==0
if not existing:
 tracked=git('ls-tree','-r','--name-only',default).stdout.splitlines()
 assert not any(n.startswith(('project/backend-java/','project/ai-service/','project/contracts/')) for n in tracked),'Remote now contains implementation source; compare before syncing'
git('switch',branch) if existing else git('switch','-c',branch,default)
git('config','user.name','문하늘');git('config','user.email','32748-melody0404@users.noreply.lab.ssafy.com')
base=R/'archive/Java_구현_이전본_20261207/딸깍_Java_백엔드_공고단계_20261207.zip';latest=R/'output/02_개발_최신/딸깍_Java_백엔드_최신.zip'
def sync(source,phase,message):
 with zipfile.ZipFile(source) as z:
  assert z.testzip() is None and json.loads(z.read('현재단계.json'))['phase']==phase
  manifest=json.loads(z.read('파일검증_SHA256.json'))
  for name,digest in manifest.items():
   path=Path(name);assert path.parts[0]=='project' and '..' not in path.parts and not path.is_absolute()
   assert not set(path.parts)&{'.tools','.venv','target','storage','.git'} and path.name!='.env'
   raw=z.read(name);assert hashlib.sha256(raw).hexdigest()==digest
   assert not re.search(rb'glpat-[A-Za-z0-9_-]{15,}',raw),'Credential-like value detected'
   target=repo/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);mode=(z.getinfo(name).external_attr>>16)&0o777;target.chmod(mode or 0o644)
  (repo/'개발_시작안내.txt').write_text(z.read('먼저읽기.txt').decode('utf-8'))
 (repo/'.gitignore').write_text((P/'.gitignore').read_text())
 git('add','--','project','.gitignore','개발_시작안내.txt')
 if git('diff','--cached','--quiet',check=False).returncode!=0:git('commit','-m',message)
if not existing:sync(base,'04A','feat(java): add verified backend through posting publish and search')
sync(latest,'04B','feat(matching): add AI recommendations, expiring invitations and applications')
git('push','-u','origin',branch)
sha=git('rev-parse','HEAD').stdout.strip();remote_sha=git('ls-remote','origin','refs/heads/'+branch).stdout.split()[0];assert sha==remote_sha
url='https://lab.ssafy.com/melody0404/ttalggak_Final_PJT_Planning/-/tree/'+urllib.parse.quote(branch,safe='')
report={'status':'PUSHED','branch':branch,'commit':sha,'remote_sha_verified':True,'url':url,'default_branch_modified':False}
(R/'output/02_개발_최신/GitLab_연결현황.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
