"""Step 8 preservation-metrics audit: independent recomputation from the complete Step 7 measurement universes.

    python preservation8.py
Definitions (kept distinct):
  DSR  (Design-Space Reduction)        = 1 - |HBench| / |H|                       (structural; says nothing about performance)
  strict_best_inclusion                = measured best (lowest decision metric) is a member of HBench
  analytical_rank1_accuracy            = HBench rank 1 (selector order) IS the measured best
  noise_equivalent_best_inclusion      = some HBench member is statistically tied with the best (A/A tie set of Step 7)
  rank1_within_noise                   = HBench rank 1 is tied with the best
  top3_preservation                    = best in HBench[:3] or HBench[:3] intersects the tie set   (Step 4/7 definition)
  near_best_5pct                       = some HBench member within 5% of the best
  regret                               = best HBench latency / best viable latency - 1
  pareto_retention                     = |strict measured Pareto front intersect HBench| / |front|
  kendall_tau_selector_vs_measured     = tau between selector score and measured decision metric (whole viable space)
  DStR (Decision Stability Rate)       = fraction of {analytical rank-1, rank-1 within noise, top-3, near-best} unchanged S0 -> Sk
Step 7's column `top1_strict` (method_eval) is ANALYTICAL RANK-1 ACCURACY, not strict best inclusion; this audit reports both.
"""
from __future__ import annotations

import csv
import itertools
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP8 = HERE.parent
REPO = STEP8.parents[2]
S7 = REPO / 'scales_benchmarks/tsdb/step07_performance'
sys.path.insert(0, str(STEP8 / 'pareto_analysis'))
import pareto8 as P8  # noqa: E402


def tau(x, y):
    pairs = list(itertools.combinations(range(len(x)), 2)); c = d = 0
    for i, j in pairs:
        s = (x[i] - x[j]) * (y[i] - y[j]); c += s > 0; d += s < 0
    tx = sum(1 for i, j in pairs if x[i] == x[j]); ty = sum(1 for i, j in pairs if y[i] == y[j])
    den = math.sqrt((len(pairs) - tx) * (len(pairs) - ty))
    return (c - d) / den if den else None


def selector_scores(b, labels):
    if b == 'iot':
        v3 = json.loads((REPO / 'iot_benchmark/v3_unified/PREREGISTRATION_V3.json').read_text()); inv = {lab: d for d, lab in v3['v3_to_v2_variant'].items()}
        tb = json.loads((REPO / 'iot_benchmark/v3_unified/prebenchmark/11_selection_trace.json').read_text())['tiebreak']
        return {l: tb[inv[l]] for l in labels}
    if b == 'tpcx':
        tb = json.loads((REPO / 'tpcx_iot/v3_unified/prebenchmark/11_selection_trace.json').read_text())['tiebreak']
        return {l: tb[l] for l in labels}
    v3 = json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())
    tb = json.loads((REPO / 'tsbs/v3_unified/prebenchmark/11_selection_trace.json').read_text())['tiebreak']
    vid = {v['label']: v['v3_deployment_id'] for v in v3['variants'] if v['kind'] == 'cover'}
    return {l: tb[vid[l]] for l in labels}


