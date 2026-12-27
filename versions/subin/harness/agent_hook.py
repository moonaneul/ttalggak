"""Optional lifecycle checkpoint for Codex/Claude; never stores prompts or transcripts."""
import json
import sys
from common import ROOT, now, read_json, state_dir, git, write_json


def main():
    try:
        event=json.load(sys.stdin)
        kind=event.get('hook_event_name','UNKNOWN')
        if kind not in {'SessionStart','PreCompact','PostCompact','Stop','SessionEnd'}:
            return 0
        state=state_dir(ROOT)
        state.mkdir(exist_ok=True)
        session=read_json(state/'session.json') if (state/'session.json').exists() else {}
        record={'at_kst':now(),'event':kind,'head':git(ROOT,'rev-parse','HEAD'),
                'session_status':session.get('status'),'task_head':session.get('head'),
                'features':session.get('features',[]),'next_command':session.get('next_command')}
        write_json(state/'last-lifecycle.json',record)
        print(json.dumps({'continue':True,'systemMessage':'딸깍 상태는 harness/main.py restore 및 공통 캐시에서 복원한다. 원격 최신 확인은 별도 실행.'},ensure_ascii=False))
        return 0
    except (OSError,ValueError,KeyError):
        # Failure is visible, without printing the potentially sensitive event input.
        print(json.dumps({'continue':True,'systemMessage':'딸깍 lifecycle checkpoint unavailable; restore manually.'}))
        return 0


if __name__=='__main__':raise SystemExit(main())
