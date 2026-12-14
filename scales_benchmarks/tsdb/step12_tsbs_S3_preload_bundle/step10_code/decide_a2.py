"""FASE A2 - offline decisions on the ORIGINAL Step 7 TSBS records (machine A, exhaustive protocol): R2, R1, retrospective deadline.

    python decide_a2.py      -> analysis_a2/{R2_ROUND_SUBSAMPLING.csv, R1_TR_PROJECTION.csv, RETRO_DEADLINE_S0_S1.csv, A2_DECISIONS.json}

R2 (rounds): on S1 (12 rounds x 5 reps, all 26 variants measured), restricted to the 8 TSBS-DL variants (7 ranked; H1-AA
only for the A/A floor), per cohort, uniform mean over the 16 templates (frozen slstats functions, paired stratified bootstrap
B = 2000, seed 0, A/A floor H1 vs H1-AA). Primary subset = the first k rounds (rounds 1..k: exactly what a k-round run
executes under the frozen schedule); sensitivity = last k, spaced, 10 seeded random subsets. Criterion: Kendall tau vs the
12-round order >= 0.8 AND identical tie set of the best, in both cohorts.
R1 (deadline): per class, S1 latencies x10 (S2) and x100 (S3) -> projected TR at T = 30 s per variant; 60 s only if TR > 50 %
for ALL 8 variants in more than half of the 12 full-population classes (Q10-Q12, Q14-Q16 x 2 cohorts).
Retrospective deadline: S0 and S1, 26 variants, T in {30, 60} s; descriptive only (censoring after the fact does not
reproduce cancellation, draining or the effect of a timeout on the next query).
"""
from __future__ import annotations

import csv
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
S10 = HERE.parent
sys.path.insert(0, str(HERE))
import lib10 as L  # noqa: E402
import metrics10 as MX  # noqa: E402

REPO = L.REPO
sys.path.insert(0, str(REPO / 'methodology/protocolo_v1'))
import slstats as S  # noqa: E402

RAW = {s: L.TS / f'step07_performance/benchmark/tsbs/{s}-N/run1/raw_latencies.csv' for s in ('S0', 'S1')}
ALIASES = {'H1': 'H_b232019d3428', 'H2': 'H_a3de37f3ff0e', 'H3': 'H_86ec1f5bf644', 'H4': 'H_b9a08f03123b', 'H5': 'H_4829284e27af',
           'Raw': 'H_4c07db3d50ba', 'B': 'B_tsbs_series_bigint', 'H1-AA': 'H_b232019d3428_aa'}
SUBSET = list(ALIASES.values()); RANKED = [v for v in SUBSET if not v.endswith('_aa')]
FULL_POP = {'Q10', 'Q11', 'Q12', 'Q14', 'Q15', 'Q16'}
OUT = S10 / 'analysis_a2'


def read(scale):
    with RAW[scale].open() as f:
        return list(csv.DictReader(f))


