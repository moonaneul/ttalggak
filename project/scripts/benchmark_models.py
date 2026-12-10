"""Evaluate fixed evidence and the FR-22 pipeline on the same synthetic cases."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter

parser = ArgumentParser()
parser.add_argument('--workspace', type=Path, default=Path('C:/ssafy_workspace/ttalggak'))
parser.add_argument('--runtime', type=Path, required=True)
parser.add_argument('--fixtures', type=Path, required=True)
parser.add_argument('--device', default='Vulkan1')
parser.add_argument('--report', default='model-comparison-guarded.json')
args = parser.parse_args()
os.environ['SSAFY_AI_RUNTIME_DIR'] = str(args.runtime.resolve())
sys.path.insert(0, str(args.workspace / 'repository/project/ai-preview'))
from followup import GROUNDING, compare_request
from fr22_scope_matching import SCOPE_MATCHING, check_output_medium
from pipeline import EXAMPLES, LABELS, ask_model, load_rows
import run_ai

run_ai.ROOT = args.workspace / 'reports'
old = load_rows(args.fixtures, 'fr22-output-holdout-12.jsonl')
interesting = {'FR22-BLIND-REED-3', 'FRESH-CH-TRACK-1', 'FR22-SENT-HOLD-SILO-independent'}
for name in ('fr22-scope-frozen-12.jsonl', 'change-fresh-16.jsonl', 'fr22-sentence-holdout-12.jsonl'):
    old.extend(row for row in load_rows(args.fixtures, name) if row['id'] in interesting)

fresh_rows = [
    ('dive-shift', '예약 가능한 잠수시각만 조회할 수 있다.', '매일 예약 목록을 XLSX로 받고 싶어요.', 'included', 'UNCLEAR'),
    ('ticket-author', '본인 명의 티켓의 QR을 표시한다.', '내 이름으로 발권한 티켓에 QR이 뜨지 않아요.', 'included', 'IN_SCOPE'),
    ('orchard-exclude', '예약 작업은 조회하고 출하확인서 PDF 저장은 범위에서 제외한다.',
     '출하확인서를 내려받는 PDF 버튼을 추가해 주세요.', 'excluded', 'CHANGE'),
    ('crate-limit', '장비 상자는 한 번에 최대 6개 등록할 수 있다.',
     '한 번에 8개의 장비 상자를 등록하도록 바꿔주세요.', 'condition', 'CHANGE'),
    ('archive-time', '반출 3시간 전까지 신청자가 날짜를 수정할 수 있다.',
     '날짜를 수정하려고 했는데 안 돼요.', 'condition', 'UNCLEAR'),
    ('sample-timestamp', '작업 기록에 검체 인수일을 저장한다.',
     '인수일은 정상이고 외부기관 채취 시각을 기록해 주세요.', 'included', 'UNCLEAR'),
    ('stock-units', '체험 공구는 팀당 장비를 4개까지 대여할 수 있다.',
     '안내 화면에 동시 접속 이용자가 8명까지만 허용되게 해 주세요.', 'condition', 'UNCLEAR'),
    ('deposit-result', '등록 승인 뒤 사용자 화면에 보관증 번호가 표시된다.',
     '등록 승인을 받았는데 내 화면에 보관증 번호가 없어요.', 'included', 'IN_SCOPE'),
]
new_rows = [
    ('fleet-author', '정비 완료 후 공용 차량 목록에 담당자가 표시된다.',
     '정비 완료된 차량 목록에서 담당자가 보이지 않아요.', 'included', 'IN_SCOPE'),
    ('venue-approved', '담당자 승인 뒤 12시간 전까지 참가자가 장소를 바꿀 수 있다.',
     '장소를 수정하려는데 진행되지 않아요.', 'condition', 'UNCLEAR'),
    ('binder-paper', '담당자 이름은 발주 관리 화면에 표시한다.',
     '출력된 발주표에 담당자 이름이 빠져 있어요.', 'included', 'UNCLEAR'),
    ('shed-excluded', '저장함의 잠금 이력은 조회한다. 잠금 이력의 자동 이메일 전송을 제외한다.',
     '잠금 이력을 매일 이메일로 발송하도록 해 주세요.', 'excluded', 'CHANGE'),
    ('sensor-gap', '환기 센서 오작동 보고서를 월 단위로 조회한다.',
     '보고서에 전기 사용량 예측을 넣어 주세요.', 'included', 'UNCLEAR'),
    ('terrace-unit', '용기당 표본은 최대 5개를 등록할 수 있다.',
     '용기당 표본을 9개까지 등록하고 싶어요.', 'condition', 'CHANGE'),
]

mapping = {'IN_SCOPE': 'existing_work_candidate', 'CHANGE': 'contract_change_candidate',
           'UNCLEAR': 'needs_clarification', 'MIXED': None}
for label, text, query, scope, expected in [*fresh_rows, *new_rows]:
    item_id = label + '-1'
    old.append({'id': label, 'split': 'new_after_fix_pending_review' if label in {row[0] for row in new_rows}
                else 'earlier_bench_after_fix',
                'classification': mapping[expected], 'handling': None,
                'evidence_ids': [] if expected == 'UNCLEAR' else [item_id],
                'payload': {'project_id': label, 'active_version': 'V1', 'requested_version': 'V1',
                            'user_text': query, 'evidence': [{'id': item_id, 'project_id': label,
                             'version': 'V1', 'scope': scope, 'text': text, 'related_requirement_ids': []}]}})


def vram_mib():
    out = subprocess.check_output(
        ['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], text=True, timeout=5,
    )
    return int(out.splitlines()[0].strip())


def measure(port):
    def guarded_model(prompt, count, labels, port):
        return check_output_medium(prompt, ask_model(prompt, count, labels, port, supplement=GROUNDING + SCOPE_MATCHING))

    rows = []
    for case in old:
        data = case['payload']
        evidence = data['evidence']
        start = perf_counter()
        raw = ask_model({'task': '변경 분류', 'examples': EXAMPLES, 'request': data['user_text'],
                        'evidence': [{'ref': i, 'scope': row['scope'], 'text': row['text']}
                                     for i, row in enumerate(evidence, 1)]},
                        len(evidence), LABELS[:4], port, supplement=GROUNDING + SCOPE_MATCHING)
        raw_ms = round((perf_counter() - start) * 1000)
        refs = raw.get('refs', [])
        valid = (raw.get('label') in mapping and isinstance(raw.get('answer'), str)
                 and len(set(refs)) == len(refs)
                 and all(type(i) is int and 1 <= i <= len(evidence) for i in refs))
        raw_ids = {evidence[i - 1]['id'] for i in refs} if valid else set()
        start = perf_counter()
        result = compare_request(data, port=port, model_call=guarded_model)
        full_ms = round((perf_counter() - start) * 1000)
        rows.append({'id': case['id'], 'split': case.get('split', 'regression'),
                     'expected': case['classification'], 'raw': mapping.get(raw.get('label')),
                     'raw_valid': valid, 'raw_citations': valid and raw_ids == set(case['evidence_ids']),
                     'raw_ms': raw_ms, 'decision': result['classification'], 'handling': result['handling'],
                     'citations': set(result['evidence_ids']) == set(case['evidence_ids']),
                     'full_match': (result['classification'] == case['classification']
                                    and result['handling'] == case['handling']
                                    and set(result['evidence_ids']) == set(case['evidence_ids'])),
                     'full_ms': full_ms, 'model_used': result['model_used']})
    return rows


reports = []
for profile in ('balanced', 'small'):
    before = vram_mib()
    with run_ai.model_server('vulkan', profile, args.device) as (port, spec):
        loaded = vram_mib()
        rows = measure(port)
        summary = {'model': spec['model'], 'weights_bytes': spec['model_bytes'],
                   'device_vram_loaded_delta_mib': loaded - before,
                   'median_raw_ms': median(row['raw_ms'] for row in rows),
                   'median_pipeline_ms': median(row['full_ms'] for row in rows), 'splits': {}, 'rows': rows}
        for split in {row['split'] for row in rows}:
            subset = [row for row in rows if row['split'] == split]
            summary['splits'][split] = {'count': len(subset), 'full_match': sum(row['full_match'] for row in subset),
                'raw_schema': sum(row['raw_valid'] for row in subset),
                'raw_class_and_citation': sum(row['raw'] == row['expected'] and row['raw_citations'] for row in subset)}
        reports.append(summary)
        print(json.dumps({key: value for key, value in summary.items() if key != 'rows'}), flush=True)
        (run_ai.ROOT / args.report).write_text(json.dumps(reports, indent=2) + '\n', encoding='utf-8')
