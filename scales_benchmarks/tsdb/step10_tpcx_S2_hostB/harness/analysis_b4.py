"""B4: analysis of TPCx S0-S2 on machine B (TPCX-DL-1.0). Reads only runs/ and the capsule (read-only); writes analysis/.

    python -B harness/analysis_b4.py

Metrics: QCR, TR, error/incorrect/infra rates, CML (mean of min(t,T) over completed_correct+timeout), capped p50/p95/p99
(nearest rank), ingestion ev/s, storage, maintenance telemetry (D4), latency vs TS3 partition size, sensitivity with/without
compaction windows, subset-relative metrics (ratio to the best of the 4 ranked candidates and to the baseline; no global regret),
repetition-level inference (D12): per-rep paired ln(CML_v/CML_baseline), t interval (df = reps-1) and exact sign-flip test.
No latency is estimated or imputed (R6).
"""
from __future__ import annotations

import csv
import gzip
import itertools
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STEP = HERE.parent
sys.path.insert(0, str(HERE / 'tpcx_dl'))
import calibrate_r5 as CR  # noqa: E402  (frozen code: kendall_tau_b, floor_b, rank_r4, tie_set)
import dl_core as D  # noqa: E402

OUT = STEP / 'analysis'
CAPSULE = STEP.parents[3] / 'inbox/capsule/schemalens_env_capsule/results_step07'
SCALES = ['S0', 'S1', 'S2']
CAND, AA, T_MS = CR.CAND, CR.AA, CR.T_MS
VARS = CAND + [a for _, a in AA]
BASE = 'b_tpcx_logical_raw'
T975 = {2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}
SHORT = {'h_119222012d4e': 'H1', 'h_3f1449e05468': 'H2', 'h_bdd6bbdce69f': 'h_bdd', 'b_tpcx_logical_raw': 'baseline',
         'h_119222012d4e_aa': 'H1-AA', 'b_tpcx_logical_raw_aa': 'baseline-AA'}


def wcsv(name, rows):
    if not rows:
        return
    rows = [{'protocol_version': D.PROTOCOL_VERSION, 'machine_id': 'B', 'deviation_ids': D.DEVIATION_IDS, **r} for r in rows]
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / name, 'w', newline='') as f:
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(rows)


def tci(x):
    x = np.asarray(x, float); n = x.size
    if n < 2:
        return float(x.mean()), None, None
    m, s = x.mean(), x.std(ddof=1); h = T975[n - 1] * s / math.sqrt(n)
    return float(m), float(m - h), float(m + h)


def signflip_p(d):
    d = np.asarray(d, float); obs = abs(d.mean()); n = d.size; c = 0
    for signs in itertools.product((1, -1), repeat=n):
        c += abs((d * np.array(signs)).mean()) >= obs - 1e-15
    return c / 2 ** n


def load(scale):
    rd = STEP / 'runs' / f'{scale}_campaign'
    rows = list(csv.DictReader(open(rd / 'RAW_RECORDS_tpcx_dl.csv')))
    st = json.loads((rd / 'CAMPAIGN_STATE.json').read_text())
    runs = {(int(r['rep']), r['variant']): r for r in st['runs'].values() if r.get('status') == 'DONE' and r['window_guard']['passed']}
    return rows, st, runs


def run_cml(rows):
    by = defaultdict(list)
    for r in rows:
        by[(int(r['rep']), r['variant'])].append(r)
    return {k: D.capped_metrics(v, T_MS) for k, v in by.items()}, by


