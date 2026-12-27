"""Check both teammates use the same working contract files. This is not peer approval."""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1]
lock=json.loads((ROOT/'contracts/contract-lock.json').read_text(encoding='utf-8'))
bad=[]
for item in lock['files']:
 p=ROOT/item['path']
 if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:bad.append(item['path'])
if bad:
 print('Contract files differ from shared working baseline: '+', '.join(bad))
 print('Review changes together, export schemas, update shared lock/version deliberately.');sys.exit(1)
print('Shared working contract hashes match. Peer acknowledgement remains separate.')
