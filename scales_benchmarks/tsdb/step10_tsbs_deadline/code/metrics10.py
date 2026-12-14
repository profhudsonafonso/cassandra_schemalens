"""Censored-deadline metrics (TSBS-DL-1.0) and repetition-level inference (D12).

Pre-declared policy (frozen in PROTOCOL_TSBS_DL_FREEZE.json before S2):
  * N = submitted timed queries; QCR = 100 * completed_correct / N; TR = 100 * timeout / N; ER = 100 * error / N;
    IR = 100 * incorrect / N; INF = 100 * infra_failure / N.
  * CML = mean of min(t, T) over completed (correct or incorrect) and timeout observations; error / infra_failure carry
    no latency (never imputed) and are reported separately (R6).
  * Class weights: uniform over the 16 templates of a cohort (the original decision metric = mean of template means);
    pooled values are diagnostics. Capped p50/p95/p99 (nearest rank) flag `censored` when they reach T.
  * Inference: per repetition, the uniform metric; mean over the 5 repetitions with t interval; paired bootstrap over
    repetitions (B = 2000) for variant contrasts; A/A floor = 95% quantile of |ln(H1/H1-AA)| of that bootstrap.
  * R4 ordering: QCR (uniform, rounded to 0.1 pp) descending, then CML ascending. A new rule under budget, not the
    original ranking; no global regret (subset of variants, D2).
"""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

STATUSES = ('completed_correct', 'incorrect', 'timeout', 'error', 'infra_failure')
TCRIT = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447, 8: 2.365, 9: 2.306, 10: 2.262}


def nearest_rank(values, p):
    s = sorted(values)
    if not s:
        return None
    return s[min(len(s) - 1, max(0, math.ceil(len(s) * p / 100.0) - 1))]


def _rates(rows):
    n = len(rows); c = defaultdict(int)
    for r in rows:
        c[r['status']] += 1
    return n, {s: 100.0 * c[s] / n if n else None for s in STATUSES}, dict(c)


def capped(rows):
    return [r['capped_s'] for r in rows if r['status'] in ('completed_correct', 'incorrect', 'timeout')]


def cell(rows, T):
    """Metrics of one set of observations (pooled)."""
    n, rate, cnt = _rates(rows); cv = capped(rows)
    q = {f'p{p}_capped_s': nearest_rank(cv, p) for p in (50, 95, 99)}
    return {'N': n, 'QCR': rate['completed_correct'], 'TR': rate['timeout'], 'ER': rate['error'], 'IR': rate['incorrect'],
            'INF': rate['infra_failure'], 'counts': cnt, 'CML_s': float(np.mean(cv)) if cv else None,
            **q, **{f'p{p}_censored': (q[f'p{p}_capped_s'] is not None and q[f'p{p}_capped_s'] >= T) for p in (50, 95, 99)},
            'mean_completed_correct_s': (float(np.mean([r['capped_s'] for r in rows if r['status'] == 'completed_correct']))
                                         if cnt.get('completed_correct') else None)}


def uniform(rows, key_class='template'):
    """Uniform class weights: mean over classes of the per-class QCR / TR / CML."""
    by = defaultdict(list)
    for r in rows:
        by[r[key_class]].append(r)
    qcr, tr, cml, er = [], [], [], []
    for cl, rs in by.items():
        n, rate, _ = _rates(rs); cv = capped(rs)
        qcr.append(rate['completed_correct']); tr.append(rate['timeout']); er.append(rate['error'] + rate['infra_failure'])
        if cv:
            cml.append(float(np.mean(cv)))
    return {'QCR_u': float(np.mean(qcr)), 'TR_u': float(np.mean(tr)), 'ERR_u': float(np.mean(er)),
            'CML_u_s': float(np.mean(cml)) if len(cml) == len(by) else None, 'classes': len(by)}


def per_rep(rows):
    by = defaultdict(list)
    for r in rows:
        by[int(r['rep'])].append(r)
    return {rep: uniform(rs) for rep, rs in sorted(by.items())}


def t_interval(vals):
    v = np.asarray([x for x in vals if x is not None], dtype=float); n = v.size
    if n == 0:
        return None
    half = TCRIT.get(n, 1.96) * v.std(ddof=1) / math.sqrt(n) if n > 1 else float('nan')
    return {'mean': float(v.mean()), 't_lo': float(v.mean() - half), 't_hi': float(v.mean() + half), 'n': int(n)}


def rep_bootstrap(rep_metric, variants, B=2000, seed=20261204):
    """rep_metric[v][rep] -> paired bootstrap over repetitions (same resampled reps for every variant)."""
    reps = sorted(set.intersection(*[set(rep_metric[v]) for v in variants]))
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(reps), size=(B, len(reps)))
    out = {}
    for v in variants:
        arr = np.array([rep_metric[v][r] for r in reps], dtype=float)
        out[v] = arr[idx].mean(axis=1)
    return {'reps': reps, 'samples': out, 'point': {v: float(np.mean([rep_metric[v][r] for r in reps])) for v in variants}}


def ratio(boot, a, b):
    r = boot['samples'][a] / boot['samples'][b]
    lo, hi = np.quantile(r, [0.025, 0.975])
    return {'a': a, 'b': b, 'ratio': boot['point'][a] / boot['point'][b], 'ci_lo': float(lo), 'ci_hi': float(hi),
            'ln_ratio': math.log(boot['point'][a] / boot['point'][b]), 'abs_ln_q95': float(np.quantile(np.abs(np.log(r)), 0.95))}


def aa_floor(boot, a, b):
    rr = ratio(boot, a, b)
    return {'abs_ln': rr['abs_ln_q95'], 'pct': (math.exp(rr['abs_ln_q95']) - 1) * 100, 'pair': [a, b]}


def verdict(rr, floor_abs_ln):
    if rr['ci_lo'] <= 1.0 <= rr['ci_hi'] or abs(rr['ln_ratio']) < floor_abs_ln:
        return 'TIE'
    return 'A_FASTER' if rr['ratio'] < 1 else 'B_FASTER'


def r4_order(summary):
    """summary[v] = {'QCR_u', 'CML_u_s'} -> ordered list (QCR desc rounded 0.1 pp, then CML asc)."""
    return sorted(summary, key=lambda v: (-round(summary[v]['QCR_u'], 1), summary[v]['CML_u_s'] if summary[v]['CML_u_s'] is not None else float('inf')))


def kendall_tau(order_a, order_b):
    common = [x for x in order_a if x in order_b]
    pa = {v: i for i, v in enumerate(common)}; pb = {v: i for i, v in enumerate([x for x in order_b if x in common])}
    conc = disc = 0
    for i in range(len(common)):
        for j in range(i + 1, len(common)):
            a, b = common[i], common[j]
            s = (pa[a] - pa[b]) * (pb[a] - pb[b])
            conc += s > 0; disc += s < 0
    n = conc + disc
    return (conc - disc) / n if n else None