def wcsv(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with (OUT / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def rank_and_ties(raw, cohort, rounds_kept):
    rows = [r for r in raw if r['variant'] in SUBSET and r['query_id'][0] == cohort[0].upper() and int(r['round']) in rounds_kept]
    cube = S.index([{'query_id': r['query_id'], 'variant': r['variant'], 'rep': r['rep'], 'round': r['round'], 'latency_ms': r['latency_ms']}
                    for r in rows])
    queries = sorted({r['query_id'] for r in rows})
    boot = S.bootstrap_mix(cube, SUBSET, queries, B=2000, seed=0)
    floor = S.noise_floor(boot, [(ALIASES['H1'], ALIASES['H1-AA'])])
    order = sorted(RANKED, key=lambda v: boot['point'][v]); best = order[0]
    ties = {best} | {v for v in RANKED if v != best and S.verdict(S.paired_ratio(boot, v, best), floor['noise_floor_abs_ln']) == 'EMPATE'}
    return order, ties, floor['noise_floor_pct'], boot['point']


def r2(raw):
    out, res = [], {}
    rng = random.Random(20261204)
    for cohort in ('natural', 'aligned'):
        ref_order, ref_ties, ref_floor, ref_pt = rank_and_ties(raw, cohort, set(range(1, 13)))
        out.append({'cohort': cohort, 'k': 12, 'subset': 'all', 'rounds': '1-12', 'tau_vs_12': 1.0, 'same_tie_set': True,
                    'order': ';'.join(ALIASES_INV[v] for v in ref_order), 'tie_set': ';'.join(sorted(ALIASES_INV[v] for v in ref_ties)),
                    'aa_floor_pct': round(ref_floor, 3)})
        for k in (6, 3):
            fams = {'first_k (primary)': list(range(1, k + 1)), 'last_k': list(range(13 - k, 13)),
                    'spaced': [1 + round(i * 11 / (k - 1)) for i in range(k)]}
            for j in range(10):
                fams[f'random_{j}'] = sorted(rng.sample(range(1, 13), k))
            for name, rs in fams.items():
                order, ties, fl, _ = rank_and_ties(raw, cohort, set(rs))
                tau = MX.kendall_tau(ref_order, order)
                out.append({'cohort': cohort, 'k': k, 'subset': name, 'rounds': ','.join(map(str, rs)), 'tau_vs_12': round(tau, 4),
                            'same_tie_set': ties == ref_ties, 'order': ';'.join(ALIASES_INV[v] for v in order),
                            'tie_set': ';'.join(sorted(ALIASES_INV[v] for v in ties)), 'aa_floor_pct': round(fl, 3)})
                if name.startswith('first_k'):
                    res[(cohort, k)] = {'tau': tau, 'same_tie_set': ties == ref_ties}
    wcsv('R2_ROUND_SUBSAMPLING.csv', out)
    passed = {k: all(res[(c, k)]['tau'] >= 0.8 and res[(c, k)]['same_tie_set'] for c in ('natural', 'aligned')) for k in (6, 3)}
    sens = {}
    for k in (6, 3):
        for c in ('natural', 'aligned'):
            xs = [r for r in out if r['cohort'] == c and r['k'] == k]
            sens[f'{c}_k{k}'] = {'tau_min': min(r['tau_vs_12'] for r in xs), 'tau_median': float(np.median([r['tau_vs_12'] for r in xs])),
                                 'same_tie_set_fraction': sum(r['same_tie_set'] for r in xs) / len(xs)}
    return {'primary_first_k': {f'{c}_k{k}': v for (c, k), v in res.items()}, 'passed': passed, 'sensitivity': sens}


def r1(raw1, T=30.0):
    by = defaultdict(list)
    for r in raw1:
        if r['variant'] in SUBSET:
            by[(r['query_id'], r['variant'])].append(float(r['latency_ms']) / 1000)
    rows = []; cond = {}
    for scale, f in (('S2', 10), ('S3', 100)):
        full_classes = sorted({q for q, _ in by if q[1:] in FULL_POP})
        meets = 0
        for q in sorted({q for q, _ in by}):
            trs = {}
            for v in SUBSET:
                xs = by[(q, v)]; trs[v] = 100.0 * sum(1 for x in xs if x * f > T) / len(xs)
                rows.append({'projection': scale, 'factor': f, 'query_class': q, 'full_population': q[1:] in FULL_POP, 'variant': ALIASES_INV[v],
                             'mean_s1_s': round(float(np.mean(xs)), 4), 'projected_mean_s': round(float(np.mean(xs)) * f, 3),
                             'projected_TR_pct_at_30s': round(trs[v], 2)})
            if q in full_classes and all(x > 50 for x in trs.values()):
                meets += 1
        cond[scale] = {'full_population_classes': len(full_classes), 'classes_with_TR_gt_50_all_variants': meets,
                       'condition_met': meets > len(full_classes) / 2}
    wcsv('R1_TR_PROJECTION.csv', rows)
    return cond


def retro():
    rows = []
    for scale in ('S0', 'S1'):
        raw = read(scale)
        for T in (30.0, 60.0):
            for cohort in ('natural', 'aligned'):
                for v in sorted({r['variant'] for r in raw}):
                    rs = [{'status': 'timeout' if float(r['latency_ms']) / 1000 > T else 'completed_correct',
                           'capped_s': min(float(r['latency_ms']) / 1000, T), 'template': r['query_id'], 'rep': r['rep']}
                          for r in raw if r['variant'] == v and r['query_id'][0] == cohort[0].upper()]
                    c = MX.cell(rs, T); u = MX.uniform(rs)
                    rows.append({'protocol_version': 'STEP7-EXHAUSTIVE (retrospective censoring, descriptive)', 'machine_id': 'A', 'scale': scale,
                                 'deadline_s': T, 'cohort': cohort, 'variant': v, 'alias': ALIASES_INV.get(v, ''), 'N': c['N'],
                                 'QCR_u': round(u['QCR_u'], 3), 'TR_u': round(u['TR_u'], 3), 'CML_u_s': round(u['CML_u_s'], 6),
                                 'p95_capped_s': round(c['p95_capped_s'], 6), 'p99_capped_s': round(c['p99_capped_s'], 6),
                                 'max_observed_s': round(max(float(r['latency_ms']) for r in raw if r['variant'] == v and r['query_id'][0] == cohort[0].upper()) / 1000, 4)})
    wcsv('RETRO_DEADLINE_S0_S1.csv', rows)
    return {f"{s}_T{int(T)}": {'max_TR_u': max(r['TR_u'] for r in rows if r['scale'] == s and r['deadline_s'] == T)} for s in ('S0', 'S1') for T in (30.0, 60.0)}


ALIASES_INV = {v: k for k, v in ALIASES.items()}

if __name__ == '__main__':
    raw1 = read('S1')
    d = {'utc': L.now(), 'source': {s: {'path': str(p.relative_to(REPO)), 'sha256': L.sha(p)} for s, p in RAW.items()},
         'R2': r2(raw1), 'R1': r1(raw1), 'retrospective': retro()}
    L.jdump(OUT / 'A2_DECISIONS.json', d)
    print(json.dumps({k: d[k] for k in ('R2', 'R1', 'retrospective')}, indent=1))
