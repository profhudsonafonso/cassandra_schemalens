"""Step 12-E (D): analysis of the TSBS S1 pilot on D with the frozen analyze10 (output -> runs/pilot_S1_D/analysis) and the
machine ratios D/C and D/A of CML_u per variant x cohort; r_C/D = geometric mean of the CML ratios C/D (freeze 1.2, S2_S3_growth)."""
import csv, json, math, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; S12 = HERE.parent; TS = S12.parent
sys.path.insert(0, str(TS / 'step10_tsbs_deadline' / 'code'))
import os; os.environ.setdefault('SL_MACHINE_ID', 'D')
import analyze10 as A
A.S10 = S12
res = A.analyse('pilot_S1_D', pilot=True)
def agg(p):
    return {(r['cohort'], r['alias']): float(r['CML_u_s']) for r in csv.DictReader(open(p))}
D = agg(S12 / 'runs/pilot_S1_D/analysis/AGGREGATE.csv')
C = agg(TS / 'step10_tsbs_S3_hostC/runs/pilot_S1_C/analysis/AGGREGATE.csv')
Am = agg(TS / 'step10_tsbs_deadline/runs/pilot_S1/analysis/AGGREGATE.csv')
rows = []
for k in sorted(D):
    rows.append({'cohort': k[0], 'alias': k[1], 'CML_D_s': D[k], 'CML_C_s': C.get(k), 'CML_A_s': Am.get(k),
                 'ratio_D_over_C': D[k] / C[k] if k in C else None, 'ratio_D_over_A': D[k] / Am[k] if k in Am else None})
A.wcsv(S12 / 'runs/pilot_S1_D/analysis/MACHINE_RATIOS.csv', rows)
def gm(xs): xs = [x for x in xs if x]; return math.exp(sum(map(math.log, xs)) / len(xs))
out = {'protocol_version': 'TSBS-DL-1.2', 'machine_id': 'D',
       'r_D_over_C_geomean': gm([r['ratio_D_over_C'] for r in rows]), 'r_D_over_A_geomean': gm([r['ratio_D_over_A'] for r in rows])}
out['r_C_over_D'] = 1 / out['r_D_over_C_geomean']
for c in sorted({r['cohort'] for r in rows}):
    out[f'r_D_over_C_{c}'] = gm([r['ratio_D_over_C'] for r in rows if r['cohort'] == c])
    out[f'r_D_over_A_{c}'] = gm([r['ratio_D_over_A'] for r in rows if r['cohort'] == c])
order = lambda M, c: [a for a in A.RANKED if (c, a) in M]
import metrics10 as MX
for c in sorted({r['cohort'] for r in rows}):
    od = sorted(order(D, c), key=lambda a: D[(c, a)]); oc = sorted(order(C, c), key=lambda a: C[(c, a)]); oa = sorted(order(Am, c), key=lambda a: Am[(c, a)])
    out[f'order_{c}'] = {'D': od, 'C': oc, 'A': oa, 'tau_D_C': MX.kendall_tau(od, oc), 'tau_D_A': MX.kendall_tau(od, oa)}
(S12 / 'runs/pilot_S1_D/analysis/MACHINE_RATIOS.json').write_text(json.dumps(out, indent=1, default=str))
print(json.dumps(out, indent=1, default=str))
for r in rows: print(r)
