#!/usr/bin/env python3
"""FASE D4 — análise TPCx (TPCX-DL-1.0) da máquina D: S3 (campanha) + calibração S0/S1, mesmas tabelas da FASE B4
e a relação latência × partições TS3 (~270–320 MB em S3).

    python -B analyze_D4.py STEP10_DIR [SCALES...]      (default: S0 S1 S3)

Saídas em STEP10_DIR/analysis/tables/*.csv e STEP10_DIR/analysis/ANALYSIS_D4.json.
Regras: métricas limitadas (CML = média de min(t,T) sobre completed_correct+timeout; erros/incorretas à parte); percentis
limitados marcados como censurados quando >= T; inferência principal no nível da repetição (D12: bootstrap pareado sobre
repetições, B=2000, semente 20261124); métricas relativas ao subconjunto de 6 variantes (sem regret global, D2).
Toda linha leva protocol_version, machine_id e deviation_ids.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

STEP = Path(sys.argv[1]).resolve()
SCALES = sys.argv[2:] or ['S0', 'S1', 'S3']
sys.path.insert(0, str(STEP / 'harness' / 'tpcx_dl'))
import calibrate_r5 as C  # noqa: E402  (frozen: floor_b, rank_r4, tie_set, kendall_tau_b)
import dl_core as D  # noqa: E402  (frozen: capped_metrics)

T_MS = 10000.0
PV, MID, DEV = D.PROTOCOL_VERSION, 'D', D.DEVIATION_IDS
TAG = {'protocol_version': PV, 'machine_id': MID, 'deviation_ids': DEV}
CAND, AA = C.CAND, C.AA
ALIAS = {'h_119222012d4e': 'H1', 'h_3f1449e05468': 'H2', 'h_bdd6bbdce69f': 'h_bdd6 (S1 winner)', 'b_tpcx_logical_raw': 'baseline',
         'h_119222012d4e_aa': 'H1-AA', 'b_tpcx_logical_raw_aa': 'baseline-AA'}
SEED_STEPS, BENCH_STEPS = 130, 500
TOTAL_STEPS = SEED_STEPS + BENCH_STEPS
BAND = (270e6, 325e6)                     # "partições TS3 de ~270–320 MB" (Step 6: 268,65 MB baseline; 322,38 MB TS3)
OUT = STEP / 'analysis' / 'tables'; OUT.mkdir(parents=True, exist_ok=True)
rng_seed = 20261124


def load(scale):
    d = STEP / 'runs' / f'{scale}_campaign'
    rows = list(csv.DictReader(open(d / 'RAW_RECORDS_tpcx_dl.csv')))
    st = json.loads((d / 'CAMPAIGN_STATE.json').read_text())
    disc = d / 'DISCARDED_RECORDS_tpcx_dl.csv'
    return rows, st, (list(csv.DictReader(open(disc))) if disc.exists() else [])


def passed_runs(st):
    return [r for r in st['runs'].values() if r.get('status') == 'DONE' and r['window_guard']['passed']]


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def boot_ci(vals, B=2000, seed=rng_seed, stat=np.mean):
    v = np.asarray(vals, float)
    if v.size < 2:
        return (float(stat(v)) if v.size else None, None, None)
    rng = np.random.default_rng(seed)
    bs = stat(v[rng.integers(0, v.size, size=(B, v.size))], axis=1)
    return float(stat(v)), float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))


def write(name, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with (OUT / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def big_partition(run):
    """(table, compacted_partition_max_bytes) of the largest partition at the end of the run (after final flush)."""
    t = max(run['storage_tables'].items(), key=lambda kv: kv[1].get('compacted_partition_max_bytes', 0))
    return t[0], t[1].get('compacted_partition_max_bytes', 0)


A = {'scales': SCALES, **TAG}
T1, T2, T3, T3s, T4, T5, T6, T8 = [], [], [], [], [], [], [], []
per_scale = {}
for sc in SCALES:
    rows, st, disc = load(sc)
    runs = passed_runs(st)
    by = defaultdict(list)
    for r in rows:
        by[r['variant']].append(r)
    m = {v: D.capped_metrics(x, T_MS) for v, x in by.items()}
    seeds = st['seeds']
    # rep-level CML per variant (D12)
    rep_cml = defaultdict(dict)
    for v, x in by.items():
        for k in sorted({int(r['rep']) for r in x}):
            rep_cml[v][k] = D.capped_metrics([r for r in x if int(r['rep']) == k], T_MS)['CML_ms']
    runs_by_v = defaultdict(list)
    for r in runs:
        runs_by_v[r['variant']].append(r)
    per_scale[sc] = {'m': m, 'rep_cml': rep_cml, 'runs_by_v': runs_by_v}
    attempts_discarded = sum(1 for r in st['runs'].values() if r.get('status') == 'DONE' and not r['window_guard']['passed'])
    # ---------------- T1: metrics by scale × variant
    for v in sorted(m):
        x = m[v]; rr = runs_by_v[v]
        mean_c, lo_c, hi_c = boot_ci(list(rep_cml[v].values()))
        ev = [r['events_per_second'] for r in rr]
        ev_m, ev_lo, ev_hi = boot_ci(ev)
        bt, bp = zip(*[big_partition(r) for r in rr]) if rr else ((None,), (None,))
        T1.append({**TAG, 'scale': sc, 'variant': v, 'alias': ALIAS.get(v, v), 'stations': st['workload']['stations'],
                   'reps': len(rep_cml[v]), 'N_reads': x['N'], 'QCR_pct': x['QCR_pct'], 'TR_pct': x['TR_pct'],
                   'error_pct': x['error_pct'], 'incorrect_pct': x['incorrect_pct'], 'infra_failure_pct': x['infra_failure_pct'],
                   'CML_ms': x['CML_ms'], 'CML_rep_mean_ms': mean_c, 'CML_rep_ci95_lo': lo_c, 'CML_rep_ci95_hi': hi_c,
                   'p50_capped_ms': x['p50_capped_ms'], 'p50_censored': x['p50_censored'],
                   'p95_capped_ms': x['p95_capped_ms'], 'p95_censored': x['p95_censored'],
                   'p99_capped_ms': x['p99_capped_ms'], 'p99_censored': x['p99_censored'],
                   'mean_completed_only_ms': x['mean_completed_only_ms'],
                   'ingest_ev_s_mean': ev_m, 'ingest_ev_s_ci95_lo': ev_lo, 'ingest_ev_s_ci95_hi': ev_hi,
                   'storage_live_bytes_mean_end_of_run': float(np.mean([r['storage_live_bytes'] for r in rr])) if rr else None,
                   'largest_partition_table': bt[0], 'largest_partition_bytes_end_of_run_max': max(bp) if rr else None,
                   'seed_load_seconds': seeds.get(v, {}).get('seed_load_seconds'),
                   'audit_all_pass': all(r['audit']['status'].startswith('PASS') for r in rr),
                   'restore_identical_all': all(r['restore_hash_identical'] for r in rr),
                   'windows_passed': len(rr), 'attempts_discarded_scale_total': attempts_discarded})
    # ---------------- T2: maintenance telemetry (D4) by variant
    for v in sorted(runs_by_v):
        rr = runs_by_v[v]
        pn = [n for r in rr for n in r['window_guard']['per_node'].values()]
        s = lambda k: float(np.sum([n.get(k, 0) for n in pn]))   # noqa: E731
        T2.append({**TAG, 'scale': sc, 'variant': v, 'alias': ALIAS.get(v, v), 'windows': len(rr),
                   'windows_with_compaction_active': sum(1 for r in rr if r['window_guard']['maintenance']['compaction_active_in_window']),
                   'compactions_measured_ks_total': sum(r['window_guard']['maintenance']['compactions_measured_ks'] for r in rr),
                   'compaction_bytes_in_total': s('compaction_bytes_in'), 'compaction_bytes_out_total': s('compaction_bytes_out'),
                   'flushes_measured_ks_total': sum(r['window_guard']['maintenance']['flushes_measured_ks'] for r in rr),
                   'flush_bytes_total': s('flush_bytes'), 'pending_compactions_max': max([n.get('pending_compactions_max', 0) for n in pn] or [0]),
                   'gc_pauses_n': s('gc_pauses_n'), 'gc_pause_total_ms': s('gc_pause_total_ms'),
                   'gc_pause_max_ms': max([n.get('gc_pause_max_ms', 0) for n in pn] or [0]),
                   'cpu_seconds_nodes_per_window_mean': s('cpu_seconds') / len(rr),
                   'memory_peak_bytes_max': max([n.get('memory_peak_bytes', 0) for n in pn] or [0]),
                   'io_read_bytes_per_window_mean': s('io_read_bytes') / len(rr), 'io_write_bytes_per_window_mean': s('io_write_bytes') / len(rr),
                   'swap_current_max': max([n.get('swap_current', 0) for n in pn] or [0]), 'oom_new_total': s('oom_new'),
                   'window_seconds_mean': float(np.mean([r['window_guard']['window_seconds'] for r in rr])),
                   'sstables_end_of_run_mean': float(np.mean([sum(t['sstable_count'] for t in r['storage_tables'].values()) for r in rr])),
                   'run_phase_seconds_mean': float(np.mean([sum(r['phases'].values()) for r in rr]))})
    # ---------------- T3: latency × (estimated) size of the largest partition at read time
    for v in sorted(by):
        rr = runs_by_v[v]
        if not rr:
            continue
        end_bytes = float(np.mean([big_partition(r)[1] for r in rr])); table = big_partition(rr[0])[0]
        pts = []
        for r in by[v]:
            if r['status'] not in ('completed_correct', 'timeout'):
                continue
            wm = fnum(r['watermark_step'])
            if wm is None:
                continue
            est = end_bytes * (wm + 1) / TOTAL_STEPS        # linear growth: every step adds the same events to every partition
            pts.append((est, float(r['capped_latency_ms']), r['status']))
        if not pts:
            continue
        est, lat, stt = map(np.array, zip(*pts))
        edges = np.quantile(est, np.linspace(0, 1, 6))
        for i in range(5):
            sel = (est >= edges[i]) & (est <= edges[i + 1]) if i == 4 else (est >= edges[i]) & (est < edges[i + 1])
            if not sel.any():
                continue
            cap = np.sort(lat[sel])
            T3.append({**TAG, 'scale': sc, 'variant': v, 'alias': ALIAS.get(v, v), 'table_largest_partition': table,
                       'bin': i + 1, 'est_partition_mb_lo': edges[i] / 1e6, 'est_partition_mb_hi': edges[i + 1] / 1e6, 'n': int(sel.sum()),
                       'CML_ms': float(cap.mean()), 'p95_capped_ms': float(cap[max(0, math.ceil(0.95 * cap.size) - 1)]),
                       'TR_pct': 100 * float((stt[sel] == 'timeout').mean())})
        rho = None
        if len(set(est)) > 1:
            ra = np.argsort(np.argsort(est)); rb = np.argsort(np.argsort(lat))
            rho = float(np.corrcoef(ra, rb)[0, 1])
        slope = float(np.polyfit(est / 1e6, lat, 1)[0]) if len(set(est)) > 1 else None
        inband = (est >= BAND[0]) & (est <= BAND[1])
        T3s.append({**TAG, 'scale': sc, 'variant': v, 'alias': ALIAS.get(v, v), 'table_largest_partition': table,
                    'partition_end_of_run_mb_mean': end_bytes / 1e6, 'partition_at_first_read_mb_est': float(est.min() / 1e6),
                    'spearman_rho_latency_vs_partition': rho, 'ols_slope_ms_per_mb': slope,
                    'reads_in_band_270_325MB': int(inband.sum()),
                    'CML_in_band_ms': float(lat[inband].mean()) if inband.any() else None,
                    'CML_below_band_ms': float(lat[~inband].mean()) if (~inband).any() else None,
                    'estimate_basis': 'size at read = end-of-run compacted_partition_max_bytes x (watermark_step+1)/630 (deterministic linear growth)'})
    # ---------------- T4: sensitivity with / without compaction-active windows
    for v in sorted(by):
        rr = runs_by_v[v]
        act = {(r['rep']) for r in rr if r['window_guard']['maintenance']['compaction_active_in_window']}
        for label, keep in (('all_windows', lambda k: True), ('without_compaction_active', lambda k: k not in act),
                            ('only_compaction_active', lambda k: k in act)):
            sub = [r for r in by[v] if keep(int(r['rep']))]
            if not sub:
                T4.append({**TAG, 'scale': sc, 'variant': v, 'alias': ALIAS.get(v, v), 'subset': label, 'windows': 0}); continue
            x = D.capped_metrics(sub, T_MS)
            T4.append({**TAG, 'scale': sc, 'variant': v, 'alias': ALIAS.get(v, v), 'subset': label,
                       'windows': len({r['rep'] for r in sub}), 'N_reads': x['N'], 'QCR_pct': x['QCR_pct'], 'TR_pct': x['TR_pct'],
                       'CML_ms': x['CML_ms'], 'p95_capped_ms': x['p95_capped_ms'], 'p95_censored': x['p95_censored']})
    # ---------------- T5: subset-relative metrics (R4), A/A floor, paired rep-level ratio vs baseline
    fl, flper = C.floor_b(by)
    order, score = C.rank_r4(m)
    cml = {v: m[v]['CML_ms'] for v in m}
    ties = C.tie_set(cml, fl, order)
    best = cml[order[0]]
    reps = sorted(rep_cml['b_tpcx_logical_raw'])
    for i, v in enumerate(order, 1):
        ratios = [rep_cml[v][k] / rep_cml['b_tpcx_logical_raw'][k] for k in reps if k in rep_cml[v]]
        g, lo, hi = boot_ci(np.log(ratios))
        T5.append({**TAG, 'scale': sc, 'variant': v, 'alias': ALIAS.get(v, v), 'rank_R4_in_subset': i, 'QCR_pct': m[v]['QCR_pct'],
                   'CML_ms': cml[v], 'CML_rel_to_subset_best': cml[v] / best,
                   'CML_ratio_vs_baseline_rep_geomean': math.exp(g) if g is not None else None,
                   'ratio_ci95_lo': math.exp(lo) if lo is not None else None, 'ratio_ci95_hi': math.exp(hi) if hi is not None else None,
                   'in_tie_set_of_best': v in ties, 'AA_floor_pct': fl,
                   'scope': 'subset of 4 ranked candidates (6 measured incl. A/A); NOT global regret (D2)'})
    per_scale[sc].update(floor=fl, floor_pairs=flper, order=order, ties=ties)
    A[sc] = {'order_R4': order, 'tie_set': ties, 'AA_floor_pct': fl, 'AA_floor_pairs_pct': flper, 'runs_passed': len(runs),
             'attempts_discarded': attempts_discarded, 'interruptions': len(st.get('interruptions', [])),
             'status_counts': {k: sum(1 for r in rows if r['status'] == k) for k in ('completed_correct', 'timeout', 'error', 'incorrect', 'infra_failure')},
             'schedule_sha256': st.get('schedule_sha256'), 'campaign_status': st.get('status'),
             'campaign_wall_hours': None}
    try:
        from datetime import datetime
        A[sc]['campaign_wall_hours'] = (datetime.fromisoformat(st['finished_utc']) - datetime.fromisoformat(st['created_utc'])).total_seconds() / 3600
    except Exception:  # noqa: BLE001
        pass
    # ---------------- T8: phase timers
    for v in sorted(runs_by_v):
        ph = defaultdict(list)
        for r in runs_by_v[v]:
            for k, x in r['phases'].items():
                ph[k].append(x)
        T8.append({**TAG, 'scale': sc, 'variant': v, 'alias': ALIAS.get(v, v), **{f'{k}_s_mean': float(np.mean(x)) for k, x in ph.items()},
                   'seed_phases': json.dumps(seeds.get(v, {}).get('phases', {}))})

# ---------------- T6: growth between scales (CML and ingestion), per variant
if len(SCALES) > 1:
    last = SCALES[-1]
    for ref in SCALES[:-1]:
        for v in sorted(per_scale[last]['m']):
            a, b = per_scale[ref]['m'].get(v), per_scale[last]['m'][v]
            if not a:
                continue
            ev_a = np.mean([r['events_per_second'] for r in per_scale[ref]['runs_by_v'][v]])
            ev_b = np.mean([r['events_per_second'] for r in per_scale[last]['runs_by_v'][v]])
            T6.append({**TAG, 'from_scale': ref, 'to_scale': last, 'variant': v, 'alias': ALIAS.get(v, v),
                       'CML_from_ms': a['CML_ms'], 'CML_to_ms': b['CML_ms'], 'CML_growth_x': b['CML_ms'] / a['CML_ms'],
                       'p99_capped_from_ms': a['p99_capped_ms'], 'p99_capped_to_ms': b['p99_capped_ms'],
                       'QCR_from_pct': a['QCR_pct'], 'QCR_to_pct': b['QCR_pct'], 'TR_to_pct': b['TR_pct'],
                       'ingest_ev_s_from': ev_a, 'ingest_ev_s_to': ev_b, 'ingest_ratio': ev_b / ev_a,
                       'note': 'cross-scale comparisons are not paired'})
    # rank stability across scales (subset)
    A['rank_stability'] = {f'{s}_vs_{last}': C.kendall_tau_b({v: per_scale[s]['m'][v]['CML_ms'] for v in CAND},
                                                                 {v: per_scale[last]['m'][v]['CML_ms'] for v in CAND}) for s in SCALES[:-1]}

for name, rows in (('T1_METRICS_BY_SCALE_VARIANT.csv', T1), ('T2_MAINTENANCE_TELEMETRY.csv', T2), ('T3_LATENCY_VS_PARTITION_BINS.csv', T3),
                   ('T3s_LATENCY_VS_PARTITION_SUMMARY.csv', T3s), ('T4_SENSITIVITY_COMPACTION.csv', T4), ('T5_SUBSET_RELATIVE.csv', T5),
                   ('T6_GROWTH_BETWEEN_SCALES.csv', T6), ('T8_PHASE_TIMERS.csv', T8)):
    write(name, rows)
(STEP / 'analysis' / 'ANALYSIS_D4.json').write_text(json.dumps(A, indent=1, default=float))
print(json.dumps({k: A[k] for k in A if k in SCALES or k == 'rank_stability'}, indent=1, default=float)[:4000])
