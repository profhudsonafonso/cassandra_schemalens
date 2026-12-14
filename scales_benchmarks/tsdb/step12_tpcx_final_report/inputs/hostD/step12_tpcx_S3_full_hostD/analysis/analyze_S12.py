#!/usr/bin/env python3
"""FASE D2 — análise TPCx S3 completa (TPCX-DL-1.1, máquina D).

    python -B analyze_S12.py STEP12_DIR STEP10_DIR

Universo de 9 implantações viáveis (freeze 1.1, `universe.viable_universe_for_global_metrics`); baseline
b_tpcx_logical_raw é referência externa (relatada, fora do universo). Medições:
  * step12 (nova): 6 variantes novas + âncoras H2 e baseline (campanha runs/S3_campaign);
  * step10 (reusada, D13/R7): h_119222012d4e, h_bdd6bbdce69f, h_119222012d4e_aa, b_tpcx_logical_raw_aa
    (STEP10_DIR/runs/S3_campaign), ou a remedição step12 se a R7 falhar (runs/S3_remeasure, se existir).
Regras R7, R9 e R10 lidas do freeze PROTOCOL_TPCX_DL_1_1_FREEZE.json. Nunca imputa latência (R6).
Saídas: STEP12_DIR/analysis/tables/*.csv e STEP12_DIR/analysis/ANALYSIS_S12.json.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

S12 = Path(sys.argv[1]).resolve()
S10 = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(S12 / 'harness' / 'tpcx_dl'))
import dl_core as D  # noqa: E402  (frozen 1.1: capped_metrics)

FZ = json.loads((S12 / 'PROTOCOL_TPCX_DL_1_1_FREEZE.json').read_text())
T_MS = 10000.0
MID = 'D'
PV12, DEV12 = FZ['protocol_version'], FZ['deviation_ids'] if isinstance(FZ['deviation_ids'], str) else ';'.join(FZ['deviation_ids'])
PV10, DEV10 = 'TPCX-DL-1.0', 'D1;D2;D4;D5;D6;D7;D11;D12'
COHORT = 'NA'
UNIV = FZ['universe']['viable_universe_for_global_metrics']
HB = FZ['universe']['hbench']
RANK1 = FZ['universe']['hbench_analytic_rank1']
EXT = 'b_tpcx_logical_raw'
ANCH = FZ['R7']['anchors']
REF = FZ['R7']['reference']['S3']
REUSED = ['h_119222012d4e', 'h_bdd6bbdce69f', 'h_119222012d4e_aa', 'b_tpcx_logical_raw_aa']
AA_FLOOR = REF['aa_floor_pct']             # R10 eps_read = A/A floor of the cell (Step 10 construction)
R7_THR = max(AA_FLOOR, 3.0)
ALIAS = {'h_119222012d4e': 'H1', 'h_3f1449e05468': 'H2', 'b_tpcx_logical_raw': 'baseline',
         'h_119222012d4e_aa': 'H1-AA', 'b_tpcx_logical_raw_aa': 'baseline-AA'}
SEED_STEPS, BENCH_STEPS = 130, 500
TOTAL_STEPS = SEED_STEPS + BENCH_STEPS
BAND = (270e6, 325e6)
OUT = S12 / 'analysis' / 'tables'; OUT.mkdir(parents=True, exist_ok=True)
RNG = 20261124


def tag(src):
    return {'protocol_version': PV12 if src == 'step12' else PV10, 'machine_id': MID, 'cohort_scope': COHORT,
            'deviation_ids': DEV12 if src == 'step12' else DEV10, 'source_campaign': src,
            'analysis_protocol_version': PV12}


# ---------------------------------------------------------------- Student t quantile (no scipy)
def _betacf(a, b, x):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-300 else 1e-300); h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c if abs(1 + aa / c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c if abs(1 + aa / c) > 1e-300 else 1e-300
        de = d * c; h *= de
        if abs(de - 1) < 1e-14:
            break
    return h


def _ibeta(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1 - math.exp(lb) * _betacf(b, a, 1 - x) / b


def t_cdf(t, df):
    x = df / (df + t * t)
    p = 0.5 * _ibeta(df / 2, 0.5, x)
    return 1 - p if t > 0 else p


def t_ppf(q, df):
    lo, hi = -1e3, 1e3
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_cdf(mid, df) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ---------------------------------------------------------------- loading
def load_campaign(d):
    rows = list(csv.DictReader(open(d / 'RAW_RECORDS_tpcx_dl.csv')))
    st = json.loads((d / 'CAMPAIGN_STATE.json').read_text())
    return rows, st


def passed_runs(st):
    return [r for r in st['runs'].values() if r.get('status') == 'DONE' and r['window_guard']['passed']]


def boot_ci(vals, B=2000, seed=RNG):
    v = np.asarray(vals, float)
    if v.size < 2:
        return (float(v.mean()) if v.size else None, None, None)
    rng = np.random.default_rng(seed)
    bs = v[rng.integers(0, v.size, size=(B, v.size))].mean(axis=1)
    return float(v.mean()), float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def write(name, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with (OUT / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def big_partition(run):
    t = max(run['storage_tables'].items(), key=lambda kv: kv[1].get('compacted_partition_max_bytes', 0))
    return t[0], t[1].get('compacted_partition_max_bytes', 0)


class Cell:
    """All measurements of one variant from one campaign (only passed windows)."""

    def __init__(self, v, src, rows, runs, seeds, camp):
        self.v, self.src, self.camp = v, src, camp
        passed_keys = {(int(r['rep']), int(r['attempt'])) for r in runs}
        self.rows = [r for r in rows if r['variant'] == v and (int(r['rep']), int(r['attempt'])) in passed_keys]
        self.runs = sorted(runs, key=lambda r: r['rep'])
        self.seed = seeds.get(v, {})
        self.m = D.capped_metrics(self.rows, T_MS)
        self.rep_cml = {}
        for k in sorted({int(r['rep']) for r in self.rows}):
            self.rep_cml[k] = D.capped_metrics([r for r in self.rows if int(r['rep']) == k], T_MS)['CML_ms']
        self.ingest_s = [r['ingest_seconds'] for r in self.runs]
        self.live_bytes = [r['storage_live_bytes'] for r in self.runs]

    @property
    def cml(self):
        return self.m['CML_ms']

    @property
    def qcr(self):
        return self.m['QCR_pct']


def cells_from(d, src, labels):
    rows, st = load_campaign(d)
    runs = passed_runs(st)
    byv = defaultdict(list)
    for r in runs:
        byv[r['variant']].append(r)
    return {v: Cell(v, src, rows, byv[v], st.get('seeds', {}), str(d)) for v in labels if byv.get(v)}, st, rows


NEW12 = FZ['campaign']['variants']
C12, st12, rows12 = cells_from(S12 / 'runs' / 'S3_campaign', 'step12', NEW12)
C10, st10, rows10 = cells_from(S10 / 'runs' / 'S3_campaign', 'step10', REUSED + ANCH)
A = {**tag('step12'), 'campaign_step12': {'status': st12.get('status'), 'created_utc': st12.get('created_utc'),
                                          'finished_utc': st12.get('finished_utc'), 'p3': st12.get('p3'),
                                          'runs_passed': len(passed_runs(st12)),
                                          'attempts_discarded': sum(1 for r in st12['runs'].values() if r.get('status') == 'DONE' and not r['window_guard']['passed']),
                                          'interruptions': len(st12.get('interruptions', [])),
                                          'status_counts': {k: sum(1 for r in rows12 if r['status'] == k) for k in ('completed_correct', 'timeout', 'error', 'incorrect', 'infra_failure')}}}
missing = [v for v in NEW12 if v not in C12]
if missing:
    A['missing_step12_variants'] = missing

def tie_ci(a: Cell, b: Cell):
    """95% t interval of CML(a)/CML(b) by repetition (paired within one campaign, Welch on ln run-CML across campaigns)."""
    same = a.camp == b.camp
    if a is b:
        return 1.0, 1.0, 'self'
    if same:
        ks = sorted(set(a.rep_cml) & set(b.rep_cml))
        d = np.log([a.rep_cml[k] / b.rep_cml[k] for k in ks])
        if d.size < 2:
            return float('nan'), float('nan'), 'insufficient_reps'
        tq = t_ppf(0.975, d.size - 1); se = d.std(ddof=1) / math.sqrt(d.size)
        return math.exp(d.mean() - tq * se), math.exp(d.mean() + tq * se), f'paired_by_rep_n{d.size}'
    x, y = np.log(list(a.rep_cml.values())), np.log(list(b.rep_cml.values()))
    if x.size < 2 or y.size < 2:
        return float('nan'), float('nan'), 'insufficient_reps'
    vx, vy = x.var(ddof=1) / x.size, y.var(ddof=1) / y.size
    df = (vx + vy) ** 2 / (vx ** 2 / (x.size - 1) + vy ** 2 / (y.size - 1))
    tq = t_ppf(0.975, df); dm = x.mean() - y.mean(); se = math.sqrt(vx + vy)
    return math.exp(dm - tq * se), math.exp(dm + tq * se), f'welch_ln_runCML_df{df:.2f}'


# ---------------------------------------------------------------- R7 anchors
R7rows, r7_pass = [], True
for v in ANCH:
    new, ref = C12[v].cml, REF['CML_ms'][v]
    ratio = new / ref
    ok = abs(ratio - 1) * 100 <= R7_THR
    r7_pass &= ok
    # Welch t on ln run-CML (different campaigns), descriptive
    lo7, hi7, _ = tie_ci(C12[v], C10[v])   # Welch on ln run-CML (different campaigns), descriptive
    R7rows.append({**tag('step12'), 'anchor': v, 'alias': ALIAS.get(v, v), 'CML_step12_ms': new, 'CML_step10_ref_ms': ref,
                   'ratio_new_over_ref': ratio, 'abs_dev_pct': abs(ratio - 1) * 100, 'threshold_pct': R7_THR,
                   'AA_floor_step10_pct': AA_FLOOR, 'pass': ok,
                   'welch_ln_runCML_ratio_ci95_lo': lo7, 'welch_ln_runCML_ratio_ci95_hi': hi7,
                   'QCR_step12_pct': C12[v].qcr, 'QCR_step10_pct': C10[v].qcr})
A['R7'] = {'pass': bool(r7_pass), 'threshold_pct': R7_THR, 'anchors': R7rows}

remeasure_dir = S12 / 'runs' / 'S3_remeasure'
if r7_pass:
    REUSE = {v: C10[v] for v in REUSED}
    A['R7']['action'] = 'both anchors pass: Step 10 measurements of the 4 reused variants are reused (D13)'
elif (remeasure_dir / 'CAMPAIGN_STATE.json').exists():
    CR, _, _ = cells_from(remeasure_dir, 'step12', REUSED)
    REUSE = CR
    A['R7']['action'] = 'anchor failed: reused variants re-measured (runs/S3_remeasure), source_campaign=step12'
else:
    REUSE = {v: C10[v] for v in REUSED}
    A['R7']['action'] = 'anchor failed and re-measurement not available yet: results below are PROVISIONAL'

# ---------------------------------------------------------------- universe cells
def universe(anchor_src):
    """anchor_src='step12' (primary) or 'step10' (sensitivity) for H2 (and baseline as external reference)."""
    U = {}
    for v in UNIV:
        if v in C12 and v not in ANCH:
            U[v] = C12[v]
        elif v in ANCH:
            U[v] = C12[v] if anchor_src == 'step12' else C10[v]
        else:
            U[v] = REUSE[v]
    ext = C12[EXT] if anchor_src == 'step12' else C10[EXT]
    return U, ext


def r4_order(U):
    return sorted(U, key=lambda v: (-U[v].qcr, U[v].cml))


def pareto(U, objs, eps):
    keys = list(U)
    vals = {v: [o(U[v]) for o in objs] for v in keys}

    def dom_strict(a, b):
        return all(x <= y for x, y in zip(vals[a], vals[b])) and any(x < y for x, y in zip(vals[a], vals[b]))

    def dom_eps(a, b):
        return (all(x <= y * (1 + e) for x, y, e in zip(vals[a], vals[b], eps)) and
                any(x * (1 + e) < y for x, y, e in zip(vals[a], vals[b], eps)))

    strict = [v for v in keys if not any(dom_strict(u, v) for u in keys if u != v)]
    tol = [v for v in keys if not any(dom_eps(u, v) for u in keys if u != v)]
    return strict, tol, vals


def global_metrics(anchor_src):
    U, ext = universe(anchor_src)
    order = r4_order(U)
    best = order[0]
    rows, ties = [], []
    for i, v in enumerate(order, 1):
        lo, hi, how = tie_ci(U[v], U[best])
        tie = lo <= 1 <= hi
        if tie:
            ties.append(v)
        rows.append({**tag(U[v].src), 'universe_variant_source_anchor': anchor_src, 'variant': v, 'alias': ALIAS.get(v, v),
                     'in_hbench': v in HB, 'rank_R4': i, 'QCR_pct': U[v].qcr, 'TR_pct': U[v].m['TR_pct'], 'CML_ms': U[v].cml,
                     'CML_rel_to_best': U[v].cml / U[best].cml, 'tie_ci95_lo': lo, 'tie_ci95_hi': hi, 'tie_method': how,
                     'in_tie_set_of_best': tie, 'within_5pct_of_best': U[v].cml <= 1.05 * U[best].cml})
    hb_order = [v for v in order if v in HB]
    hbest = hb_order[0]
    regret = U[hbest].cml / U[best].cml - 1
    res = {'anchor_source': anchor_src, 'order_R4': order, 'best': best, 'best_CML_ms': U[best].cml, 'best_QCR_pct': U[best].qcr,
           'best_hbench': hbest, 'best_hbench_CML_ms': U[hbest].cml, 'best_hbench_rank_R4': order.index(hbest) + 1,
           'regret': regret, 'regret_pct': 100 * regret, 'QCR_diff_hbench_minus_best_pp': U[hbest].qcr - U[best].qcr,
           'tie_set': ties, 'Ibest_strict': best in HB, 'Ibest_AA': any(v in ties for v in HB),
           'Inear': any(U[v].cml <= 1.05 * U[best].cml for v in HB), 'rank1_tied': RANK1 in ties,
           'top3': any(v in order[:3] for v in HB),
           'external_reference': {'variant': EXT, 'CML_ms': ext.cml, 'QCR_pct': ext.qcr, 'source_campaign': ext.src,
                                  'CML_rel_to_universe_best': ext.cml / U[best].cml,
                                  'would_rank_R4_if_included': sum(1 for v in order if (-U[v].qcr, U[v].cml) < (-ext.qcr, ext.cml)) + 1}}
    # R10 Pareto
    cv = [np.std(U[v].ingest_s, ddof=1) / np.mean(U[v].ingest_s) for v in U if len(U[v].ingest_s) > 1]
    eps_w = float(np.percentile(cv, 95))
    eps = [AA_FLOOR / 100, FZ['R10']['eps']['storage'], eps_w]
    objs = [lambda c: c.cml, lambda c: float(np.mean(c.live_bytes)), lambda c: float(np.mean(c.ingest_s))]
    strict, tol, vals = pareto(U, objs, eps)
    strict2, tol2, _ = pareto(U, objs[:2], eps[:2])
    ret = lambda P: sum(1 for v in P if v in HB) / len(P)   # noqa: E731
    res['R10'] = {'eps': {'read': eps[0], 'storage': eps[1], 'write': eps_w, 'write_basis': 'p95 over the 9 deployments of CV(ingest_seconds, 5 reps)'},
                  'pareto_strict': strict, 'pareto_tolerance': tol, 'retention_strict': ret(strict), 'retention_tolerance': ret(tol),
                  'two_objective_sensitivity': {'objectives': ['CML', 'live_bytes'], 'pareto_strict': strict2, 'pareto_tolerance': tol2,
                                                'retention_strict': ret(strict2), 'retention_tolerance': ret(tol2)}}
    prow = []
    for v in order:
        prow.append({**tag(U[v].src), 'universe_variant_source_anchor': anchor_src, 'variant': v, 'alias': ALIAS.get(v, v),
                     'in_hbench': v in HB, 'CML_ms': vals[v][0], 'live_bytes_mean_one_node': vals[v][1], 'ingest_seconds_mean': vals[v][2],
                     'ingest_seconds_cv': float(np.std(U[v].ingest_s, ddof=1) / np.mean(U[v].ingest_s)),
                     'pareto_strict': v in strict, 'pareto_tolerance': v in tol,
                     'pareto2_strict': v in strict2, 'pareto2_tolerance': v in tol2})
    return res, rows, prow, U


G, Grows, Prows, U = global_metrics('step12')
Gs, Gsrows, Psrows, _ = global_metrics('step10')
A['universe_primary'] = G
A['universe_sensitivity_step10_anchors'] = Gs
if not A['R7']['pass'] and not (remeasure_dir / 'CAMPAIGN_STATE.json').exists():
    A['universe_primary']['PROVISIONAL'] = True

# ---------------------------------------------------------------- descriptive tables over all measured cells
ALLC = [(v, C12[v]) for v in NEW12 if v in C12] + [(v, c) for v, c in REUSE.items()]
T1, T2, T3, T3s, T4, T8 = [], [], [], [], [], []
for v, c in ALLC:
    mean_c, lo_c, hi_c = boot_ci(list(c.rep_cml.values()))
    ev_m, ev_lo, ev_hi = boot_ci([r['events_per_second'] for r in c.runs])
    ing_m, ing_lo, ing_hi = boot_ci(c.ingest_s)
    bp = [big_partition(r) for r in c.runs]
    x = c.m
    T1.append({**tag(c.src), 'scale': 'S3', 'variant': v, 'alias': ALIAS.get(v, v),
               'role': 'external_reference' if v == EXT else ('aa_replica' if v.endswith('_aa') else 'viable'),
               'in_hbench': v in HB, 'reps': len(c.rep_cml), 'N_reads': x['N'], 'QCR_pct': x['QCR_pct'], 'TR_pct': x['TR_pct'],
               'error_pct': x['error_pct'], 'incorrect_pct': x['incorrect_pct'], 'infra_failure_pct': x['infra_failure_pct'],
               'CML_ms': x['CML_ms'], 'CML_rep_mean_ms': mean_c, 'CML_rep_ci95_lo': lo_c, 'CML_rep_ci95_hi': hi_c,
               'p50_capped_ms': x['p50_capped_ms'], 'p95_capped_ms': x['p95_capped_ms'], 'p95_censored': x['p95_censored'],
               'p99_capped_ms': x['p99_capped_ms'], 'p99_censored': x['p99_censored'],
               'ingest_seconds_mean': ing_m, 'ingest_seconds_ci95_lo': ing_lo, 'ingest_seconds_ci95_hi': ing_hi,
               'ingest_ev_s_mean': ev_m, 'ingest_ev_s_ci95_lo': ev_lo, 'ingest_ev_s_ci95_hi': ev_hi,
               'storage_live_bytes_mean_one_node': float(np.mean(c.live_bytes)),
               'largest_partition_table': bp[0][0], 'largest_partition_bytes_end_of_run_max': max(b for _, b in bp),
               'seed_load_seconds': c.seed.get('seed_load_seconds'),
               'audit_all_pass': all(r['audit']['status'].startswith('PASS') for r in c.runs),
               'restore_identical_all': all(r['restore_hash_identical'] for r in c.runs), 'windows_passed': len(c.runs)})
    pn = [n for r in c.runs for n in r['window_guard']['per_node'].values()]
    s = lambda k: float(np.sum([n.get(k, 0) for n in pn]))   # noqa: E731
    T2.append({**tag(c.src), 'scale': 'S3', 'variant': v, 'alias': ALIAS.get(v, v), 'windows': len(c.runs),
               'windows_with_compaction_active': sum(1 for r in c.runs if r['window_guard']['maintenance']['compaction_active_in_window']),
               'compactions_measured_ks_total': sum(r['window_guard']['maintenance']['compactions_measured_ks'] for r in c.runs),
               'compaction_bytes_in_total': s('compaction_bytes_in'), 'compaction_bytes_out_total': s('compaction_bytes_out'),
               'flushes_measured_ks_total': sum(r['window_guard']['maintenance']['flushes_measured_ks'] for r in c.runs),
               'flush_bytes_total': s('flush_bytes'), 'pending_compactions_max': max([n.get('pending_compactions_max', 0) for n in pn] or [0]),
               'gc_pauses_n': s('gc_pauses_n'), 'gc_pause_total_ms': s('gc_pause_total_ms'),
               'gc_pause_max_ms': max([n.get('gc_pause_max_ms', 0) for n in pn] or [0]),
               'swap_current_max': max([n.get('swap_current', 0) for n in pn] or [0]), 'oom_new_total': s('oom_new'),
               'window_seconds_mean': float(np.mean([r['window_guard']['window_seconds'] for r in c.runs])),
               'sstables_end_of_run_mean': float(np.mean([sum(t['sstable_count'] for t in r['storage_tables'].values()) for r in c.runs]))})
    end_bytes = float(np.mean([b for _, b in bp])); table = bp[0][0]
    pts = []
    for r in c.rows:
        if r['status'] not in ('completed_correct', 'timeout'):
            continue
        wm = fnum(r['watermark_step'])
        if wm is None:
            continue
        pts.append((end_bytes * (wm + 1) / TOTAL_STEPS, float(r['capped_latency_ms']), r['status']))
    if pts:
        est, lat, stt = map(np.array, zip(*pts))
        edges = np.quantile(est, np.linspace(0, 1, 6))
        for i in range(5):
            sel = (est >= edges[i]) & (est <= edges[i + 1]) if i == 4 else (est >= edges[i]) & (est < edges[i + 1])
            if not sel.any():
                continue
            cap = np.sort(lat[sel])
            T3.append({**tag(c.src), 'scale': 'S3', 'variant': v, 'alias': ALIAS.get(v, v), 'table_largest_partition': table,
                       'bin': i + 1, 'est_partition_mb_lo': edges[i] / 1e6, 'est_partition_mb_hi': edges[i + 1] / 1e6, 'n': int(sel.sum()),
                       'CML_ms': float(cap.mean()), 'p95_capped_ms': float(cap[max(0, math.ceil(0.95 * cap.size) - 1)]),
                       'TR_pct': 100 * float((stt[sel] == 'timeout').mean())})
        rho = slope = None
        if len(set(est)) > 1:
            ra = np.argsort(np.argsort(est)); rb = np.argsort(np.argsort(lat))
            rho = float(np.corrcoef(ra, rb)[0, 1]); slope = float(np.polyfit(est / 1e6, lat, 1)[0])
        inband = (est >= BAND[0]) & (est <= BAND[1])
        T3s.append({**tag(c.src), 'scale': 'S3', 'variant': v, 'alias': ALIAS.get(v, v), 'table_largest_partition': table,
                    'partition_end_of_run_mb_mean': end_bytes / 1e6, 'spearman_rho_latency_vs_partition': rho, 'ols_slope_ms_per_mb': slope,
                    'reads_in_band_270_325MB': int(inband.sum()),
                    'CML_in_band_ms': float(lat[inband].mean()) if inband.any() else None,
                    'CML_below_band_ms': float(lat[~inband].mean()) if (~inband).any() else None,
                    'estimate_basis': 'size at read = end-of-run compacted_partition_max_bytes x (watermark_step+1)/630'})
    act = {r['rep'] for r in c.runs if r['window_guard']['maintenance']['compaction_active_in_window']}
    for label, keep in (('all_windows', lambda k: True), ('without_compaction_active', lambda k: k not in act),
                        ('only_compaction_active', lambda k: k in act)):
        sub = [r for r in c.rows if keep(int(r['rep']))]
        if not sub:
            T4.append({**tag(c.src), 'scale': 'S3', 'variant': v, 'alias': ALIAS.get(v, v), 'subset': label, 'windows': 0}); continue
        x = D.capped_metrics(sub, T_MS)
        T4.append({**tag(c.src), 'scale': 'S3', 'variant': v, 'alias': ALIAS.get(v, v), 'subset': label,
                   'windows': len({r['rep'] for r in sub}), 'N_reads': x['N'], 'QCR_pct': x['QCR_pct'], 'TR_pct': x['TR_pct'],
                   'CML_ms': x['CML_ms'], 'p95_capped_ms': x['p95_capped_ms'], 'p95_censored': x['p95_censored']})
    ph = defaultdict(list)
    for r in c.runs:
        for k, val in r['phases'].items():
            ph[k].append(val)
    T8.append({**tag(c.src), 'scale': 'S3', 'variant': v, 'alias': ALIAS.get(v, v), **{f'{k}_s_mean': float(np.mean(val)) for k, val in ph.items()},
               'seed_phases': json.dumps(c.seed.get('phases', {}))})

# A/A replicas (noise floor only; Step 10 construction kept as eps_read, recomputed here for the record)
AArows = []
for a, b in (('h_119222012d4e_aa', 'h_119222012d4e'), ('b_tpcx_logical_raw_aa', EXT)):
    ca = REUSE.get(a)
    if ca is None:
        continue
    cb = REUSE.get(b) or (C10[EXT] if ca.src == 'step10' else C12[EXT])
    lo, hi, how = tie_ci(ca, cb)
    AArows.append({**tag(ca.src), 'pair': f'{a} vs {b}', 'CML_a_ms': ca.cml, 'CML_b_ms': cb.cml, 'abs_diff_pct': 100 * abs(ca.cml / cb.cml - 1),
                   'ratio_ci95_lo': lo, 'ratio_ci95_hi': hi, 'method': how, 'AA_floor_cell_pct_step10': AA_FLOOR})

# anchors: step12 vs step10 (also per-rep)
ANrows = []
for v in ANCH:
    for src, c in (('step12', C12[v]), ('step10', C10[v])):
        for k, val in c.rep_cml.items():
            ANrows.append({**tag(src), 'anchor': v, 'alias': ALIAS.get(v, v), 'rep': k, 'CML_rep_ms': val,
                           'ingest_seconds': next((r['ingest_seconds'] for r in c.runs if r['rep'] == k), None)})

A['aa_pairs'] = AArows
for name, rows in (('T1_METRICS_BY_VARIANT.csv', T1), ('T2_MAINTENANCE_TELEMETRY.csv', T2), ('T3_LATENCY_VS_PARTITION_BINS.csv', T3),
                   ('T3s_LATENCY_VS_PARTITION_SUMMARY.csv', T3s), ('T4_SENSITIVITY_COMPACTION.csv', T4), ('T8_PHASE_TIMERS.csv', T8),
                   ('T9_R7_ANCHORS.csv', R7rows), ('T9b_ANCHOR_REPS.csv', ANrows), ('T10_UNIVERSE_R4_TIES.csv', Grows),
                   ('T10s_UNIVERSE_R4_TIES_step10_anchor_sensitivity.csv', Gsrows), ('T11_PARETO_R10.csv', Prows),
                   ('T11s_PARETO_R10_step10_anchor_sensitivity.csv', Psrows), ('T12_AA_PAIRS.csv', AArows)):
    write(name, rows)
summary = []
for key, g in (('primary_step12_anchors', G), ('sensitivity_step10_anchors', Gs)):
    summary.append({**tag('step12'), 'universe': key, 'best': g['best'], 'best_CML_ms': g['best_CML_ms'], 'best_hbench': g['best_hbench'],
                    'best_hbench_rank_R4': g['best_hbench_rank_R4'], 'regret_pct': g['regret_pct'],
                    'QCR_diff_pp': g['QCR_diff_hbench_minus_best_pp'], 'tie_set': ' '.join(g['tie_set']),
                    'Ibest_strict': g['Ibest_strict'], 'Ibest_AA': g['Ibest_AA'], 'Inear': g['Inear'], 'rank1_tied': g['rank1_tied'],
                    'top3': g['top3'], 'pareto_strict': ' '.join(g['R10']['pareto_strict']), 'pareto_tolerance': ' '.join(g['R10']['pareto_tolerance']),
                    'retention_strict': g['R10']['retention_strict'], 'retention_tolerance': g['R10']['retention_tolerance'],
                    'pareto2_strict': ' '.join(g['R10']['two_objective_sensitivity']['pareto_strict']),
                    'pareto2_tolerance': ' '.join(g['R10']['two_objective_sensitivity']['pareto_tolerance']),
                    'eps_read': g['R10']['eps']['read'], 'eps_storage': g['R10']['eps']['storage'], 'eps_write': g['R10']['eps']['write']})
write('T13_GLOBAL_METRICS_R9_R10.csv', summary)
(S12 / 'analysis' / 'ANALYSIS_S12.json').write_text(json.dumps(A, indent=1, default=float))
print(json.dumps({'R7': A['R7']['pass'], 'action': A['R7']['action'], 'primary': {k: G[k] for k in G if k not in ('R10',)},
                  'R10': G['R10']}, indent=1, default=float)[:6000])
