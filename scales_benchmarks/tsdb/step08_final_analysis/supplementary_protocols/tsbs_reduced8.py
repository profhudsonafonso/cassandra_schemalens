"""Step 8 - TSBS reduced-protocol feasibility (RETROSPECTIVE, from the Step 7 S0-N / S1-N raw traces; not a validated protocol).

    python tsbs_reduced8.py
Predeclared subset schemes (written in REDUCED_DEFINITION.json before any computation), per repetition and identical for every
variant (pairing preserved): first_k, last_k, evenly_spaced_k, and 10 random_k subsets (seed 20261129 + i), k in {3, 5, 8, 12}.
For each (scale, cohort, scheme, k): paired stratified bootstrap (Step 4 slstats, B=1000, fixed seed) -> means, 95% CI widths,
A/A noise floor, measured best, tie set, regret of HBench, near-best 5%, Kendall tau vs the full 12-round ranking, max |relative
mean deviation| vs full, instance-key coverage, and strict Pareto retention (storage/write objectives unchanged from Step 7).
"""
from __future__ import annotations

import csv
import importlib.util
import json
import math
import multiprocessing as mp
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP8 = HERE.parent
REPO = STEP8.parents[2]
S4 = REPO / 'scales_benchmarks/tsdb/step04_single_node'
S7 = REPO / 'scales_benchmarks/tsdb/step07_performance'
B, SEED, KS, NRAND = 1000, 20261124, (3, 5, 8, 12), 10


def setup():
    sys.path.insert(0, str(S4)); sys.path.insert(0, str(STEP8 / 'pareto_analysis'))
    spec = importlib.util.spec_from_file_location('a4', S4 / 'analysis/analyze.py'); A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)
    return A


def schemes():
    out = {}
    for k in KS:
        out[('first', k, 0)] = lambda rep, k=k: list(range(1, k + 1))
        out[('last', k, 0)] = lambda rep, k=k: list(range(13 - k, 13))
        out[('even', k, 0)] = lambda rep, k=k: sorted({1 + round(i * 11 / max(1, k - 1)) for i in range(k)}) if k > 1 else [1]
        for i in range(NRAND):
            out[('random', k, i)] = lambda rep, k=k, i=i: sorted(random.Random(20261129 + i * 100 + rep).sample(range(1, 13), k))
    return out


def one(args):
    scale, cohort, scheme, k, i = args
    A = setup(); import pareto8 as P8
    run = S7 / f'benchmark/tsbs/{scale}-N/run1'
    raw = list(csv.DictReader((run / 'raw_latencies.csv').open()))
    reg = json.loads((S7 / f'benchmark/tsbs/{scale}-N/run1_HARNESS_REGISTRATION.json').read_text())
    labels = [v['label'] for v in reg['variants']]
    sel = schemes()[(scheme, k, i)]
    keep = {int(r): set(sel(int(r))) for r in {x['rep'] for x in raw}}
    sub = [x for x in raw if int(x['round']) in keep[int(x['rep'])]]
    pref = 'N' if cohort == 'natural' else 'A'
    Q = sorted({x['query_id'] for x in sub if x['query_id'].startswith(pref)})
    cube = A.S.index(sub); boot = A.S.bootstrap_mix(cube, labels, Q, B=B, seed=SEED)
    aa = [tuple(p) for p in reg['aa_pairs'] if all(x in labels for x in p)]
    fl = A.S.noise_floor(boot, aa)
    sc = next(s for s in P8.scenario_data() if s['key'] == f'tsbs_{cohort}' and s['scale'] == scale)
    space = {v: {**sc['space'][v], 'read': boot['point'][v]} for v in sc['space']}
    best = min(space, key=lambda v: space[v]['read'])
    tied = {best} | {v for v in space if v != best and A.S.verdict(A.S.paired_ratio(boot, v, best), fl['noise_floor_abs_ln']) == 'EMPATE'}
    hb = sc['hbench']; front = P8.ME.measured_pareto(space)
    ci = {v: A.S.ci(boot['samples'][v]) for v in space}
    keys = {x['instance_id'] for x in sub if x['query_id'].startswith(pref)}
    return {'scale': scale, 'cohort': cohort, 'scheme': scheme, 'k': k, 'subset_id': i, 'rounds_rep1': ';'.join(map(str, sorted(keep[1]))),
            'instance_keys_covered': len(keys), 'means': {v: space[v]['read'] for v in space},
            'mean_ci_width_rel': sum((ci[v][1] - ci[v][0]) / space[v]['read'] for v in space) / len(space), 'noise_floor_pct': fl['noise_floor_pct'],
            'measured_best': best, 'tie_set_size': len(tied), 'regret': min(space[h]['read'] for h in hb) / space[best]['read'] - 1,
            'near_best_5pct': any(space[h]['read'] <= space[best]['read'] * 1.05 for h in hb), 'noise_equivalent_best_inclusion': bool(set(hb) & tied),
            'pareto_retention_strict': len(set(front) & set(hb)) / len(front)}