def main():
    OUT.mkdir(exist_ok=True)
    summary, runlevel, infer, subset, part, sens, telem, floor_rows, order_rows = [], [], [], [], [], [], [], [], []
    rankings = {}
    for sc in SCALES:
        rows, st, runs = load(sc)
        reps = sorted({int(r['rep']) for r in rows})
        pooled, byv = CR.per_variant_b(rows)
        rm, byrun = run_cml(rows)
        statuses = defaultdict(lambda: defaultdict(int))
        for r in rows:
            statuses[r['variant']][r['status']] += 1
        # --- run level
        for (rep, v), m in sorted(rm.items()):
            r = runs[(rep, v)]; g = r['window_guard']; pn = list(g['per_node'].values())
            rr = byrun[(rep, v)]
            runlevel.append({'scale': sc, 'rep': rep, 'order_position': r['pos'], 'variant': v, 'QCR_pct': m['QCR_pct'], 'TR_pct': m['TR_pct'],
                             'CML_ms': m['CML_ms'], 'p50_capped_ms': m['p50_capped_ms'], 'p95_capped_ms': m['p95_capped_ms'], 'p99_capped_ms': m['p99_capped_ms'],
                             'events_per_second': r['events_per_second'], 'window_s': g['window_seconds'],
                             'storage_live_bytes': r['storage_live_bytes'],
                             'compactions_measured_ks': g['maintenance']['compactions_measured_ks'], 'flushes_measured_ks': g['maintenance']['flushes_measured_ks'],
                             'compaction_active_in_window': g['maintenance']['compaction_active_in_window'],
                             'compaction_bytes_in': sum(p['compaction_bytes_in'] for p in pn), 'flush_bytes': sum(p['flush_bytes'] for p in pn),
                             'pending_compactions_max': max(p['pending_compactions_max'] for p in pn), 'cpu_seconds': sum(p['cpu_seconds'] for p in pn),
                             'memory_peak_bytes_max': max(p['memory_peak_bytes'] for p in pn), 'io_write_bytes': sum(p['io_write_bytes'] for p in pn),
                             'gc_pauses_n': sum(p['gc_pauses_n'] for p in pn), 'gc_pause_max_ms': max(p['gc_pause_max_ms'] for p in pn),
                             'swap_current_max': max(p['swap_current'] for p in pn), 'mean_cql_requests': float(np.mean([int(x['cql_requests']) for x in rr])),
                             'mean_pages': float(np.mean([int(x['pages']) for x in rr])), 'mean_result_rows': float(np.mean([int(x['result_rows']) for x in rr])),
                             'audit': r['audit']['status'], 'restore_hash_identical': r['restore_hash_identical']})
        rl = [x for x in runlevel if x['scale'] == sc]
        # --- pooled summary
        for v in VARS:
            m = pooled[v]; xs = [x for x in rl if x['variant'] == v]
            cm, lo, hi = tci([x['CML_ms'] for x in xs])
            tabs = runs[(reps[0], v)]['storage_tables']
            summary.append({'scale': sc, 'variant': v, 'label': SHORT[v], 'reads': m['N'], **{f'n_{k}': statuses[v][k] for k in D.STATUSES},
                            'QCR_pct': m['QCR_pct'], 'TR_pct': m['TR_pct'], 'error_pct': m['error_pct'], 'incorrect_pct': m['incorrect_pct'],
                            'CML_ms': m['CML_ms'], 'CML_rep_mean_ms': cm, 'CML_rep_ci95_lo': lo, 'CML_rep_ci95_hi': hi,
                            'CML_rep_cv_pct': float(np.std([x['CML_ms'] for x in xs], ddof=1) / cm * 100),
                            'p50_capped_ms': m['p50_capped_ms'], 'p95_capped_ms': m['p95_capped_ms'], 'p99_capped_ms': m['p99_capped_ms'],
                            'p99_censored': m['p99_censored'],
                            'ingest_ev_s_mean': float(np.mean([x['events_per_second'] for x in xs])), 'ingest_ev_s_sd': float(np.std([x['events_per_second'] for x in xs], ddof=1)),
                            'storage_live_MB_mean': float(np.mean([x['storage_live_bytes'] for x in xs]) / 1e6),
                            'tables': ';'.join(sorted(tabs)), 'partition_max_bytes': max(t['compacted_partition_max_bytes'] for t in tabs.values()),
                            'mean_cql_requests': float(np.mean([x['mean_cql_requests'] for x in xs])), 'mean_pages': float(np.mean([x['mean_pages'] for x in xs]))})
            # TS3 / logical partition pressure
            for t, s in tabs.items():
                part.append({'scale': sc, 'variant': v, 'table': t, 'partitions': s['number_of_partitions'], 'partition_mean_bytes': s['compacted_partition_mean_bytes'],
                             'partition_max_bytes': s['compacted_partition_max_bytes'], 'reads_ts3_partitions': t in ('ts3_sensor_3600s', 'b_tpcx_logical_raw'),
                             'CML_ms': m['CML_ms'], 'p99_capped_ms': m['p99_capped_ms'], 'mean_pages': float(np.mean([x['mean_pages'] for x in xs]))})
        # --- R4 ranking, floor, tie set
        order, score = CR.rank_r4(pooled)
        fl, flper = CR.floor_b(byv)
        cml = {v: pooled[v]['CML_ms'] for v in CAND}
        rankings[sc] = {'ranking_R4': order, 'floor_B_pct': fl, 'floor_pairs_pct': flper, 'tie_set': CR.tie_set(cml, fl, order),
                        'all_QCR_100': all(pooled[v]['QCR_pct'] == 100.0 for v in VARS)}
        floor_rows.append({'scale': sc, 'floor_B_pct': fl, **{f'floor_{k}': x for k, x in flper.items()}})
        # --- subset-relative + rep-level inference vs baseline and vs best
        best = order[0]
        for v in CAND:
            d = [math.log(rm[(k, v)]['CML_ms'] / rm[(k, BASE)]['CML_ms']) for k in reps]
            db = [math.log(rm[(k, v)]['CML_ms'] / rm[(k, best)]['CML_ms']) for k in reps]
            per_rep_best = [min(rm[(k, c)]['CML_ms'] for c in CAND) for k in reps]
            m, lo, hi = tci(d)
            subset.append({'scale': sc, 'variant': v, 'label': SHORT[v], 'R4_position': order.index(v) + 1, 'in_tie_set': v in rankings[sc]['tie_set'],
                           'CML_over_subset_best': cml[v] / cml[best], 'CML_over_baseline': cml[v] / cml[BASE],
                           'per_rep_ratio_to_rep_best_geomean': float(math.exp(np.mean([math.log(rm[(k, v)]['CML_ms'] / b) for k, b in zip(reps, per_rep_best)]))),
                           'times_best_in_rep': sum(rm[(k, v)]['CML_ms'] == b for k, b in zip(reps, per_rep_best)),
                           'p99_over_subset_best_p99': pooled[v]['p99_capped_ms'] / min(pooled[c]['p99_capped_ms'] for c in CAND)})
            if v != BASE:
                infer.append({'scale': sc, 'comparison': f'{SHORT[v]} vs baseline', 'reps': len(reps), 'mean_ratio': math.exp(m),
                              'ci95_ratio_lo': math.exp(lo), 'ci95_ratio_hi': math.exp(hi), 'reps_v_faster': sum(x < 0 for x in d),
                              'signflip_p_exact': signflip_p(d), 'exceeds_AA_floor': abs(math.exp(m) - 1) * 100 > fl})
            if v != best:
                mb, lob, hib = tci(db)
                infer.append({'scale': sc, 'comparison': f'{SHORT[v]} vs R4-best ({SHORT[best]})', 'reps': len(reps), 'mean_ratio': math.exp(mb),
                              'ci95_ratio_lo': math.exp(lob), 'ci95_ratio_hi': math.exp(hib), 'reps_v_faster': sum(x < 0 for x in db),
                              'signflip_p_exact': signflip_p(db), 'exceeds_AA_floor': abs(math.exp(mb) - 1) * 100 > fl})
        for base_v, aa_v in AA:
            d = [math.log(rm[(k, aa_v)]['CML_ms'] / rm[(k, base_v)]['CML_ms']) for k in reps]
            m, lo, hi = tci(d)
            infer.append({'scale': sc, 'comparison': f'{SHORT[aa_v]} vs {SHORT[base_v]} (A/A, same design)', 'reps': len(reps), 'mean_ratio': math.exp(m),
                          'ci95_ratio_lo': math.exp(lo), 'ci95_ratio_hi': math.exp(hi), 'reps_v_faster': sum(x < 0 for x in d),
                          'signflip_p_exact': signflip_p(d), 'exceeds_AA_floor': None})
        # --- sensitivity: windows with vs without compaction of the measured keyspace
        comp = {k: runs[k]['window_guard']['maintenance']['compactions_measured_ks'] > 0 for k in runs}
        n_comp = sum(comp.values())
        def ranking_from(mask):
            sel = [r for r in rows if mask((int(r['rep']), r['variant']))]
            if not sel:
                return None, None
            mm, _ = CR.per_variant_b(sel)
            if not all(v in mm for v in CAND):
                return None, {v: mm[v]['CML_ms'] for v in mm}
            return CR.rank_r4(mm)[0], {v: mm[v]['CML_ms'] for v in mm}
        o_no, c_no = ranking_from(lambda k: not comp[k])
        sens.append({'scale': sc, 'runs': len(comp), 'runs_with_compaction': n_comp,
                     'runs_with_compaction_by_variant': json.dumps({SHORT[v]: sum(comp[k] for k in comp if k[1] == v) for v in VARS}),
                     'ranking_all_windows': ' > '.join(SHORT[v] for v in order),
                     'ranking_windows_without_compaction': ' > '.join(SHORT[v] for v in o_no) if o_no else 'not identifiable (some candidate has no compaction-free window)',
                     'tau_without_vs_all': CR.kendall_tau_b({v: order.index(v) for v in CAND}, {v: o_no.index(v) for v in CAND}) if o_no else None,
                     'CML_without_compaction': json.dumps({SHORT[v]: round(x, 3) for v, x in (c_no or {}).items()})})
        for v in VARS:
            a = [x['CML_ms'] for x in rl if x['variant'] == v and x['compactions_measured_ks'] > 0]
            b = [x['CML_ms'] for x in rl if x['variant'] == v and x['compactions_measured_ks'] == 0]
            telem.append({'scale': sc, 'variant': v, 'label': SHORT[v], 'runs_with_compaction': len(a), 'runs_without': len(b),
                          'CML_mean_with_compaction': float(np.mean(a)) if a else None, 'CML_mean_without': float(np.mean(b)) if b else None,
                          **{k: float(np.mean([x[k] for x in rl if x['variant'] == v])) for k in
                             ('compactions_measured_ks', 'flushes_measured_ks', 'compaction_bytes_in', 'flush_bytes', 'pending_compactions_max', 'cpu_seconds',
                              'memory_peak_bytes_max', 'io_write_bytes', 'gc_pauses_n', 'gc_pause_max_ms', 'swap_current_max', 'window_s')}})
        # --- A/A floor diagnosis: run-level offsets and order position
        for v in VARS:
            mv = np.mean([rm[(k, v)]['CML_ms'] for k in reps])
            for k in reps:
                order_rows.append({'scale': sc, 'variant': v, 'rep': k, 'order_position': runs[(k, v)]['pos'],
                                   'ln_CML_over_variant_mean': math.log(rm[(k, v)]['CML_ms'] / mv)})
    # order position effect
    pos_eff = []
    for sc in SCALES:
        for p in range(1, 7):
            x = [r['ln_CML_over_variant_mean'] for r in order_rows if r['scale'] == sc and r['order_position'] == p]
            m, lo, hi = tci(x)
            pos_eff.append({'scale': sc, 'order_position': p, 'n_runs': len(x), 'mean_ratio_to_variant_mean': math.exp(m),
                            'ci95_lo': math.exp(lo), 'ci95_hi': math.exp(hi)})
    # machine A run-level variability for comparison (descriptive, S0/S1)
    a_cv = []
    for sc in ('S0', 'S1'):
        rows = list(csv.DictReader(gzip.open(CAPSULE / f'analysis/RAW_RECORDS_tpcx_{sc}.csv.gz', 'rt')))
        by = defaultdict(list)
        for r in rows:
            if r['deployment_id'] in VARS:
                by[(r['deployment_id'], r['repetition'])].append(float(r['elapsed_ms']))
        for v in VARS:
            means = [np.mean(by[k]) for k in sorted(by) if k[0] == v]
            if len(means) > 1:
                b_cv = next(s['CML_rep_cv_pct'] for s in summary if s['scale'] == sc and s['variant'] == v)
                a_cv.append({'scale': sc, 'variant': v, 'label': SHORT[v], 'A_reps': len(means), 'A_run_mean_cv_pct': float(np.std(means, ddof=1) / np.mean(means) * 100),
                             'B_run_CML_cv_pct': b_cv})
    # latency vs partition size: log-log slope per variant across scales (descriptive, 3 points)
    slopes = []
    for v in VARS:
        pts = [(p['partition_max_bytes'], p['CML_ms'], p['p99_capped_ms']) for p in part if p['variant'] == v and p['reads_ts3_partitions']]
        if len(pts) == 3:
            x = np.log([p[0] for p in pts]); y = np.log([p[1] for p in pts]); y99 = np.log([p[2] for p in pts])
            slopes.append({'variant': v, 'label': SHORT[v], 'ts3_partition_max_MB': ';'.join(f'{p[0]/1e6:.2f}' for p in pts),
                           'CML_ms': ';'.join(f'{p[1]:.2f}' for p in pts), 'p99_ms': ';'.join(f'{p[2]:.2f}' for p in pts),
                           'loglog_slope_CML': float(np.polyfit(x, y, 1)[0]), 'loglog_slope_p99': float(np.polyfit(x, y99, 1)[0])})
    wcsv('SUMMARY_BY_SCALE_VARIANT.csv', summary); wcsv('RUN_LEVEL.csv', runlevel); wcsv('REP_LEVEL_INFERENCE.csv', infer)
    wcsv('SUBSET_RELATIVE.csv', subset); wcsv('PARTITION_PRESSURE.csv', part); wcsv('LATENCY_VS_TS3_PARTITION.csv', slopes)
    wcsv('COMPACTION_SENSITIVITY.csv', sens); wcsv('MAINTENANCE_TELEMETRY.csv', telem); wcsv('AA_FLOOR.csv', floor_rows)
    wcsv('ORDER_POSITION_EFFECT.csv', pos_eff); wcsv('RUN_VARIABILITY_A_vs_B.csv', a_cv)
    res = {'protocol_version': D.PROTOCOL_VERSION, 'machine_id': 'B', 'deviation_ids': D.DEVIATION_IDS, 'rankings': rankings,
           'statuses_total': {sc: {k: sum(s[f'n_{k}'] for s in summary if s['scale'] == sc) for k in D.STATUSES} for sc in SCALES},
           'note': 'R6: no latency estimated or imputed; timeouts would be results (none occurred). A has no TPCx S2: S2 is not calibrated against A.'}
    (OUT / 'ANALYSIS_B4.json').write_text(json.dumps(res, indent=1, default=str) + '\n')
    print(json.dumps(res, indent=1, default=str))


if __name__ == '__main__':
    main()
