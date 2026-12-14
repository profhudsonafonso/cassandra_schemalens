"""B1 analysis: TPCx S2 complete universe on machine B (TPCX-DL-1.1, Step 12 + reused Step 10).

    python -B harness/analysis_s2_full.py

Reads (read-only): runs/S2_campaign (Step 12), ../step10_tpcx_S2_hostB/runs/S2_campaign + analysis/AA_FLOOR.csv (Step 10),
the Step 7 capsule (S0/S1 exhaustive metrics) and Step 8 Pareto (S0/S1). Writes only analysis/.
Rules exactly as frozen in PROTOCOL_TPCX_DL_1_1_FREEZE.json (R7, R9, R10, R6). No latency is estimated or imputed (R6).
"""
from __future__ import annotations

import csv
import itertools
import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STEP = HERE.parent
TSDB = STEP.parent
S10 = TSDB / 'step10_tpcx_S2_hostB'
sys.path.insert(0, str(HERE / 'tpcx_dl'))
import dl_core as D  # noqa: E402

OUT = STEP / 'analysis'
FREEZE = json.loads((STEP / 'PROTOCOL_TPCX_DL_1_1_FREEZE.json').read_text())
CAPSULE = TSDB.parents[2] / 'inbox/capsule/schemalens_env_capsule/results_step07/analysis'
T_MS = 10000.0
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}
H1, H2, BDD, BASE = 'h_119222012d4e', 'h_3f1449e05468', 'h_bdd6bbdce69f', 'b_tpcx_logical_raw'
VIABLE = [H1, H2, 'h_6745757bf865', 'h_aba788b8e7b7', 'h_977291c72920', 'h_6276d5b68197', BDD, 'h_b4bea9150d2e', 'h_a9983e2318a9']
HBENCH = [H1, H2]  # analytic order (H1 = rank 1)
AA = [(H1, H1 + '_aa'), (BASE, BASE + '_aa')]
UNIVERSE = VIABLE + [BASE] + [a for _, a in AA]
ANCHORS = [H2, BASE]
REUSED = [H1, BDD, H1 + '_aa', BASE + '_aa']
SHORT = {H1: 'H1', H2: 'H2', BDD: 'h_bdd6', BASE: 'baseline', H1 + '_aa': 'H1-AA', BASE + '_aa': 'baseline-AA',
         'h_6745757bf865': 'h_6745', 'h_aba788b8e7b7': 'h_aba7', 'h_977291c72920': 'h_9772', 'h_6276d5b68197': 'h_6276',
         'h_b4bea9150d2e': 'h_b4be', 'h_a9983e2318a9': 'h_a998'}
META = {'protocol_version': D.PROTOCOL_VERSION, 'machine_id': 'B', 'cohort_scope': 'NA', 'deviation_ids': D.DEVIATION_IDS}
STEP10_DEV = 'D1;D2;D4;D5;D6;D7;D11;D12'


def wcsv(name, rows):
    if not rows:
        return
    rows = [{**META, **r} for r in rows]
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / name, 'w', newline='') as f:
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(rows)


def tci(x):
    x = np.asarray(x, float); n = x.size
    m, s = x.mean(), x.std(ddof=1); h = T975[n - 1] * s / math.sqrt(n)
    return float(m), float(m - h), float(m + h)