def tau(x, y):
    import itertools
    p = list(itertools.combinations(range(len(x)), 2)); c = sum((x[i] - x[j]) * (y[i] - y[j]) > 0 for i, j in p); d = sum((x[i] - x[j]) * (y[i] - y[j]) < 0 for i, j in p)
    return (c - d) / len(p)


def main():
    (HERE / 'REDUCED_DEFINITION.json').write_text(json.dumps({'schemes': ['first_k', 'last_k', 'evenly_spaced_k', f'{NRAND} x random_k (seed 20261129 + 100 i + rep)'],
                                                              'k': KS, 'bootstrap_B': B, 'seed': SEED, 'reference': 'full 12 rounds (k=12, first)',
                                                              'status': 'PREDECLARED; retrospective feasibility only'}, indent=2) + '\n')
    jobs = [(s, c, sch, k, i) for s in ('S0', 'S1') for c in ('natural', 'aligned') for (sch, k, i) in schemes()]
    with mp.get_context('spawn').Pool(6) as p:
        res = p.map(one, jobs, chunksize=2)
    full = {(r['scale'], r['cohort']): r for r in res if r['scheme'] == 'first' and r['k'] == 12}
    rows = []
    for r in res:
        f = full[(r['scale'], r['cohort'])]; vs = sorted(f['means'])
        rows.append({k2: v for k2, v in r.items() if k2 != 'means'} | {
            'tau_vs_full': tau([f['means'][v] for v in vs], [r['means'][v] for v in vs]),
            'max_abs_rel_mean_dev_vs_full': max(abs(r['means'][v] / f['means'][v] - 1) for v in vs),
            'best_equals_full_best': r['measured_best'] == f['measured_best'], 'full_best_in_tie_set': None})
    with (HERE / 'TSBS_REDUCED_PROTOCOL_FEASIBILITY.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summ = defaultdict(list)
    for r in rows:
        summ[(r['scale'], r['cohort'], r['k'])].append(r)
    out = []
    for (s, c, k), xs in sorted(summ.items()):
        out.append({'scale': s, 'cohort': c, 'k': k, 'subsets': len(xs), 'tau_vs_full_min': min(x['tau_vs_full'] for x in xs),
                    'tau_vs_full_median': sorted(x['tau_vs_full'] for x in xs)[len(xs) // 2], 'max_rel_mean_dev_max': max(x['max_abs_rel_mean_dev_vs_full'] for x in xs),
                    'regret_max': max(x['regret'] for x in xs), 'near_best_all': all(x['near_best_5pct'] for x in xs),
                    'noise_equiv_inclusion_all': all(x['noise_equivalent_best_inclusion'] for x in xs),
                    'noise_floor_pct_range': f"{min(x['noise_floor_pct'] for x in xs):.2f}-{max(x['noise_floor_pct'] for x in xs):.2f}",
                    'ci_width_rel_mean': sum(x['mean_ci_width_rel'] for x in xs) / len(xs),
                    'pareto_retention_range': f"{min(x['pareto_retention_strict'] for x in xs):.2f}-{max(x['pareto_retention_strict'] for x in xs):.2f}",
                    'instance_keys_min': min(x['instance_keys_covered'] for x in xs)})
    with (HERE / 'TSBS_REDUCED_PROTOCOL_SUMMARY.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    for o in out:
        print(o)


if __name__ == '__main__':
    main()
