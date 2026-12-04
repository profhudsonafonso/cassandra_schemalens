"""Step 07 - Pareto membership over (read cost, write cost, storage) and the mechanisms table (arm A, SF1).

    python3 step07_analysis/pareto07.py -> out/PARETO.csv, out/MECHANISMS.csv
Axes per mix W: read = sum_{Q} f_m(Q) x mean latency(Q); write = sum_{U} f_m(U) x mean latency(U) (instance-matched, as analysis07);
storage = form (b): live bytes of the deployment's own tables, per replica (arm A sum over 3 replicas / 3). Lower is better on all axes.
"""
import csv, json
from collections import defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent; MT = HERE.parent; OUT = HERE / 'out'
MIX = {w: v['f_m_normalised'] for w, v in json.loads((MT / 'step02_workload_oracle/MIXES.json').read_text())['mixes'].items()}
MS = json.loads((MT / 'step05_mozaffari_space/MEASURED_SET.json').read_text()); SP = json.loads((MT / 'step05_mozaffari_space/MZF_SPACE.json').read_text())
per = {(r['deployment'], r['op']): r for r in csv.DictReader(open(OUT / 'PER_OPERATION.csv')) if r['block'] == 'A_SF1'}
stor = {r['deployment']: float(r['MB_per_replica_set']) / 3 for r in csv.DictReader(open(OUT / 'STORAGE_FORM_B.csv')) if r['block'] == 'A_SF1'}
deps = sorted({d for d, _ in per if not d.endswith('_AA')} & set(stor))
rows = []
for w, f in MIX.items():
    pts = {}
    for d in deps:
        if all((d, op) in per for op, x in f.items() if x > 0):
            rd = sum(x * float(per[(d, op)]['mean_ms']) for op, x in f.items() if x > 0 and op.startswith('Q'))
            wr = sum(x * float(per[(d, op)]['mean_ms']) for op, x in f.items() if x > 0 and op.startswith('U'))
            pts[d] = (rd, wr, stor[d])
    for d, p in pts.items():
        dom = [e for e, q in pts.items() if e != d and all(a <= b for a, b in zip(q, p)) and any(a < b for a, b in zip(q, p))]
        rows.append({'mix': w, 'deployment': d, 'read_ms': p[0], 'write_ms': p[1], 'storage_MB_per_replica': p[2], 'pareto': not dom,
                     'dominated_by': ';'.join(dom[:5]),
                     'role': ';'.join(r for r, x in (('h1', MS['h1'][f'SL_mix_{w}']), ('SL_unica', MS['h1']['SL_unica']), ('MZF', f"MZF_{SP['MZF'][w]}"),
                                                     ('REF', 'MZF_RRRR'), ('DEN', 'MZF_DDDD')) if x == d)})
with open(OUT / 'PARETO.csv', 'w', newline='') as fh:
    wr_ = csv.DictWriter(fh, fieldnames=list(rows[0])); wr_.writeheader(); wr_.writerows(rows)
mech = []
for d, op in (('MZF_RRRR', 'Q1'), ('MZF_DDDD', 'Q1'), ('MZFSL_5deb421c87', 'Q1'), ('MZF_DDDD', 'U2'), ('MZF_RRRR', 'U2'), ('MZFSL_5deb421c87', 'U2'),
              ('MZFSL_9da8d09b4b', 'U2'), ('MZF_DDDD', 'U1'), ('MZFSL_5deb421c87', 'U1'), ('MZF_RRRR', 'Q4'), ('MZFSL_5deb421c87', 'Q4')):
    for r in csv.DictReader(open(OUT / 'PER_OPERATION.csv')):
        if r['deployment'] == d and r['op'] == op and r['block'] in ('A_SF1', 'C6R_SF1'):
            mech.append({k: r[k] for k in ('block', 'deployment', 'op', 'mean_ms', 'p50_ms', 'p95_ms', 'rows_mean', 'n_statements_mean', 'instances')}); break
with open(OUT / 'MECHANISMS.csv', 'w', newline='') as fh:
    wr_ = csv.DictWriter(fh, fieldnames=list(mech[0])); wr_.writeheader(); wr_.writerows(mech)
for r in rows:
    if r['role']:
        print(r['mix'], r['deployment'][:16], r['role'], 'pareto', r['pareto'], round(r['read_ms'], 1), round(r['write_ms'], 2), round(r['storage_MB_per_replica'], 1))
for m in mech: print(m)
