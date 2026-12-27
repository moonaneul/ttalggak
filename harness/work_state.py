"""Publish one checkout's state and inspect the shared model-runner lease."""
from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys

from common import ROOT, git, read_json, write_json

sys.path.insert(0, str(ROOT / 'project/scripts'))
from model_lease import LOCK, handoff_dir, lease_policy


def now():
    return datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')


def lease_status(path):
    import msvcrt

    if not path.is_file():
        return {'status':'AVAILABLE','owner':None,'checked_at_kst':now()}
    with path.open('r+b') as file:
        try:
            msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
        except PermissionError:
            file.seek(1)
            try:
                owner=json.loads(file.read().decode('utf-8'))
            except (UnicodeError,ValueError):
                owner=None
            if not isinstance(owner,dict) or owner.get('status')!='ACTIVE':
                return {'status':'LOCKED_OWNER_TRANSITION','owner':None,'checked_at_kst':now()}
            return {'status':'LOCKED','owner':owner,'checked_at_kst':now()}
        else:
            msvcrt.locking(file.fileno(),msvcrt.LK_UNLCK,1)
            return {'status':'AVAILABLE','owner':None,'checked_at_kst':now()}


def identity(shared, checkout):
    ownership=read_json(shared/'WORK_OWNERSHIP.json')
    matches=[(role,config) for role,config in ownership['work'].items()
             if checkout.resolve() in {Path(path).resolve() for path in
                                       [config['checkout'], *config.get('additional_checkouts', [])]}]
    if len(matches)!=1:
        raise ValueError('This checkout has not been registered at the shared handoff path')
    return matches[0]


def model_status(shared):
    policy = lease_policy(shared)
    path = shared / LOCK
    if policy.get('active') is not True:
        return {'status': 'PAUSED_FOR_TRANSITION', 'lease_file': str(path), 'owner': None, 'checked_at_kst': now()}
    return {**lease_status(path), 'lease_file': str(path)}


def state(shared, checkout, task):
    role,ownership=identity(shared,checkout)
    base_record=read_json(shared/'BASELINE.json')
    baseline=task.base_sha or base_record['common_development_sha']
    if not re.fullmatch(r'[0-9a-f]{40}',baseline):
        raise ValueError('Use the complete Git SHA of the Work baseline')
    head=git(checkout,'rev-parse','HEAD')
    # Git's NUL format preserves whitespace and Unicode in changed filenames.
    tracked=git(checkout,'diff','--name-only','-z',baseline,'--').split('\0')
    untracked=git(checkout,'ls-files','--others','--exclude-standard','-z').split('\0')
    result={
        'owner':role,'task_id':task.task_id,'features':task.feature,'base_sha':baseline,'head':head,
        'allowed_scope':ownership['scope'],'changed_files':sorted({*tracked,*untracked}-{''}),
        'status':task.status,'resources':model_status(shared),'updated_at_kst':now(),
        'verified_tests':task.test,'handoff_ready':task.ready,'blockers':task.blocker,
    }
    write_json(shared/f'WORK_{role}_STATE.json',result)
    return result


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--handoff', type=Path)
    actions=parser.add_subparsers(dest='action',required=True)
    record=actions.add_parser('record',help='Update the state file belonging to this checkout')
    record.add_argument('--task-id',required=True)
    record.add_argument('--base-sha',help='Pin the task baseline if shared baseline advanced')
    record.add_argument('--feature',action='append',default=[])
    record.add_argument('--status',choices=['ACTIVE','TESTING','READY_FOR_HANDOFF','INTEGRATED','BLOCKED'],required=True)
    record.add_argument('--test',action='append',default=[])
    record.add_argument('--blocker',action='append',default=[])
    record.add_argument('--ready',action='store_true')
    actions.add_parser('resources',help='Inspect resource lease without modifying ownership')
    args=parser.parse_args()
    try:
        shared = handoff_dir(ROOT, args.handoff)
        if args.action=='record':
            result=state(shared,ROOT,args)
        else:
            role,_=identity(shared,ROOT)
            baseline=read_json(shared/'BASELINE.json')
            result={'owner_recorded_by':role,'model':model_status(shared),
                    'layout':baseline['resource_layout']}
            if role=='A':
                write_json(shared/'RESOURCE_STATUS.json',result)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (OSError,ValueError,KeyError) as error:
        print(json.dumps({'status':'BLOCKED','reason':str(error)},ensure_ascii=False))
        return 1
    return 0


if __name__=='__main__':
    raise SystemExit(main())
