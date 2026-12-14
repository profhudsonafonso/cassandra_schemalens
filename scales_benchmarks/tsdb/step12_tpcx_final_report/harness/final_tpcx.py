"""Step 12 B3: TPCx final analysis, S2 (machine B) and S3 (machine D), complete universe, TPCX-DL-1.1.

    python -B harness/final_tpcx.py

Independent recomputation of both cells from the raw records with the same functions used for the B1 S2 analysis
(step12_tpcx_S2_full_hostB/harness/analysis_s2_full.py), as frozen in PROTOCOL_TPCX_DL_1_1_FREEZE.json (R7, R9, R10, R6).
Inputs (read-only): B Step 12 + Step 10 S2 runs; D Step 12 S3 package (inputs/hostD, SHA256SUMS verified) and D Step 10 S3
raw records (inputs/hostD_step10_S3, sha256 equal to the files on D); Step 7 capsule; Step 8 Pareto. Writes only analysis/.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FR = HERE.parent
TSDB = FR.parent
sys.path.insert(0, str(TSDB / 'step12_tpcx_S2_full_hostB/harness'))
import analysis_s2_full as A  # noqa: E402

OUT = FR / 'analysis'
CELLS = {
    'S2': {'machine': 'B', 'step12': TSDB / 'step12_tpcx_S2_full_hostB/runs/S2_campaign', 'step10': TSDB / 'step10_tpcx_S2_hostB/runs/S2_campaign',
           'floor': A.FREEZE['R7']['reference']['S2']['aa_floor_pct']},
    'S3': {'machine': 'D', 'step12': FR / 'inputs/hostD/step12_tpcx_S3_full_hostD/runs/S3_campaign', 'step10': FR / 'inputs/hostD_step10_S3',
           'floor': A.FREEZE['R7']['reference']['S3']['aa_floor_pct']},
}
S = A.SHORT
META = {'protocol_version': 'TPCX-DL-1.1', 'cohort_scope': 'NA', 'deviation_ids': A.D.DEVIATION_IDS}


def wcsv(name, rows):
    rows = [{**META, **r} for r in rows]
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / name, 'w', newline='') as f:
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(rows)


def tie_fn(U):
    def f(v, best):
        a, b = U[v], U[best]
        if a['source_campaign'] == b['source_campaign']:
            d = [math.log(x / y) for x, y in zip(a['run_CML'], b['run_CML'])]
            m, lo, hi = A.tci(d); method, df = 'paired', len(d) - 1
        else:
            m, lo, hi, df = A.welch(np.log(a['run_CML']), np.log(b['run_CML'])); method = 'Welch'
        return {'variant': v, 'label': S[v], 'vs_best': S[best], 'method': method, 'df': round(df, 2), 'ratio': math.exp(m),
                'ci95_lo': math.exp(lo), 'ci95_hi': math.exp(hi), 'tie': lo <= 0 <= hi}
    return f


def pareto2(U, floor):
    sp = {v: {'read': U[v]['CML_ms'], 'storage': U[v]['storage_live_bytes_mean']} for v in A.VIABLE}
    eps = {'read': floor / 100, 'storage': 0.02}
    O = ('read', 'storage')
    sd = lambda a, b: all(a[o] <= b[o] for o in O) and any(a[o] < b[o] for o in O)  # noqa: E731
    td = lambda a, b: all(a[o] <= b[o] * (1 + eps[o]) for o in O) and any(a[o] * (1 + eps[o]) < b[o] for o in O)  # noqa: E731
    ps = sorted(v for v in sp if not any(sd(sp[u], sp[v]) for u in sp if u != v))
    pt = sorted(v for v in sp if not any(td(sp[u], sp[v]) for u in sp if u != v))
    return {'strict': ps, 'strict_retention': len(set(ps) & set(A.HBENCH)) / len(ps), 'tol': pt, 'tol_retention': len(set(pt) & set(A.HBENCH)) / len(pt)}


def main():
    OUT.mkdir(exist_ok=True)
    res, urows, ties, r7rows, par = {}, [], [], [], []
    for sc, c in CELLS.items():
        r12, st12, runs12, p12, rm12 = A.load(c['step12'])
        r10, st10, runs10, p10, rm10 = A.load(c['step10'])
        assert st12['status'] == 'COMPLETE' and st12['freeze_sha256'] == A.FREEZE_SHA, (sc, st12['status'])
        c12 = {v: A.cell(v, 'step12', r12, runs12, p12, rm12) for v in p12}
        c10 = {v: A.cell(v, 'step10', r10, runs10, p10, rm10) for v in p10}
        ref = A.FREEZE['R7']['reference'][sc]; thr = max(ref['aa_floor_pct'], 3.0)
        r7 = []
        for a in A.ANCHORS:
            ratio = c12[a]['CML_ms'] / ref['CML_ms'][a]
            m, lo, hi, df = A.welch(np.log(c12[a]['run_CML']), np.log(c10[a]['run_CML']))
            r7.append({'scale': sc, 'machine_id': c['machine'], 'anchor': S[a], 'CML_step12_ms': c12[a]['CML_ms'], 'CML_step10_ms': ref['CML_ms'][a],
                       'ratio': ratio, 'deviation_pct': (ratio - 1) * 100, 'threshold_pct': thr, 'passed': abs(ratio - 1) * 100 <= thr,
                       'welch_ratio': math.exp(m), 'welch_ci95_lo': math.exp(lo), 'welch_ci95_hi': math.exp(hi)})
        r7rows += r7
        U = {v: c12.get(v) or c10[v] for v in A.UNIVERSE}
        Us = {**U, **{a: c10[a] for a in A.ANCHORS}}
        M = A.universe_metrics(U, tie_fn(U), c['floor'], 'primary')
        Ms = A.universe_metrics(Us, tie_fn(Us), c['floor'], 'sensitivity_step10_anchors')
        P2, P2s = pareto2(U, c['floor']), pareto2(Us, c['floor'])
        for lab, mm in (('primary', M), ('sensitivity_step10_anchors', Ms)):
            ties += [{'scale': sc, 'machine_id': c['machine'], 'analysis': lab, **t} for t in mm['tie_tests']]
            par += [{'scale': sc, 'machine_id': c['machine'], 'analysis': lab, 'variant': S[v], 'in_HBench': v in A.HBENCH, **mm['space'][v],
                     'pareto_strict': v in mm['pareto_strict'], 'pareto_tol': v in mm['pareto_tol'], **{f'eps_{k}': x for k, x in mm['eps'].items()}}
                    for v in A.VIABLE]
        for v in A.UNIVERSE:
            u = U[v]
            urows.append({'scale': sc, 'machine_id': c['machine'], 'variant': v, 'label': S[v], 'source_campaign': u['source_campaign'],
                          'role': 'viable' if v in A.VIABLE else ('external reference' if v == A.BASE else 'A/A replica'),
                          'in_HBench': v in A.HBENCH, 'R4_position': M['ranking_R4'].index(v) + 1 if v in A.VIABLE else '',
                          'QCR_pct': u['QCR_pct'], 'TR_pct': u['TR_pct'], 'CML_ms': u['CML_ms'], 'CML_over_best': u['CML_ms'] / M['best_CML_ms'],
                          'p95_capped_ms': u['p95_capped_ms'], 'p99_capped_ms': u['p99_capped_ms'], 'CML_rep_cv_pct': u['CML_rep_cv_pct'],
                          'ingest_seconds_mean': u['ingest_seconds_mean'], 'events_per_second_mean': u['events_per_second_mean'],
                          'storage_live_MB': u['storage_live_bytes_mean'] / 1e6, 'partition_max_MB': u['partition_max_bytes'] / 1e6,
                          'partitions_total': u['partitions_total'], 'tables': u['tables'], 'compactions_total': u['compactions_measured_ks_total'],
                          'runs_with_compaction': u['runs_with_compaction'], 'in_tie_set': v in M['tie_set'] if v in A.VIABLE else '',
                          'pareto_strict': v in M['pareto_strict'] if v in A.VIABLE else '', 'pareto_tol': v in M['pareto_tol'] if v in A.VIABLE else ''})
        clean = lambda mm: {k: x for k, x in mm.items() if k not in ('space', 'tie_tests')}  # noqa: E731
        res[sc] = {'machine_id': c['machine'], 'aa_floor_pct': c['floor'], 'R7': r7, 'R7_both_pass': all(x['passed'] for x in r7),
                   'primary': clean(M), 'sensitivity_step10_anchors': clean(Ms), 'pareto_2obj_primary': P2, 'pareto_2obj_sensitivity': P2s,
                   'campaign_utc': [st12['created_utc'], st12['finished_utc']], 'runs': len(runs12),
                   'statuses': {s: sum(1 for r in r12 if r['status'] == s) for s in A.D.STATUSES},
                   'restore_identical_all': all(r['restore_hash_identical'] for r in runs12.values()),
                   'runs_with_compaction': sum(r['window_guard']['maintenance']['compactions_measured_ks'] > 0 for r in runs12.values())}
    wcsv('T1_UNIVERSE_S2_S3.csv', urows); wcsv('T2_R7_ANCHORS.csv', r7rows); wcsv('T3_TIE_TESTS.csv', ties); wcsv('T4_PARETO.csv', par)
    summ = []
    for sc, r in res.items():
        for lab in ('primary', 'sensitivity_step10_anchors'):
            m = r[lab]
            summ.append({'scale': sc, 'machine_id': r['machine_id'], 'analysis': lab, 'universe': 9, 'hbench': 2, 'best': S[m['best']],
                         'best_CML_ms': m['best_CML_ms'], 'hbench_best': S[m['hbench_best']], 'regret_pct': m['regret'] * 100,
                         'QCR_diff_pp': m['QCR_diff_pct'], 'Ibest_strict': m['Ibest_strict'], 'Ibest_AA': m['Ibest_AA'], 'Inear_5pct': m['Inear_5pct'],
                         'rank1_tied': m['rank1_tied'], 'top3': m['top3'], 'tie_set': ';'.join(S[x] for x in m['tie_set']),
                         'pareto_strict': ';'.join(S[x] for x in m['pareto_strict']), 'pareto_strict_retention': m['pareto_strict_retention'],
                         'pareto_tol': ';'.join(S[x] for x in m['pareto_tol']), 'pareto_tol_retention': m['pareto_tol_retention'],
                         'eps_read': m['eps']['read'], 'eps_write': m['eps']['write'], 'aa_floor_pct': r['aa_floor_pct']})
    wcsv('T5_METHOD_METRICS_S2_S3.csv', summ)
    (OUT / 'FINAL_TPCX_ANALYSIS.json').write_text(json.dumps({**META, 'freeze_sha256': A.FREEZE_SHA, 'cells': res}, indent=1, default=str) + '\n')
    for r in summ:
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k not in ('eps_read',)})
    for sc in res:
        print(sc, '2obj', res[sc]['pareto_2obj_primary'], res[sc]['R7'][0]['deviation_pct'], res[sc]['R7'][1]['deviation_pct'])


if __name__ == '__main__':
    main()