def welch(a, b):
    """95% Welch t interval for mean(a) - mean(b); df = floor(Welch-Satterthwaite) (conservative)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    va, vb = a.var(ddof=1) / a.size, b.var(ddof=1) / b.size
    se = math.sqrt(va + vb)
    df = (va + vb) ** 2 / (va ** 2 / (a.size - 1) + vb ** 2 / (b.size - 1))
    dfi = max(1, min(9, int(math.floor(df))))
    m = float(a.mean() - b.mean()); h = T975[dfi] * se
    return m, m - h, m + h, df


def signflip_p(d):
    d = np.asarray(d, float); obs = abs(d.mean()); c = 0
    for s in itertools.product((1, -1), repeat=d.size):
        c += abs((d * np.array(s)).mean()) >= obs - 1e-15
    return c / 2 ** d.size


def p95_nearest(xs):
    v = sorted(xs); return v[max(0, math.ceil(0.95 * len(v)) - 1)]


def load(rd):
    rows = list(csv.DictReader(open(rd / 'RAW_RECORDS_tpcx_dl.csv')))
    stt = json.loads((rd / 'CAMPAIGN_STATE.json').read_text())
    runs = {(int(r['rep']), r['variant']): r for r in stt['runs'].values() if r.get('status') == 'DONE' and r['window_guard']['passed']}
    by, byrun = defaultdict(list), defaultdict(list)
    for r in rows:
        by[r['variant']].append(r); byrun[(int(r['rep']), r['variant'])].append(r)
    pooled = {v: D.capped_metrics(x, T_MS) for v, x in by.items()}
    runm = {k: D.capped_metrics(x, T_MS) for k, x in byrun.items()}
    return rows, stt, runs, pooled, runm


def cell(v, src, rows, runs, pooled, runm):
    reps = sorted(k for k, vv in runm if vv == v)
    rl = [runm[(k, v)]['CML_ms'] for k in reps]
    ing = [runs[(k, v)]['ingest_seconds'] for k in reps]
    sto = [runs[(k, v)]['storage_live_bytes'] for k in reps]
    tabs = runs[(reps[0], v)]['storage_tables']
    comp = [runs[(k, v)]['window_guard']['maintenance']['compactions_measured_ks'] for k in reps]
    fl = [runs[(k, v)]['window_guard']['maintenance']['flushes_measured_ks'] for k in reps]
    st_counts = defaultdict(int)
    for r in rows:
        if r['variant'] == v:
            st_counts[r['status']] += 1
    m = pooled[v]
    return {'variant': v, 'label': SHORT[v], 'source_campaign': src, 'reps': len(reps), 'reads': m['N'],
            **{f'n_{s}': st_counts[s] for s in D.STATUSES},
            'QCR_pct': m['QCR_pct'], 'TR_pct': m['TR_pct'], 'CML_ms': m['CML_ms'],
            'p50_capped_ms': m['p50_capped_ms'], 'p95_capped_ms': m['p95_capped_ms'], 'p99_capped_ms': m['p99_capped_ms'],
            'p99_censored': m['p99_censored'], 'run_CML': rl, 'CML_rep_cv_pct': float(np.std(rl, ddof=1) / np.mean(rl) * 100),
            'ingest_seconds_mean': float(np.mean(ing)), 'ingest_seconds_cv': st.pstdev(ing) / st.mean(ing), 'ingest_seconds': ing,
            'events_per_second_mean': float(np.mean([runs[(k, v)]['events_per_second'] for k in reps])),
            'storage_live_bytes_mean': float(np.mean(sto)), 'tables': ';'.join(sorted(tabs)),
            'partitions_total': sum(t['number_of_partitions'] for t in tabs.values()),
            'partition_max_bytes': max(t['compacted_partition_max_bytes'] for t in tabs.values()),
            'compactions_measured_ks_total': sum(comp), 'runs_with_compaction': sum(c > 0 for c in comp), 'flushes_measured_ks_total': sum(fl),
            'restore_hash_identical_all': all(runs[(k, v)]['restore_hash_identical'] for k in reps),
            'audit_all_pass': all(str(runs[(k, v)]['audit']['status']).startswith('PASS') for k in reps)}


def pareto(space, eps=None):
    O = ('read', 'storage', 'write')
    if eps is None:
        dom = lambda a, b: all(a[o] <= b[o] for o in O) and any(a[o] < b[o] for o in O)  # noqa: E731
    else:
        dom = lambda a, b: all(a[o] <= b[o] * (1 + eps[o]) for o in O) and any(a[o] * (1 + eps[o]) < b[o] for o in O)  # noqa: E731
    return sorted(v for v in space if not any(dom(space[u], space[v]) for u in space if u != v))


def universe_metrics(U, tieinfo_fn, floor_pct, label):
    """U: {variant: cell}; evaluated over the 9 viable deployments (R9/R10)."""
    order = sorted(VIABLE, key=lambda v: (-U[v]['QCR_pct'], U[v]['CML_ms']))
    best = order[0]
    hb_best = sorted(HBENCH, key=lambda v: (-U[v]['QCR_pct'], U[v]['CML_ms']))[0]
    ties, tie_rows = {best}, []
    for v in order[1:]:
        r = tieinfo_fn(v, best); tie_rows.append(r)
        if r['tie']:
            ties.add(v)
    regret = U[hb_best]['CML_ms'] / U[best]['CML_ms'] - 1
    space = {v: {'read': U[v]['CML_ms'], 'storage': U[v]['storage_live_bytes_mean'], 'write': U[v]['ingest_seconds_mean']} for v in VIABLE}
    eps = {'read': floor_pct / 100, 'storage': 0.02, 'write': p95_nearest([U[v]['ingest_seconds_cv'] for v in VIABLE])}
    ps, pt = pareto(space), pareto(space, eps)
    return {'label': label, 'ranking_R4': order, 'best': best, 'best_CML_ms': U[best]['CML_ms'], 'best_source': U[best]['source_campaign'],
            'hbench_best': hb_best, 'hbench_best_CML_ms': U[hb_best]['CML_ms'], 'QCR_diff_pct': U[best]['QCR_pct'] - U[hb_best]['QCR_pct'],
            'regret': regret, 'Ibest_strict': best in HBENCH, 'Ibest_AA': bool(set(HBENCH) & ties),
            'Inear_5pct': any(U[h]['CML_ms'] <= U[best]['CML_ms'] * 1.05 for h in HBENCH), 'rank1_tied': H1 in ties,
            'top3': bool(set(HBENCH) & set(order[:3])), 'tie_set': sorted(ties, key=order.index), 'tie_tests': tie_rows,
            'pareto_strict': ps, 'pareto_strict_retention': len(set(ps) & set(HBENCH)) / len(ps),
            'pareto_tol': pt, 'pareto_tol_retention': len(set(pt) & set(HBENCH)) / len(pt), 'eps': eps, 'space': space,
            'hbench_in_pareto_strict': sorted(set(ps) & set(HBENCH)), 'hbench_in_pareto_tol': sorted(set(pt) & set(HBENCH))}


def main():
    OUT.mkdir(exist_ok=True)
    r12, st12, runs12, p12, rm12 = load(STEP / 'runs/S2_campaign')
    r10, st10, runs10, p10, rm10 = load(S10 / 'runs/S2_campaign')
    floor10 = next(float(r['floor_B_pct']) for r in csv.DictReader(open(S10 / 'analysis/AA_FLOOR.csv')) if r['scale'] == 'S2')
    assert st12['status'] == 'COMPLETE' and st12['freeze_sha256'] == FREEZE_SHA, (st12['status'], st12['freeze_sha256'])
    # ---------------- R7
    ref = FREEZE['R7']['reference']['S2']
    thr = max(ref['aa_floor_pct'], 3.0)
    r7 = []
    for a in ANCHORS:
        new, old = p12[a]['CML_ms'], ref['CML_ms'][a]
        ratio = new / old
        r7.append({'anchor': a, 'label': SHORT[a], 'CML_step12_ms': new, 'CML_step10_ms': old, 'ratio': ratio,
                   'deviation_pct': (ratio - 1) * 100, 'threshold_pct': thr, 'passed': abs(ratio - 1) * 100 <= thr,
                   'step12_rep_CML': [rm12[(k, a)]['CML_ms'] for k in range(1, 6)], 'step10_rep_CML': [rm10[(k, a)]['CML_ms'] for k in range(1, 6)]})
    r7_pass = all(x['passed'] for x in r7)
    # ---------------- cells
    cells12 = {v: cell(v, 'step12', r12, runs12, p12, rm12) for v in p12}
    cells10 = {v: cell(v, 'step10', r10, runs10, p10, rm10) for v in p10}
    U = {v: cells12.get(v) or cells10[v] for v in UNIVERSE}            # primary: anchors from Step 12 (freeze)
    U_s10 = {**U, **{a: cells10[a] for a in ANCHORS}}                  # sensitivity: anchors from Step 10

    def tie_fn(Uc):
        def f(v, best):
            a, b = Uc[v], Uc[best]
            if a['source_campaign'] == b['source_campaign']:
                d = [math.log(x / y) for x, y in zip(a['run_CML'], b['run_CML'])]
                m, lo, hi = tci(d); method, df = 'paired t by repetition (same campaign)', len(d) - 1
            else:
                m, lo, hi, df = welch(np.log(a['run_CML']), np.log(b['run_CML'])); method = 'Welch t on ln run-CML (different campaigns)'
            return {'variant': v, 'label': SHORT[v], 'vs_best': best, 'source': a['source_campaign'], 'best_source': b['source_campaign'],
                    'method': method, 'df': df, 'ratio': math.exp(m), 'ci95_lo': math.exp(lo), 'ci95_hi': math.exp(hi), 'tie': lo <= 0 <= hi}
        return f
    M = universe_metrics(U, tie_fn(U), floor10, 'primary (anchors from Step 12)')
    M_s10 = universe_metrics(U_s10, tie_fn(U_s10), floor10, 'sensitivity (anchors from Step 10)')
    # descriptive bridge sensitivity: Step 10 cells rescaled by each anchor's Step12/Step10 ratio (not a frozen rule)
    bridges = {}
    for x in r7:
        Ub = {v: dict(c) for v, c in U.items()}
        for v in REUSED:
            Ub[v]['CML_ms'] = cells10[v]['CML_ms'] * x['ratio']
            Ub[v]['run_CML'] = [c * x['ratio'] for c in cells10[v]['run_CML']]
        mb = universe_metrics(Ub, tie_fn(Ub), floor10, f'descriptive bridge by {x["label"]} ratio {x["ratio"]:.4f}')
        bridges[x['label']] = {k: mb[k] for k in ('best', 'best_CML_ms', 'hbench_best', 'regret', 'Ibest_strict', 'Ibest_AA', 'Inear_5pct',
                                                   'rank1_tied', 'top3', 'tie_set', 'ranking_R4')}
    # ---------------- within-campaign rep-level inference (Step 12, D12) vs baseline and vs H2
    infer = []
    for v in cells12:
        for ref_v in (BASE, H2):
            if v == ref_v:
                continue
            d = [math.log(rm12[(k, v)]['CML_ms'] / rm12[(k, ref_v)]['CML_ms']) for k in range(1, 6)]
            m, lo, hi = tci(d)
            infer.append({'source_campaign': 'step12', 'comparison': f'{SHORT[v]} vs {SHORT[ref_v]}', 'mean_ratio': math.exp(m),
                          'ci95_lo': math.exp(lo), 'ci95_hi': math.exp(hi), 'reps_faster': sum(x < 0 for x in d), 'signflip_p_exact': signflip_p(d)})
    # anchors Step 12 vs Step 10 (Welch, descriptive)
    for a in ANCHORS:
        m, lo, hi, df = welch(np.log(cells12[a]['run_CML']), np.log(cells10[a]['run_CML']))
        infer.append({'source_campaign': 'step12 vs step10', 'comparison': f'{SHORT[a]} step12 vs step10 (Welch)', 'mean_ratio': math.exp(m),
                      'ci95_lo': math.exp(lo), 'ci95_hi': math.exp(hi), 'reps_faster': None, 'signflip_p_exact': None})
    # ---------------- order position (Step 12)
    pos = []
    for p in range(1, 9):
        x = [math.log(rm12[k]['CML_ms'] / np.mean([rm12[(j, k[1])]['CML_ms'] for j in range(1, 6)])) for k in rm12 if runs12[k]['pos'] == p]
        m, lo, hi = tci(x)
        pos.append({'source_campaign': 'step12', 'order_position': p, 'n_runs': len(x), 'mean_ratio_to_variant_mean': math.exp(m),
                    'ci95_lo': math.exp(lo), 'ci95_hi': math.exp(hi)})
    # ---------------- Step 7 / Step 8 / Step 10 comparisons
    s7 = json.loads((CAPSULE / 'METHOD_METRICS_BY_SCALE.json').read_text())['tpcx']
    nf = {r['scale']: r for r in csv.DictReader(open(TSDB / 'step08_final_analysis/pareto_analysis/NOISE_AWARE_FRONTIER.csv')) if r['scenario'] == 'tpcx'}
    comp = []
    for sc in ('S0', 'S1'):
        e = s7[sc]
        comp.append({'scale': sc, 'source': 'Step 7 exhaustive (A, protocol v1, mean latency, A/A floor tie)', 'universe': e['space_size'],
                     'best': SHORT.get(e['measured_best'], e['measured_best']), 'regret': e['regret'], 'Ibest_strict': e['regret'] == 0,
                     'Ibest_AA': bool(set(HBENCH) & set(e['tied_with_best'])), 'Inear_5pct': e['near_best_5pct'], 'rank1_tied': e['top1_within_noise'],
                     'top3': e['top3'], 'pareto_strict_retention': e['pareto_retention'],
                     'pareto_tol_retention': float(nf[sc]['noise_aware_retention']) if sc in nf else None,
                     'tie_set': ';'.join(SHORT.get(x, x) for x in e['tied_with_best']), 'floor_pct': e['noise_floor_pct']})
    for lab, mm in (('Step 12 S2 primary (B, TPCX-DL-1.1, CML, rep-level tie)', M), ('Step 12 S2 sensitivity: anchors from Step 10', M_s10)):
        comp.append({'scale': 'S2', 'source': lab, 'universe': 9, 'best': SHORT[mm['best']], 'regret': mm['regret'], 'Ibest_strict': mm['Ibest_strict'],
                     'Ibest_AA': mm['Ibest_AA'], 'Inear_5pct': mm['Inear_5pct'], 'rank1_tied': mm['rank1_tied'], 'top3': mm['top3'],
                     'pareto_strict_retention': mm['pareto_strict_retention'], 'pareto_tol_retention': mm['pareto_tol_retention'],
                     'tie_set': ';'.join(SHORT[x] for x in mm['tie_set']), 'floor_pct': floor10})
    s10_rank = sorted([H1, H2, BDD, BASE], key=lambda v: (-cells10[v]['QCR_pct'], cells10[v]['CML_ms']))
    comp.append({'scale': 'S2', 'source': 'Step 10 subset (B, TPCX-DL-1.0, 4 ranked; no global regret, D2)', 'universe': 4,
                 'best': SHORT[s10_rank[0]], 'regret': None, 'Ibest_strict': None, 'Ibest_AA': None, 'Inear_5pct': None, 'rank1_tied': None,
                 'top3': None, 'pareto_strict_retention': None, 'pareto_tol_retention': None,
                 'tie_set': ' > '.join(SHORT[v] for v in s10_rank), 'floor_pct': floor10})
    # ---------------- write
    urows = []
    for v in UNIVERSE:
        c = U[v]
        urows.append({**{k: c[k] for k in c if k not in ('run_CML', 'ingest_seconds')},
                      'protocol_version_source': 'TPCX-DL-1.1' if c['source_campaign'] == 'step12' else 'TPCX-DL-1.0',
                      'deviation_ids_source': D.DEVIATION_IDS if c['source_campaign'] == 'step12' else STEP10_DEV,
                      'role': 'viable' if v in VIABLE else ('external reference' if v == BASE else 'A/A replica (noise floor only)'),
                      'in_HBench': v in HBENCH, 'R4_position': M['ranking_R4'].index(v) + 1 if v in VIABLE else None,
                      'CML_over_best': c['CML_ms'] / M['best_CML_ms'], 'in_tie_set': v in M['tie_set'],
                      'pareto_strict': v in M['pareto_strict'], 'pareto_tol': v in M['pareto_tol'],
                      'run_CML_ms': ';'.join(f'{x:.3f}' for x in c['run_CML'])})
    for a in ANCHORS:
        c = cells10[a]
        urows.append({**{k: c[k] for k in c if k not in ('run_CML', 'ingest_seconds')}, 'protocol_version_source': 'TPCX-DL-1.0',
                      'deviation_ids_source': STEP10_DEV, 'role': 'anchor, Step 10 value (sensitivity only)', 'in_HBench': a in HBENCH,
                      'R4_position': None, 'CML_over_best': c['CML_ms'] / M['best_CML_ms'], 'in_tie_set': None, 'pareto_strict': None, 'pareto_tol': None,
                      'run_CML_ms': ';'.join(f'{x:.3f}' for x in c['run_CML'])})
    wcsv('UNIVERSE_S2.csv', urows)
    wcsv('R7_ANCHORS.csv', [{**{k: x[k] for k in x if not k.endswith('rep_CML')}, 'source_campaign': 'step12 vs step10'} for x in r7])
    wcsv('TIE_TESTS_S2.csv', [{**t, 'analysis': lab} for lab, mm in (('primary', M), ('sensitivity_step10_anchors', M_s10)) for t in mm['tie_tests']])
    wcsv('REP_LEVEL_INFERENCE_STEP12.csv', infer)
    wcsv('ORDER_POSITION_EFFECT_STEP12.csv', pos)
    wcsv('COMPARISON_STEP7_STEP10.csv', comp)
    wcsv('PARETO_S2.csv', [{'analysis': lab, 'variant': v, 'label': SHORT[v], 'in_HBench': v in HBENCH, **mm['space'][v],
                            'pareto_strict': v in mm['pareto_strict'], 'pareto_tol': v in mm['pareto_tol'],
                            'eps_read': mm['eps']['read'], 'eps_storage': mm['eps']['storage'], 'eps_write': mm['eps']['write']}
                           for lab, mm in (('primary', M), ('sensitivity_step10_anchors', M_s10)) for v in VIABLE])
    clean = lambda mm: {k: v for k, v in mm.items() if k not in ('space', 'tie_tests')}  # noqa: E731
    res = {**META, 'source_campaign': 'step12+step10', 'freeze_sha256': FREEZE_SHA, 'campaign_status': st12['status'],
           'campaign_window_utc': [st12['created_utc'], st12['finished_utc']], 'aa_floor_S2_step10_pct': floor10,
           'R7': {'threshold_pct': thr, 'anchors': r7, 'both_pass': r7_pass,
                  'action': 'reuse Step 10 H1, h_bdd6, H1-AA, baseline-AA' if r7_pass else 'REMEASURE (B0-5)'},
           'primary': clean(M), 'sensitivity_step10_anchors': clean(M_s10), 'descriptive_anchor_bridges': bridges,
           'statuses_step12': {s: sum(1 for r in r12 if r['status'] == s) for s in D.STATUSES},
           'runs_step12': len(runs12), 'runs_with_compaction_step12': sum(r['window_guard']['maintenance']['compactions_measured_ks'] > 0 for r in runs12.values()),
           'restarts_step12': st12.get('restarts'), 'p3': st12.get('p3'),
           'note': 'R6: no latency estimated or imputed. Global metrics over the 9 viable deployments; baseline is the external reference; A/A replicas only give the noise floor.'}
    (OUT / 'ANALYSIS_S2_FULL.json').write_text(json.dumps(res, indent=1, default=str) + '\n')
    print(json.dumps({k: res[k] for k in ('R7', 'primary', 'sensitivity_step10_anchors', 'descriptive_anchor_bridges')}, indent=1, default=str)[:9000])


FREEZE_SHA = (STEP / 'PROTOCOL_TPCX_DL_1_1_FREEZE.sha256').read_text().split()[0]

if __name__ == '__main__':
    main()
