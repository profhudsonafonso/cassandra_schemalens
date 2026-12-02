"""Review item 6 - analysis of the scale blocks with the Step 07 functions (analysis07.py, unchanged; data root re-pointed).

    ../.venv/bin/python step09_scale/analysis09.py  -> step09_scale/out/{H1_COMPARISONS,REGRET,AA_FLOOR,PER_OPERATION,MIX_METRIC}.csv, SCALE_SUMMARY.json
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
sys.path.insert(0, str(MT / 'step07_analysis'))
import analysis07 as A  # noqa: E402

A.S6 = HERE
OUT = HERE / 'out'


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
    A.jdump(OUT / 'SCALE_SUMMARY.json', summ)
    for r in allh:
        if r['a_role'] == 'h1' and r['b_role'] == 'MZF':
            print(r['block'], r['mix'], r['metric'], round(r['ratio'], 3), r['verdict_H1'], r['verdict_ABE'])


if __name__ == '__main__':
    main()
