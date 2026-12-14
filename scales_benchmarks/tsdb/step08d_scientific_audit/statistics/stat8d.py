"""Step 8D Task E - statistical audit at the original implementation (offline, raw evidence only).

    python stat8d.py -> BOOTSTRAP_REPRODUCTION.csv, AA_NOISE_FLOOR_AUDIT.csv, STATISTICAL_UNIT_INVENTORY.csv,
                        HIERARCHICAL_SENSITIVITY.csv, stat8d_results.json
1. Reproduction: the ORIGINAL Step 7 pipeline (analyze7.run_scale -> Step 4 analyze.iot/tpcx/tsbs -> slstats.bootstrap_mix,
   noise_floor, verdict -> method_eval.evaluate) is re-executed on the raw Step 7 files with the original B=2000 and seed
   20261124. Read-only symlink views are created under step08d_scientific_audit/statistics/_views (Step 7 is not touched).
2. Inventory of statistical units (reps, rounds, instances, classes, strata, duplicates, missing cells).
3. A/A floor audit (pairs available vs used, per-pair floor, A/A point ratio).
4. RETROSPECTIVE SENSITIVITY (labelled, never replaces the historical result): a two-stage paired bootstrap that first resamples
   the 5 repetitions with replacement (shared by all variants and classes) and then observations within each drawn repetition;
   tie sets are recomputed with the same verdict rule and an A/A floor computed under the same scheme.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TS = HERE.parents[1]
S7 = TS / 'step07_performance'
_s = importlib.util.spec_from_file_location('analyze7', S7 / 'analysis/analyze7.py')
AN = importlib.util.module_from_spec(_s); _s.loader.exec_module(AN)
AN.HERE = HERE                              # views are written under step08d, never under step07
A, S, ME = AN.A, AN.S, AN.ME
SCEN = {'iot': ['S0', 'S1', 'S2', 'S3'], 'tpcx': ['S0', 'S1'], 'tsbs': ['S0', 'S1']}


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def hier_bootstrap(cube, variants, queries, B, seed):
    """Two-stage paired bootstrap: reps resampled with replacement (same draw for every variant/class), then observations."""
    rng = np.random.default_rng(seed); some = variants[0]
    reps = sorted(cube[some][queries[0]]); R = len(reps)
    rep_draw = rng.integers(0, R, size=(B, R))
    out = {v: np.zeros(B) for v in variants}
    per_q = {v: [] for v in variants}
    for q in queries:
        sizes = {rep: cube[some][q][rep].size for rep in reps}
        idx = {rep: rng.integers(0, sizes[rep], size=(B, sizes[rep])) for rep in reps}
        cols = np.arange(B)
        for v in variants:
            ssum = np.vstack([cube[v][q][rep][idx[rep]].sum(axis=1) for rep in reps])        # (R, B) per-rep resampled sums
            nn = np.array([sizes[rep] for rep in reps], dtype=float)
            tot = ssum[rep_draw.T, cols].sum(axis=0); cnt = nn[rep_draw].sum(axis=1)
            per_q[v].append(tot / cnt)
    for v in variants:
        out[v] = np.mean(np.vstack(per_q[v]), axis=0)
    return {'point': {v: S.mix_metric(cube, v, queries) for v in variants}, 'samples': out}


def inventory(b, s, raw, qkey, inst_key):
    v = sorted({r['variant'] for r in raw}); reps = sorted({int(r['rep']) for r in raw})
    cls = sorted({r[qkey] for r in raw}); cells = Counter((r['variant'], r[qkey], r['rep'], r.get('round', r.get('query_index')), r.get(inst_key, '')) for r in raw)
    per_stratum = Counter((r['variant'], r[qkey], r['rep']) for r in raw)
    return {'benchmark': b, 'scale': s, 'variants_incl_aa_and_baselines': len(v), 'repetitions': len(reps), 'classes_or_templates': len(cls),
            'rounds_per_rep': len({r.get('round', r.get('query_index')) for r in raw}), 'instances': len({r.get(inst_key, '') for r in raw}),
            'records': len(raw), 'records_per_variant': len(raw) // len(v), 'observations_per_stratum_min': min(per_stratum.values()),
            'observations_per_stratum_max': max(per_stratum.values()), 'duplicate_pairing_cells': sum(c > 1 for c in cells.values()),
            'missing_cells_vs_full_grid': len(v) * len(set((k[1], k[2], k[3], k[4]) for k in cells)) - len(cells),
            'bootstrap_resampling_unit': 'observation within (class, repetition) stratum; same index for all variants (paired)',
            'stratification': 'class/template x repetition (repetitions are strata, never resampled)',
            'pairing_key': {'iot': '(round, instance_id)', 'tpcx': 'query_index', 'tsbs': 'round'}[b],
            'class_weighting': {'iot': 'uniform over 12 classes', 'tpcx': 'single read class', 'tsbs': 'uniform over the cohort templates'}[b],
            'instance_weighting': 'implicit: proportional to executions of each instance inside its class'}


def main():
    mm = json.loads((S7 / 'analysis/METHOD_METRICS_BY_SCALE.json').read_text())
    perf7 = {(r['benchmark'], r['scale'], r['variant']): r for r in rcsv(S7 / 'analysis/PERFORMANCE_BY_SCALE.csv')}
    rep_rows, aa_rows, inv, sens, res_all = [], [], [], [], {}
    for s in AN.ORDER:
        R, avail = AN.run_scale(s)
        root = HERE / '_views' / s
        for b, tup in R.items():
            if b == 'iot':
                m = {'iot': tup[2]}
            elif b == 'tpcx':
                m = {'tpcx': tup[1]}
            else:
                m = {'tsbs_natural': tup[1]['natural'], 'tsbs_aligned': tup[1]['aligned']}
            p = tup[0]
            for key, mv in m.items():
                h = mm[key][s]
                for f in ('measured_best', 'tied_with_best', 'noise_floor_pct', 'regret', 'top1_strict', 'top1_within_noise', 'top3', 'near_best_5pct',
                          'pareto_retention', 'kendall_tau_score_vs_read', 'reduction'):
                    a, c = mv.get(f), h.get(f)
                    eq = (abs(a - c) < 1e-12) if isinstance(a, float) and isinstance(c, float) else a == c
                    rep_rows.append({'scenario': key, 'scale': s, 'quantity': f, 'reproduced': json.dumps(a), 'historical': json.dumps(c), 'equal': eq})
            col = {'iot': ('decision_metric_uniform_class_mean_ms', 'ci_lo', 'ci_hi'), 'tpcx': ('decision_metric_read_mean_ms', 'ci_lo', 'ci_hi')}
            for x in p:
                cols = [col[b]] if b in col else [('natural_mix_mean_ms', 'natural_ci_lo', 'natural_ci_hi'), ('aligned_mix_mean_ms', 'aligned_ci_lo', 'aligned_ci_hi')]
                for c3 in cols:
                    for c in c3:
                        a, hh = x.get(c), perf7[(b, s, x['variant'])].get(c)
                        if a is None or hh in (None, ''):
                            continue
                        rep_rows.append({'scenario': b, 'scale': s, 'quantity': f"{x['variant']}:{c}", 'reproduced': a, 'historical': float(hh),
                                         'equal': abs(a - float(hh)) < 1e-9 * max(1, abs(a))})
        # raw-level audits (inventory, A/A, hierarchical sensitivity)
        for b in R:
            if b == 'iot':
                run = root / 'benchmark/iot/run1'; raw = A.rcsv(run / 'raw_latencies.csv'); man = A.C.read(run / 'manifest.json')
                labels = [v['label'] for v in man['variants']]; Q = [f'Q{i}' for i in range(1, 13)]
                cube = A.cube_from(raw, 'query_id', lambda r: (int(r['round']), r['instance_id'])); pairs_all = [tuple(p) for p in man['aa_pairs']]
                pairs_used = pairs_all[:1]; cohorts = {'iot': Q}; inv.append(inventory(b, s, raw, 'query_id', 'instance_id'))
                space = {'iot': [l for l in labels if l.startswith('R3H_') and not l.endswith('_AA')]}
            elif b == 'tpcx':
                run = root / 'benchmark/tpcx/run1'; raw = A.rcsv(run / 'raw_reads.csv'); reg = A.C.read(run.parent / 'run1_HARNESS_REGISTRATION.json')
                labels = [v['label'] for v in reg['variants']]
                cube = A.cube_from([{**r, 'query_id': 'Q_READ'} for r in raw], 'query_id', lambda r: int(r['query_index']))
                pairs_all = pairs_used = [tuple(p) for p in reg['aa_pairs']]; cohorts = {'tpcx': ['Q_READ']}
                inv.append(inventory(b, s, [{**r, 'query_id': 'Q_READ'} for r in raw], 'query_id', None))
                space = {'tpcx': [l for l in labels if l.startswith('h_') and not l.lower().endswith('_aa')]}
            else:
                run = root / 'benchmark/tsbs/nested_run1'; raw = A.rcsv(run / 'raw_latencies.csv'); reg = A.C.read(run.parent / 'nested_run1_HARNESS_REGISTRATION.json')
                labels = [v['label'] for v in reg['variants']]; cube = S.index(raw)
                pairs_all = pairs_used = [tuple(p) for p in reg['aa_pairs'] if all(x in labels for x in p)]
                cohorts = {'tsbs_natural': sorted({r['query_id'] for r in raw if r['query_id'].startswith('N')}),
                           'tsbs_aligned': sorted({r['query_id'] for r in raw if r['query_id'].startswith('A')})}
                inv.append(inventory(b, s, raw, 'query_id', 'instance_id'))
                covers = [v['label'] for v in reg['variants'] if v['kind'] == 'cover']; space = {k: covers for k in cohorts}
            for key, Q in cohorts.items():
                boot = S.bootstrap_mix(cube, labels, Q, B=A.B, seed=A.SEED)
                for pr in pairs_all:
                    r_ = S.paired_ratio(boot, *pr)
                    aa_rows.append({'scenario': key, 'scale': s, 'aa_pair': '/'.join(pr), 'used_by_historical_floor': pr in pairs_used,
                                    'aa_point_ratio': r_['ratio'], 'aa_ci_lo': r_['ci_lo'], 'aa_ci_hi': r_['ci_hi'],
                                    'pair_floor_pct': (math.exp(r_['abs_ln_ci_hi']) - 1) * 100, 'pairs_available': len(pairs_all), 'pairs_used': len(pairs_used),
                                    'historical_floor_pct': mm[key][s]['noise_floor_pct'],
                                    'definition': 'floor = max over used A/A pairs of the 95% bootstrap quantile of |ln(mix_A/mix_A\')|'})
                hb = hier_bootstrap(cube, labels, Q, B=A.B, seed=A.SEED + 1)
                fl_h = max(S.paired_ratio(hb, *pr)['abs_ln_ci_hi'] for pr in pairs_used)
                sp = space[key]; best = min(sp, key=lambda i: boot['point'][i])
                tie_h = {best} | {i for i in sp if i != best and S.verdict(S.paired_ratio(hb, i, best), fl_h) == 'EMPATE'}
                tie_o = set(mm[key][s]['tied_with_best'])
                w_o = np.mean([np.subtract(*S.ci(boot['samples'][v])[::-1]) / boot['point'][v] for v in sp])
                w_h = np.mean([np.subtract(*S.ci(hb['samples'][v])[::-1]) / hb['point'][v] for v in sp])
                sens.append({'scenario': key, 'scale': s, 'label': 'RETROSPECTIVE_SENSITIVITY (not the historical result)',
                             'historical_floor_pct': mm[key][s]['noise_floor_pct'], 'hierarchical_floor_pct': (math.exp(fl_h) - 1) * 100,
                             'historical_tie_set_size': len(tie_o), 'hierarchical_tie_set_size': len(tie_h),
                             'added_to_tie_set': ';'.join(sorted(tie_h - tie_o)), 'removed_from_tie_set': ';'.join(sorted(tie_o - tie_h)),
                             'mean_relative_ci_width_historical': w_o, 'mean_relative_ci_width_hierarchical': w_h,
                             'hbench_noise_equivalent_inclusion_hierarchical': bool(tie_h & set(_hb(key))),
                             'seed': A.SEED + 1, 'B': A.B})
                res_all[f'{key} {s}'] = {'tie_hier': sorted(tie_h), 'floor_hier_pct': (math.exp(fl_h) - 1) * 100}
            print('done', s, b, flush=True)
    wcsv('BOOTSTRAP_REPRODUCTION.csv', rep_rows); wcsv('AA_NOISE_FLOOR_AUDIT.csv', aa_rows); wcsv('STATISTICAL_UNIT_INVENTORY.csv', inv)
    wcsv('HIERARCHICAL_SENSITIVITY.csv', sens); (HERE / 'stat8d_results.json').write_text(json.dumps(res_all, indent=1) + '\n')
    print('REPRODUCTION equal:', sum(r['equal'] for r in rep_rows), '/', len(rep_rows))


def _hb(key):
    sys.path.insert(0, str(TS / 'step08_final_analysis/pareto_analysis'))
    import pareto8 as P8
    h = P8.hbench()
    return h['tsbs'] if key.startswith('tsbs') else h[key]


if __name__ == '__main__':
    main()
