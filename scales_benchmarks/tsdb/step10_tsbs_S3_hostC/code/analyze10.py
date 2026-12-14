"""TSBS-DL-1.0 analysis of one run (pilot S1 or S2): tables by class, cohort and aggregate; repetition-level inference (D12);
R4 order; comparison with B and Raw; storage; for the pilot also the comparison with the original S1, the cost per variant,
the recalculated S2/S3 durations and the R1 confirmation.

    python analyze10.py --run pilot_S1 [--pilot]      -> runs/<run>/analysis/*.csv + ANALYSIS.json
Every table carries protocol_version, machine_id, deviation_ids; metrics follow metrics10 (pre-declared policy).
Subset-relative metrics only (D2): no global regret, no global Ibest/Inear/Pareto.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
S10 = HERE.parent
sys.path.insert(0, str(HERE))
import lib10 as L  # noqa: E402
import metrics10 as MX  # noqa: E402

ALIASES = {'H1': 'H_b232019d3428', 'H2': 'H_a3de37f3ff0e', 'H3': 'H_86ec1f5bf644', 'H4': 'H_b9a08f03123b', 'H5': 'H_4829284e27af',
           'Raw': 'H_4c07db3d50ba', 'B': 'B_tsbs_series_bigint', 'H1-AA': 'H_b232019d3428_aa'}
INV = {v: k for k, v in ALIASES.items()}
RANKED = ['H1', 'H2', 'H3', 'H4', 'H5', 'Raw', 'B']
FULL_POP = {'Q10', 'Q11', 'Q12', 'Q14', 'Q15', 'Q16'}
ORIG = {s: L.TS / f'step07_performance/benchmark/tsbs/{s}-N/run1/raw_latencies.csv' for s in ('S0', 'S1')}


def rows_of(run_dir):
    with (run_dir / 'raw_records.csv').open() as f:
        out = []
        for r in csv.DictReader(f):
            if r['phase'] != 'timed':
                continue
            r['capped_s'] = float(r['capped_s']) if r['capped_s'] not in ('', None) else None
            r['elapsed_s'] = float(r['elapsed_s']); out.append(r)
    return out


def tag(d, man):
    return {'protocol_version': man['protocol_version'], 'machine_id': man['machine_id'], 'deviation_ids': man['deviation_ids'],
            'scale': man['scale'], 'deadline_s': man['deadline_s'], **d}


def wcsv(p, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def r6(x):
    return None if x is None else (round(x, 6) if isinstance(x, float) else x)


def analyse(run, pilot=False):
    run_dir = S10 / 'runs' / run; man = json.loads((run_dir / 'RUN.json').read_text()); T = float(man['deadline_s'])
    rows = rows_of(run_dir); out = run_dir / 'analysis'; res = {'run': run, 'utc': L.now()}
    cohorts = sorted({r['cohort'] for r in rows})
    # ---------------- by class
    by = defaultdict(list)
    for r in rows:
        by[(r['alias'], r['cohort'], r['query_class'])].append(r)
    cls = []
    for (a, c, q), rs in sorted(by.items()):
        m = MX.cell(rs, T)
        cls.append(tag({'cohort': c, 'query_class': q, 'template': q[1:], 'full_population': q[1:] in FULL_POP, 'variant': ALIASES[a], 'alias': a,
                        **{k: r6(v) for k, v in m.items() if k != 'counts'}, 'counts': json.dumps(m['counts'], sort_keys=True)}, man))
    wcsv(out / 'CLASS_TABLE.csv', cls)
    # ---------------- aggregate per cohort (uniform class weights) + repetition-level
    agg, perrep = [], {}
    for c in cohorts:
        for a in ALIASES:
            rs = [r for r in rows if r['cohort'] == c and r['alias'] == a]
            if not rs:
                continue
            u = MX.uniform(rs); pooled = MX.cell(rs, T); pr = MX.per_rep(rs); perrep[(c, a)] = pr
            tq = MX.t_interval([v['QCR_u'] for v in pr.values()]); tc = MX.t_interval([v['CML_u_s'] for v in pr.values()])
            agg.append(tag({'cohort': c, 'variant': ALIASES[a], 'alias': a, 'N': pooled['N'], 'QCR_u': r6(u['QCR_u']), 'TR_u': r6(u['TR_u']),
                            'ERR_u': r6(u['ERR_u']), 'CML_u_s': r6(u['CML_u_s']), 'QCR_pooled': r6(pooled['QCR']), 'TR_pooled': r6(pooled['TR']),
                            'IR_pooled': r6(pooled['IR']), 'CML_pooled_s': r6(pooled['CML_s']),
                            'p50_capped_s': r6(pooled['p50_capped_s']), 'p95_capped_s': r6(pooled['p95_capped_s']), 'p99_capped_s': r6(pooled['p99_capped_s']),
                            'p95_censored': pooled['p95_censored'], 'p99_censored': pooled['p99_censored'],
                            'CML_u_rep_mean_s': r6(tc and tc['mean']), 'CML_u_t95_lo_s': r6(tc and tc['t_lo']), 'CML_u_t95_hi_s': r6(tc and tc['t_hi']),
                            'QCR_u_rep_mean': r6(tq and tq['mean']), 'QCR_u_t95_lo': r6(tq and tq['t_lo']), 'QCR_u_t95_hi': r6(tq and tq['t_hi']),
                            'reps': len(pr)}, man))
    wcsv(out / 'AGGREGATE.csv', agg)
    # ---------------- contrasts (repetition-level paired bootstrap on CML_u), A/A floor, R4 order, subset-relative metrics
    con, orders = [], {}
    for c in cohorts:
        met = {a: {rep: v['CML_u_s'] for rep, v in perrep[(c, a)].items()} for a in ALIASES if (c, a) in perrep}
        boot = MX.rep_bootstrap(met, list(met))
        fl = MX.aa_floor(boot, 'H1', 'H1-AA')
        summ = {a: {'QCR_u': next(x['QCR_u'] for x in agg if x['cohort'] == c and x['alias'] == a),
                    'CML_u_s': next(x['CML_u_s'] for x in agg if x['cohort'] == c and x['alias'] == a)} for a in RANKED if a in met}
        order = MX.r4_order(summ); orders[c] = order
        best = order[0]
        for a, b in ([(h, 'B') for h in RANKED if h != 'B'] + [(h, 'Raw') for h in ('H1', 'H2', 'H3', 'H4', 'H5')] + [('H1', 'H1-AA')]
                     + [(h, best) for h in RANKED if h != best]):
            if a not in met or b not in met:
                continue
            rr = MX.ratio(boot, a, b)
            dq = summ.get(a, {}).get('QCR_u', None), summ.get(b, {}).get('QCR_u', None)
            con.append(tag({'cohort': c, 'a': a, 'b': b, 'role': 'vs_best_in_subset' if b == best and (a, b) != ('H1', 'H1-AA') else
                            ('aa_control' if b == 'H1-AA' else f'vs_{b}'), 'CML_ratio': r6(rr['ratio']), 'ci95_lo': r6(rr['ci_lo']),
                            'ci95_hi': r6(rr['ci_hi']), 'aa_floor_pct': r6(fl['pct']), 'verdict': MX.verdict(rr, fl['abs_ln']),
                            'QCR_diff_pp': r6(dq[0] - dq[1]) if None not in dq else None}, man))
        res.setdefault('r4_order', {})[c] = order
        res.setdefault('aa_floor_pct', {})[c] = fl['pct']
        # subset-relative "regret" (named explicitly; NOT global): CML of HBench rank-1 (H1) relative to the best of the subset
        res.setdefault('subset_relative', {})[c] = {
            'best_in_subset_R4': best, 'H1_CML_relative_to_best_in_subset': summ['H1']['CML_u_s'] / summ[best]['CML_u_s'] - 1 if summ.get(best, {}).get('CML_u_s') else None,
            'best_HBench_member_R4': next(a for a in order if a.startswith('H') and a[1:].isdigit()),
            'tie_set_with_best': sorted({best} | {x['a'] for x in con if x['cohort'] == c and x['b'] == best and x['verdict'] == 'TIE'})}
    wcsv(out / 'CONTRASTS.csv', con)
    # ---------------- storage
    ld = L.jload(S10 / f"load_{man['scale']}/LOAD.json")
    if ld:
        sto = defaultdict(lambda: {'live_bytes': 0, 'total_bytes': 0, 'tables': 0, 'max_partition_bytes': 0})
        for t in ld.get('storage_tables', []):
            a = next((x for x, v in ALIASES.items() if t['keyspace'].endswith('_' + v.lower().replace('b_tsbs_series_bigint', 'baseline'))), None)
            if a:
                s = sto[a]; s['live_bytes'] += t['space_used_live_bytes']; s['total_bytes'] += t['space_used_total_bytes']; s['tables'] += 1
                s['max_partition_bytes'] = max(s['max_partition_bytes'], t['compacted_partition_max_bytes'])
        phys = (ld.get('physical_storage') or {}).get('keyspaces', {})
        wcsv(out / 'STORAGE.csv', [tag({'variant': ALIASES[a], 'alias': a, **v, 'du_bytes_3_replicas': next((b for k, b in phys.items()
                                   if k.endswith('_' + ALIASES[a].lower().replace('b_tsbs_series_bigint', 'baseline'))), None),
                                   'writes': next((x['writes'] for k, x in ld['keyspaces'].items() if k.endswith('_' + ALIASES[a].lower().replace('b_tsbs_series_bigint', 'baseline'))), None)}, man)
                                   for a, v in sorted(sto.items())])
    # ---------------- per-rep wall time and cost per variant
    reps = man['repetitions']; walls = []
    for rep, x in reps.items():
        for att in x['attempts']:
            walls.append({'rep': int(rep), 'attempt': att['attempt'], 'status': att['status'], **att['timers_s'],
                          **{f'n_{k}': v for k, v in (att.get('status_counts') or {}).items()}})
    wcsv(out / 'WINDOWS.csv', [tag(w, man) for w in walls])
    cost = []
    for a in ALIASES:
        rs = [r for r in rows if r['alias'] == a]
        if rs:
            per_rep = defaultdict(float)
            for r in rs:
                per_rep[r['rep']] += min(r['elapsed_s'], T)
            cost.append(tag({'alias': a, 'variant': ALIASES[a], 'timed_seconds_per_rep_mean': r6(float(np.mean(list(per_rep.values())))),
                             'mean_latency_s': r6(float(np.mean([min(r['elapsed_s'], T) for r in rs])))}, man))
    wcsv(out / 'COST_PER_VARIANT.csv', cost)
    if pilot:
        res['pilot'] = pilot_extras(rows, man, out, walls)
    L.jdump(out / 'ANALYSIS.json', res)
    return res


def pilot_extras(rows, man, out, walls):
    T = float(man['deadline_s'])
    # comparison with the original S1 (Step 7 exhaustive protocol, same machine): per variant x class mean latency
    with ORIG['S1'].open() as f:
        orig = defaultdict(list)
        for r in csv.DictReader(f):
            if r['variant'] in INV:
                orig[(INV[r['variant']], r['query_id'])].append(float(r['latency_ms']) / 1000)
    pil = defaultdict(list)
    for r in rows:
        if r['status'] in ('completed_correct', 'incorrect', 'timeout'):
            pil[(r['alias'], r['query_class'])].append(r['capped_s'])
    comp = []
    for k in sorted(set(orig) & set(pil)):
        mo, mp = float(np.mean(orig[k])), float(np.mean(pil[k]))
        comp.append(tag({'alias': k[0], 'query_class': k[1], 'orig_S1_mean_s': r6(mo), 'pilot_S1_mean_s': r6(mp), 'ratio_pilot_over_orig': r6(mp / mo)}, man))
    wcsv(out / 'PILOT_VS_ORIGINAL_S1.csv', comp)
    ratios = [c['ratio_pilot_over_orig'] for c in comp]
    uni = {}
    for a in ALIASES:
        for coh in ('N', 'A'):
            o = [float(np.mean(orig[(a, q)])) for (x, q) in orig if x == a and q[0] == coh]
            p = [float(np.mean(pil[(a, q)])) for (x, q) in pil if x == a and q[0] == coh]
            if o and p:
                uni[f'{a}_{coh}'] = {'orig_uniform_s': float(np.mean(o)), 'pilot_uniform_s': float(np.mean(p)), 'ratio': float(np.mean(p)) / float(np.mean(o))}
    # R1 confirmation on the pilot: x10 (S2), x100 (S3) on every class
    r1 = {}
    for scale, fct in (('S2', 10), ('S3', 100)):
        full = sorted({q for (_, q) in pil if q[1:] in FULL_POP}); meets = 0
        for q in full:
            if all(100 * sum(1 for x in pil[(a, q)] if x * fct > 30) / len(pil[(a, q)]) > 50 for a in ALIASES if (a, q) in pil):
                meets += 1
        r1[scale] = {'full_population_classes': len(full), 'classes_TR_gt_50_all_variants_at_30s': meets, 'condition_met': meets > len(full) / 2}
    # recalculated durations: pilot per (variant, class) mean x growth (full roster x10 per scale step, Step 7 measured
    # ~10.2x; subset x1.06), capped at T; + warm-up round + restart + flush gate + drain per projected timeout + oracle check
    valid = [w for w in walls if w['status'] == 'VALID']
    fixed = float(np.mean([w.get('cold_restart', 0) + w.get('flush_gate', 0) + w.get('prepare', 0) + w.get('oracle_check', 0) for w in valid]))
    proj = {}
    for scale, k, coh, R, reps in (('S2', 1, 'NA', 6, 5), ('S3', 2, 'N', 3, 5)):
        timed = warm = n_to = 0.0
        for (a, q), xs in pil.items():
            if q[0] not in coh:
                continue
            g = (10.2 ** k) if q[1:] in FULL_POP else (1.06 ** k)
            lat = [min(x * g, T) for x in xs]; m = float(np.mean(lat))
            timed += m * R * reps; warm += m * reps; n_to += sum(1 for x in xs if x * g > T) / len(xs) * (R + 1) * reps
        drain = n_to * 2.7
        tot = timed + warm + drain + reps * fixed * (1 if scale == 'S2' else 1.5)
        proj[scale] = {'timed_h': timed / 3600, 'warmup_h': warm / 3600, 'drain_h': drain / 3600, 'fixed_h': reps * fixed / 3600,
                       'total_window_h': tot / 3600, 'projected_timeouts': n_to, 'cohorts': coh, 'rounds': R, 'deadline_s': T,
                       'note': 'projection, not a measurement (growth factors from Step 7 S0->S1 roster growth; load/oracle excluded)'}
    return {'ratio_pilot_over_orig_class_means': {'median': float(np.median(ratios)), 'min': float(min(ratios)), 'max': float(max(ratios))},
            'uniform_by_variant_cohort': uni, 'R1_on_pilot': r1, 'duration_projection': proj,
            'wall_per_valid_rep_s': float(np.mean([w.get('window', 0) + w.get('cold_restart', 0) for w in valid]))}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--run', required=True); ap.add_argument('--pilot', action='store_true')
    a = ap.parse_args()
    r = analyse(a.run, a.pilot)
    print(json.dumps(r, indent=1, default=str)[:6000])