def main():
    mm = json.loads((S7 / 'analysis/METHOD_METRICS_BY_SCALE.json').read_text())
    rows, diffs = [], []
    per = {}
    for sc in P8.scenario_data():
        sp, hb = sc['space'], sc['hbench']; read = {k: v['read'] for k, v in sp.items()}
        best = min(read, key=read.get); m7 = mm[sc['key']][sc['scale']]; tied = set(m7['tied_with_best'])
        front = P8.ME.measured_pareto(sp); ss = selector_scores(sc['benchmark'], list(sp))
        r = {'scenario': sc['key'], 'scale': sc['scale'], 'space_size': len(sp), 'hbench': ';'.join(hb), 'measured_best': best,
             'DSR_design_space_reduction': 1 - len(hb) / len(sp), 'strict_best_inclusion': best in hb,
             'analytical_rank1_accuracy': hb[0] == best, 'noise_equivalent_best_inclusion': bool(set(hb) & tied),
             'rank1_within_noise': hb[0] in tied, 'top3_preservation': best in hb[:3] or bool(set(hb[:3]) & tied),
             'near_best_5pct': any(read[h] <= read[best] * 1.05 for h in hb), 'regret': min(read[h] for h in hb) / read[best] - 1,
             'pareto_retention_strict': len(set(front) & set(hb)) / len(front),
             'kendall_tau_selector_vs_measured': tau([ss[k] for k in sp], [read[k] for k in sp]), 'tie_set_size': len(tied),
             'tie_set_source': 'Step 7 paired bootstrap tie test vs A/A floor (method_eval tied_with_best)', 'coverage': 'COMPLETE_MEASURED_UNIVERSE'}
        rows.append(r); per[(sc['key'], sc['scale'])] = r
        for mine, theirs in (('analytical_rank1_accuracy', 'top1_strict'), ('rank1_within_noise', 'top1_within_noise'), ('top3_preservation', 'top3'),
                             ('near_best_5pct', 'near_best_5pct'), ('regret', 'regret'), ('pareto_retention_strict', 'pareto_retention'),
                             ('DSR_design_space_reduction', 'reduction'), ('kendall_tau_selector_vs_measured', 'kendall_tau_score_vs_read')):
            a, b = r[mine], m7[theirs]
            same = (abs(a - b) < 1e-9) if isinstance(a, float) and isinstance(b, float) else a == b
            diffs.append({'scenario': sc['key'], 'scale': sc['scale'], 'metric_step8': mine, 'metric_step7': theirs, 'step8': a, 'step7': b, 'equal': same})
    crit = ['analytical_rank1_accuracy', 'rank1_within_noise', 'top3_preservation', 'near_best_5pct']
    dstr = []
    for (k, s), r in per.items():
        if s != 'S0' and (k, 'S0') in per:
            a = per[(k, 'S0')]
            dstr.append({'scenario': k, 'pair': f'S0->{s}', 'DStR': sum(a[c] == r[c] for c in crit) / len(crit), 'criteria': ','.join(crit),
                         'strict_best_inclusion_S0': a['strict_best_inclusion'], f'strict_best_inclusion_{s}': r['strict_best_inclusion']})
    for name, data in (('PRESERVATION_AUDIT.csv', rows), ('STEP7_METRIC_CONSISTENCY.csv', diffs), ('DSTR_AUDIT.csv', dstr)):
        keys = []
        for x in data:
            keys += [k for k in x if k not in keys]
        with (HERE / name).open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(data)
    (HERE / 'TERMINOLOGY_AUDIT.json').write_text(json.dumps({
        'finding': "Step 7 report labels method_eval 'top1_strict' as 'Top-1 estrito'; it is analytical rank-1 accuracy (HBench rank 1 == measured best). "
                   'Strict best inclusion (measured best in HBench) is a different metric and is reported here separately.',
        'consistent_with_step7': all(d['equal'] for d in diffs),
        'strict_best_inclusion': {f"{r['scenario']} {r['scale']}": r['strict_best_inclusion'] for r in rows},
        'analytical_rank1_accuracy': {f"{r['scenario']} {r['scale']}": r['analytical_rank1_accuracy'] for r in rows}}, indent=2) + '\n')
    print('PRESERVATION8 consistent with Step 7:', all(d['equal'] for d in diffs))
    for r in rows:
        print(r['scenario'], r['scale'], 'incl', r['strict_best_inclusion'], 'rank1', r['analytical_rank1_accuracy'], 'noise-incl', r['noise_equivalent_best_inclusion'],
              'regret', round(r['regret'], 4), 'tau', None if r['kendall_tau_selector_vs_measured'] is None else round(r['kendall_tau_selector_vs_measured'], 3))


if __name__ == '__main__':
    main()
