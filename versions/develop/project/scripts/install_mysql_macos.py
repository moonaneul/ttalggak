"""Install pinned native macOS MySQL into this project, then initialize a fresh local instance."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,tarfile
ROOT=Path(__file__).resolve().parents[1]
if sys.platform!='darwin' or os.uname().machine!='arm64':raise SystemExit('This installer is for macOS ARM64. Use the Windows/native guide for other systems.')
NAME='mysql-8.4.13.1-macos15-arm64.tar.gz'
SHA256='037e10356421005ad693e62dba823912861f5949facfe7aeca56626d29e01b89'
archive=ROOT/'.tools/mysql-download'/NAME
base=ROOT/'.tools/mysql-bin/mysql-8.4.13.1-macos15-arm64'
if not (base/'bin/mysqld').exists():
 archive.parent.mkdir(parents=True,exist_ok=True)
 if not archive.exists():subprocess.run(['curl','--fail','--location','--silent','--show-error','https://cdn.mysql.com/Downloads/MySQL-8.4/'+NAME,'-o',str(archive)],check=True)
 if hashlib.sha256(archive.read_bytes()).hexdigest()!=SHA256:raise SystemExit('Archive SHA256 mismatch; installation stopped.')
 base.parent.mkdir(parents=True,exist_ok=True)
 with tarfile.open(archive) as t:t.extractall(base.parent,filter='data')
raise SystemExit(subprocess.call([sys.executable,str(ROOT/'scripts/mysql_local.py'),'init']))
