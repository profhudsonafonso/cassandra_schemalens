"""Review item 6 - analysis of the scale blocks with the Step 07 functions (analysis07.py, unchanged; data root re-pointed).

    ../.venv/bin/python step09_scale/analysis09.py  -> step09_scale/out/{H1_COMPARISONS,REGRET,AA_FLOOR,PER_OPERATION,MIX_METRIC}.csv, SCALE_SUMMARY.json
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
sys.path.insert(0, str(MT / 'step07_analysis'))
import analysis07 as A  # noqa: E402

A.S6 = HERE
OUT = HERE / 'out'


def invalidations():
    """Invalidated attempts: first monitor sample above the GC limit and the slowest operation recorded around it."""
    out = []
    for block in ('A_SF2_H', 'A_SF4_H'):
        raw = HERE / block / 'raw'
        for ab in sorted(raw.glob('monitor_rep*_attempt*.csv.ABORT')):
            tag = ab.name[len('monitor_'):-len('.csv.ABORT')]
            mon = list(csv.DictReader((raw / f'monitor_{tag}.csv').open()))
            hit = next((r for r in mon if float(r['gc_max_ms_interval'] or 0) > 5000), None)
            recs = [json.loads(x) for x in gzip.open(raw / f'{tag}.jsonl.gz', 'rt')]
            ev = {'block': block, 'attempt': tag, 'abort_reasons': json.loads(ab.read_text())['reasons']}
            if hit:
                t = float(hit['timestamp']); near = [x for x in recs if t - 10 <= x['utc'] <= t + 90]
                slow = max(near, key=lambda x: x['ns'])
                ev.update({'gc_node': hit['node'], 'gc_pause_ms': float(hit['gc_max_ms_interval']), 'heap_used_mb': float(hit['heap_used_mb']),
                           'stalled_op': {k: slow[k] for k in ('deployment', 'op', 'params', 'phase', 'rows', 'ok')} | {'s': round(slow['ns'] / 1e9, 2)}})
                same = [x['ns'] / 1e9 for v in sorted(raw.glob('rep*_attempt*.jsonl.gz')) if not (raw / f'monitor_{v.name[:-9]}.csv.ABORT').exists()
                        for x in (json.loads(y) for y in gzip.open(v, 'rt')) if x['deployment'] == slow['deployment'] and x['op'] == slow['op']]
                ev['same_op_in_valid_attempts'] = {'n': len(same), 'max_s': round(max(same), 2) if same else None}
            out.append(ev)
    return out


def main():
    allm, allh, allr, alla, allo = [], [], [], [], []
    done = []
    for block in ('A_SF2_H', 'A_SF4_H'):
        p = HERE / block / 'STATUS.json'
        if not p.exists() or not json.loads(p.read_text())['status'].startswith('COMPLETED'):
            continue
        data = A.load_sl(block)
        m, h, r, a = A.analyse_sl(block, data); allm += m; allh += h; allr += r; alla += a; allo += A.per_op(block, data); done.append(block)
    for n, rows in (('MIX_METRIC', allm), ('H1_COMPARISONS', allh), ('REGRET', allr), ('AA_FLOOR', alla), ('PER_OPERATION', allo)):
        if rows:
            A.wcsv(OUT / f'{n}.csv', rows)
    summ = {'blocks': done, 'mozaffari_choices': list(csv.DictReader((HERE / 'MZF_CHOICES_BY_SCALE.csv').open())),
            'schemalens_choices': json.loads((HERE / 'SL_CHOICES_BY_SCALE.json').read_text())}
    summ['invalidated_attempts'] = invalidations()
    A.jdump(OUT / 'SCALE_SUMMARY.json', summ)
    for r in allh:
        if r['a_role'] == 'h1' and r['b_role'] == 'MZF':
            print(r['block'], r['mix'], r['metric'], round(r['ratio'], 3), r['verdict_H1'], r['verdict_ABE'])


if __name__ == '__main__':
    main()
