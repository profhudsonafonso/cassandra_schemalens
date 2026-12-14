"""Step 8D Task D - complementary preservation indicators, analytical rank-1 regret and selector-ranking provenance (offline).

    python preservation8d.py -> PRESERVATION_COMPLEMENTARY.csv, ANALYTICAL_RANK1_REGRET.csv, TPCX_S1_CASE.csv,
                                 SELECTOR_ORDER_TAU.csv, PROVENANCE_CHECKS.json
Historical DSR / DStR / tie sets are reused unchanged (Step 7 METHOD_METRICS_BY_SCALE.json, Step 8 PRESERVATION_AUDIT.csv).
Complementary indicators are descriptive and computed ONLY over measured scales (S0-S3 IoT; S0-S1 TPCx and TSBS).
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TS = HERE.parents[1]
REPO = TS.parents[1]
S7, S8 = TS / 'step07_performance', TS / 'step08_final_analysis'
sys.path.insert(0, str(S8 / 'pareto_analysis'))
_s = importlib.util.spec_from_file_location('preservation8', S8 / 'statistical_analysis/preservation8.py')
PR = importlib.util.module_from_spec(_s); _s.loader.exec_module(PR)
P8 = PR.P8
BENCH_DIR = {'iot': 'iot_benchmark', 'tpcx': 'tpcx_iot', 'tsbs': 'tsbs'}


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def v3_maps(b):
    """label -> V3 deployment id, and the analytical Pareto front (labels) of the frozen selection trace."""
    d = REPO / BENCH_DIR[b] / 'v3_unified'
    t = json.loads((d / 'prebenchmark/11_selection_trace.json').read_text()); p = json.loads((d / 'PREREGISTRATION_V3.json').read_text())
    if b == 'iot':
        lab = {v2: v3 for v3, v2 in p['v3_to_v2_variant'].items()}
    elif b == 'tpcx':
        lab = {k: k for k in t['tiebreak']}
    else:
        lab = {v['label']: v['v3_deployment_id'] for v in p['variants'] if v['kind'] == 'cover'}
    return lab, t, p


def main():
    mm = json.loads((S7 / 'analysis/METHOD_METRICS_BY_SCALE.json').read_text())
    hist = {(r['scenario'], r['scale']): r for r in rcsv(S8 / 'statistical_analysis/PRESERVATION_AUDIT.csv')}
    perf = {(r['benchmark'], r['scale'], r['variant']): r for r in rcsv(S7 / 'analysis/PERFORMANCE_BY_SCALE.csv')}
    per, reg, taus, checks = {}, [], [], {}
    for sc in P8.scenario_data():
        key, s, b = sc['key'], sc['scale'], sc['benchmark']
        sp, hb = sc['space'], sc['hbench']; read = {k: v['read'] for k, v in sp.items()}
        best = min(read, key=read.get); tied = set(mm[key][s]['tied_with_best'])
        lab, trace, prereg = v3_maps(b)
        tb = {k: trace['tiebreak'][lab[k]] for k in sp}
        front = {k for k in sp if lab[k] in trace['pareto_front']}
        # provenance checks: universe, HBench order, exclusions
        hb_v3 = [lab[h] for h in hb]
        checks[f'{key} {s}'] = {
            'space_size': len(sp), 'space_equals_complete_v3_deployments': sorted(lab[k] for k in sp) == sorted(
                json.loads((REPO / BENCH_DIR[b] / 'v3_unified/prebenchmark/06_complete_deployments.json').read_text())['complete_ids']),
            'no_baseline_or_aa_in_space': not any(k.upper().startswith(('BASELINE', 'B_')) or k.lower().endswith('_aa') for k in sp),
            'hbench_equals_preregistered_ranked': hb_v3 == list(prereg['hbench_v3_ranked']),
            'hbench_order_is_ascending_tiebreak_within_selected': hb_v3 == sorted(trace['selected'], key=lambda i: (trace['tiebreak'][i], i)),
            'top3_uses_first_three_hbench_members': hb[:3],
            'exact_ties_in_decision_metric': len(read) - len(set(read.values())),
            'exact_ties_in_tiebreak_score': len(tb) - len(set(tb.values()))}
        r1 = hb[0]; hb_best = min(hb, key=read.get)
        reg.append({'scenario': key, 'scale': s, 'analytical_rank1': r1, 'analytical_rank1_read_ms': read[r1], 'measured_best': best,
                    'measured_best_read_ms': read[best], 'analytical_rank1_regret': read[r1] / read[best] - 1, 'empirical_hbench_best': hb_best,
                    'empirical_hbench_regret': read[hb_best] / read[best] - 1, 'rank1_in_AA_tie_set': r1 in tied,
                    'historical_regret_step7': mm[key][s]['regret'],
                    'note': 'empirical HBench regret selects the best HBench member AFTER measurement (oracle within HBench); analytical rank-1 '
                            'regret is what a user following the pre-benchmark order alone would incur'})
        # Kendall tau: historical (tiebreak score, whole space) vs complete analytical lexicographic order (front first, then tiebreak)
        order_key = {k: (0 if k in front else 1, tb[k]) for k in sp}
        ranks = {k: i for i, k in enumerate(sorted(sp, key=lambda k: (order_key[k], k)))}
        lex = PR.tau([float(0 if k in front else 1) * 1e6 + tb[k] for k in sp], [read[k] for k in sp])
        taus.append({'scenario': key, 'scale': s, 'tau_historical_tiebreak_score_vs_measured': PR.tau([tb[k] for k in sp], [read[k] for k in sp]),
                     'tau_lexicographic_front_then_tiebreak_vs_measured': lex, 'analytical_front_size': len(front),
                     'tau_within_analytical_front': PR.tau([tb[k] for k in front], [read[k] for k in front]) if len(front) >= 3 else None,
                     'label': 'historical value = correlation of the balanced_structural_tiebreak COMPONENT with the measured decision metric over '
                              'the whole viable space; the selector ranks only the analytical Pareto front (diversity selection, then tiebreak order) '
                              'and never ranks non-front deployments, so the historical tau is not the full selector ranking'})
        per[(key, s)] = {'read': read, 'best': best, 'hb': hb, 'tied': tied, 'hist': hist[(key, s)], 'tb': tb, 'front': front}
    comp = []
    for key in sorted({k for k, _ in per}):
        scales = sorted(s for k, s in per if k == key); xs = [per[(key, s)] for s in scales]
        incl = [p['best'] in p['hb'] for p in xs]; near = [p['hist']['near_best_5pct'] == 'True' for p in xs]
        aa = [bool(set(p['hb']) & p['tied']) for p in xs]; regs = [float(p['hist']['regret']) for p in xs]
        crit = ['analytical_rank1_accuracy', 'rank1_within_noise', 'top3_preservation', 'near_best_5pct']
        s0 = per[(key, 'S0')]['hist']
        persistent_false = {s: [c for c in crit if s0[c] == 'False' and per[(key, s)]['hist'][c] == 'False'] for s in scales if s != 'S0'}
        comp.append({'scenario': key, 'measured_scales': ';'.join(scales), 'n_measured_scales': len(scales),
                     'cross_scale_strict_best_preservation': sum(incl) / len(incl), 'strict_best_inclusion_by_scale': ';'.join(f'{s}:{v}' for s, v in zip(scales, incl)),
                     'cross_scale_near_best_preservation': sum(near) / len(near),
                     'cross_scale_AA_based_best_inclusion': sum(aa) / len(aa),
                     'worst_case_observed_regret': max(regs), 'worst_case_scale': scales[regs.index(max(regs))],
                     'historical_DStR_by_pair': ';'.join(f"S0->{s}:{sum(s0[c] == per[(key, s)]['hist'][c] for c in crit) / 4:.2f}" for s in scales if s != 'S0'),
                     'DStR_criteria_stable_because_persistently_false': ';'.join(f"S0->{s}:{'|'.join(v) or 'none'}" for s, v in persistent_false.items()),
                     'scope': 'descriptive; measured scales only; unmeasured scales are not imputed'})
    # TPCx S1 detailed case
    case = []
    want = ['h_119222012d4e', 'h_3f1449e05468', 'h_bdd6bbdce69f', 'b_tpcx_logical_raw']
    lab, trace, _ = v3_maps('tpcx')
    vec = {x['deployment_id']: x for x in json.loads((REPO / 'tpcx_iot/v3_unified/prebenchmark/05_deployment_vectors.json').read_text())}
    p1 = per[('tpcx', 'S1')]
    for d in want:
        row = {'deployment': d, 'role': {'h_119222012d4e': 'HBench rank 1 (analytical rank 1)', 'h_3f1449e05468': 'HBench rank 2',
                                         'h_bdd6bbdce69f': 'measured best S1 (not in HBench)', 'b_tpcx_logical_raw': 'external logical baseline (outside H)'}[d]}
        for s in ('S0', 'S1'):
            pf = perf[('tpcx', s, d)]
            row[f'read_mean_ms_{s}'] = float(pf['decision_metric_read_mean_ms']); row[f'cql_requests_per_read_{s}'] = float(pf['mean_cql_requests_per_read'])
            row[f'rows_per_read_{s}'] = float(pf['mean_rows_per_read']); row[f'ingest_events_per_s_{s}'] = float(pf['ingest_events_per_second_mean'])
        row['in_AA_tie_set_S1'] = d in p1['tied']; row['regret_vs_S1_best'] = row['read_mean_ms_S1'] / p1['read'][p1['best']] - 1
        row['tables'] = ';'.join(vec[d]['tables']) if d in vec else 'b_tpcx_logical_raw'
        row['analytical_read_cql_requests_S0'] = vec[d]['axes']['read_cql_requests'] if d in vec else 'NA (baseline not in pre-benchmark space)'
        row['analytical_logical_storage_bytes_S0'] = vec[d]['axes']['logical_storage_bytes'] if d in vec else 'NA'
        row['tiebreak_score'] = trace['tiebreak'].get(d, 'NA'); row['in_analytical_pareto_front'] = d in trace['pareto_front']
        case.append(row)
    wcsv('PRESERVATION_COMPLEMENTARY.csv', comp); wcsv('ANALYTICAL_RANK1_REGRET.csv', reg); wcsv('TPCX_S1_CASE.csv', case); wcsv('SELECTOR_ORDER_TAU.csv', taus)
    (HERE / 'PROVENANCE_CHECKS.json').write_text(json.dumps(checks, indent=1, default=list) + '\n')
    print('PRESERVATION8D'); [print(' ', c['scenario'], c['cross_scale_strict_best_preservation'], c['cross_scale_AA_based_best_inclusion'], round(c['worst_case_observed_regret'], 4)) for c in comp]
    [print(' ', r['scenario'], r['scale'], 'rank1 regret', round(r['analytical_rank1_regret'], 4), 'hbench regret', round(r['empirical_hbench_regret'], 4)) for r in reg]
    print(' checks all true:', {k: all(v for kk, v in c.items() if kk.startswith(('space_equals', 'no_', 'hbench_'))) for k, c in checks.items()})


if __name__ == '__main__':
    main()
