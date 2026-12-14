"""Plumbing smoke test of run12 (not a measurement; never analysed): one window with 2 query classes (natural Q01 and aligned
Q01), 1 round, 1 repetition, all 20 Step 12 variants, deadline 60 s. Checks keyspace mapping, sessions, prepare, raw columns
(protocol_version TSBS-DL-1.1, deviation_ids, source_campaign = step12), D8 post-window check. Output: smoke/ (kept, labelled SMOKE).

    python smoke12.py
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run12 as RW  # noqa: E402

S12 = RW.S12
SM = S12 / 'smoke'


def main():
    RW.configure()
    if SM.exists():
        raise SystemExit('smoke/ exists')
    orc = SM / 'oracle_S2'; orc.mkdir(parents=True)
    src = S12 / 'oracle_S2'
    inst = json.loads((src / 'BOUND_INSTANCES.json').read_text())
    keep = [i for i in inst if i['query_id'] == sorted({x['query_id'] for x in inst})[0]]
    (orc / 'BOUND_INSTANCES.json').write_text(json.dumps(keep))
    for f in ('EXPECTED.json.gz', 'META.json.gz'):
        os.symlink(src / f, orc / f)
    RW.R.S10 = SM
    a = argparse.Namespace(scale='S2', tag=RW.TAG_NEW, rounds=1, deadline=60.0, reps=1, cohorts='natural,aligned', run='SMOKE', freeze=None)
    RW.R.measure(a)
    rows = list(csv.DictReader(open(SM / 'runs/SMOKE/raw_records.csv')))
    res = {'rows': len(rows), 'variants': len({r['variant'] for r in rows}), 'protocol_version': sorted({r['protocol_version'] for r in rows}),
           'deviation_ids': sorted({r['deviation_ids'] for r in rows}), 'source_campaign': sorted({r['source_campaign'] for r in rows}),
           'statuses': sorted({r['status'] for r in rows}), 'classes': sorted({r['query_class'] for r in rows}), 'label': 'SMOKE (plumbing only, never analysed)'}
    RW.L.jdump(SM / 'SMOKE_RESULT.json', res); print(json.dumps(res, indent=1))
    ok = res['variants'] == 20 and res['protocol_version'] == ['TSBS-DL-1.1'] and res['source_campaign'] == ['step12'] and 'incorrect' not in res['statuses']
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
