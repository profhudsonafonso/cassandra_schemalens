"""Step 8D Task H - Q8 execution plans traced from the Step 7 raw evidence + external-baseline comparisons (offline, no E5 rerun).

    python q8d.py -> Q8_PLAN_COMPARISON.csv, Q8_CONTRIBUTION.csv, BASELINE_COMPARISON.csv
execute_calls = Python Session.execute calls (not network round trips: paging may add requests);
iterated_rows = rows consumed by the client (not rows/tombstones/SSTables read inside Cassandra).
"""
from __future__ import annotations

import csv
import importlib.util
import json
import math
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TS = HERE.parents[1]
S7 = TS / 'step07_performance'
CQL = {
    'BASELINE_FULL_OR_RANGE': ('iot_reference_table', '(device_id)', 'timestamp_ms DESC', 'FULL_PARTITION_SCAN',
                               'SELECT timestamp_ms,m_s_0,m_s_1 FROM iot_reference_table WHERE device_id=%s  (no time bound for Q8; all pages consumed)'),
    'BASELINE_Q8_DESC_SPARSE': ('iot_reference_table', '(device_id)', 'timestamp_ms DESC', 'DESC_SPARSE (stop at latest non-null per sensor)',
                                'SELECT timestamp_ms,m_s_0,m_s_1 FROM iot_reference_table WHERE device_id=%s  [fetch_size=16; iteration stops early]'),
    'TS2U_DESC_SPARSE': ('ts2_iot_wide_unbucketed', '(device_id)', 'timestamp_ms DESC', 'DESC_SPARSE (stop at latest non-null per sensor)',
                         'SELECT timestamp_ms,m_s_0,m_s_1 FROM ts2_iot_wide_unbucketed WHERE device_id=%s  [fetch_size=16; iteration stops early]'),
    'TS2D_DESC_SPARSE': ('ts2_iot_wide', '(device_id, bucket_day)', 'timestamp_ms DESC', 'DESC_SPARSE over days in descending order',
                         'SELECT timestamp_ms,m_s_0,m_s_1 FROM ts2_iot_wide WHERE device_id=%s AND bucket_day=%s  [latest day first; stops early]'),
    'TS0_DESC_LIMIT1': ('ts0_iot_raw', '(device_id, sensor_name)', 'timestamp_ms DESC', 'DESC_LIMIT1 per sensor partition (full-scan fallback on NULL)',
                        'SELECT timestamp_ms,value_double FROM ts0_iot_raw WHERE device_id=%s AND sensor_name=%s LIMIT 1'),
}
ROLE = {'BASELINE_ORIGINAL': 'external baseline (original reference schema, original Q8 plan)',
        'BASELINE_Q8_OPTIMIZED': 'external baseline (same reference table, Q8 DESC_SPARSE plan)',
        'R3H_38939db96444': 'HBench #1 (TS2 unbucketed)', 'R3H_38939db96444_AA': 'A/A replica of HBench #1',
        'R3H_934e5af2474c': 'viable V3 deployment (TS0 raw)', 'R3H_d2ea1974de53': 'viable V3 deployment (TS2 day-bucketed)'}


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def main():
    plans, contrib = [], []
    for s in ('S0', 'S1', 'S2', 'S3'):
        acc = defaultdict(lambda: {'n': 0, 'lat': 0.0, 'calls': 0, 'rows': 0, 'fb': 0, 'ok': 0, 'plans': set()})
        with (S7 / f'benchmark/iot/{s}/run1/raw_latencies.csv').open() as f:
            for r in csv.DictReader(f):
                if r['query_id'] != 'Q8':
                    continue
                a = acc[r['variant']]; a['n'] += 1; a['lat'] += float(r['latency_ms']); a['calls'] += int(r['execute_calls'])
                a['rows'] += int(r['iterated_rows']); a['fb'] += int(r['fallbacks']); a['ok'] += r['oracle_ok'] == 'True'; a['plans'].add(r['physical_plan'])
        for v, a in sorted(acc.items()):
            (p,) = a['plans']; t, pk, ck, path, cql = CQL[p]
            plans.append({'scale': s, 'variant': v, 'role': ROLE[v], 'physical_plan': p, 'table': t, 'partition_key': pk, 'clustering': ck,
                          'access_path': path, 'cql': cql, 'timed_executions': a['n'], 'mean_latency_ms': a['lat'] / a['n'],
                          'session_execute_calls_per_query': a['calls'] / a['n'], 'client_consumed_rows_per_query': a['rows'] / a['n'],
                          'null_fallbacks': a['fb'], 'oracle_equivalent_all': a['ok'] == a['n'],
                          'semantics': 'latest observed (timestamp, value) per (device, sensor); NULL cells skipped (none present in the IoT datasets)'})
        cls = {(r['variant'], r['class']): float(r['class_mean_ms']) for r in rcsv(S7 / 'analysis/QUERY_CLASS_RESULTS.csv') if r['benchmark'] == 'iot' and r['scale'] == s}
        Q = [f'Q{i}' for i in range(1, 13)]
        mix = lambda v, qs: sum(cls[(v, q)] for q in qs) / len(qs)
        for base in ('BASELINE_ORIGINAL', 'BASELINE_Q8_OPTIMIZED'):
            hb = 'R3H_38939db96444'; d = mix(base, Q) - mix(hb, Q); d8 = (cls[(base, 'Q8')] - cls[(hb, 'Q8')]) / 12
            contrib.append({'scale': s, 'baseline': base, 'hbench1': hb, 'uniform_mix_baseline_ms': mix(base, Q), 'uniform_mix_hbench1_ms': mix(hb, Q),
                            'mix_difference_ms': d, 'q8_contribution_ms': d8, 'q8_share_of_difference': d8 / d if d else 'NA',
                            'ratio_hbench1_over_baseline_all_12': mix(hb, Q) / mix(base, Q),
                            'ratio_hbench1_over_baseline_excluding_Q8': mix(hb, [q for q in Q if q != 'Q8']) / mix(base, [q for q in Q if q != 'Q8']),
                            'source': 'step07 analysis/QUERY_CLASS_RESULTS.csv (class means; uniform 1/12 weights)'})
    # external-baseline comparisons (kept OUT of internal preservation metrics)
    mm = json.loads((S7 / 'analysis/METHOD_METRICS_BY_SCALE.json').read_text())
    perf = {(r['benchmark'], r['scale'], r['variant']): r for r in rcsv(S7 / 'analysis/PERFORMANCE_BY_SCALE.csv')}
    bc = []
    for s, m in mm['iot'].items():
        for k, v in m['vs_references'].items():
            bc.append({'benchmark': 'iot', 'scale': s, 'comparison': k, 'role_of_a': 'HBench #1', 'metric': 'uniform 12-class mean', 'ratio_a_over_b': v['ratio'], 'ci_lo': v['ci_lo'],
                       'ci_hi': v['ci_hi'], 'verdict_step7': v['verdict'], 'evidence': 'MEASURED_STEP7 paired bootstrap (historical)'})
    for coh in ('natural', 'aligned'):
        for s, m in mm[f'tsbs_{coh}'].items():
            v = m['rank1_vs_tsbs_original']
            bc.append({'benchmark': f'tsbs_{coh}', 'scale': s, 'comparison': f"{v['a']}/{v['b']}", 'role_of_a': 'HBench #1', 'metric': f'{coh} mix mean', 'ratio_a_over_b': v['ratio'],
                       'ci_lo': v['ci_lo'], 'ci_hi': v['ci_hi'], 'verdict_step7': v['verdict'], 'evidence': 'MEASURED_STEP7 paired bootstrap (historical)'})
    _s = importlib.util.spec_from_file_location('a4', TS / 'step04_single_node/analysis/analyze.py'); A = importlib.util.module_from_spec(_s); _s.loader.exec_module(A)
    for s in ('S0', 'S1'):
        raw = rcsv(S7 / f'benchmark/tpcx/{s}/run1/raw_reads.csv'); reg = json.loads((S7 / f'benchmark/tpcx/{s}/run1_HARNESS_REGISTRATION.json').read_text())
        labels = [v['label'] for v in reg['variants']]
        cube = A.cube_from([{**r, 'query_id': 'Q_READ'} for r in raw], 'query_id', lambda r: int(r['query_index']))
        boot = A.S.bootstrap_mix(cube, labels, ['Q_READ'], B=A.B, seed=A.SEED); fl = A.S.noise_floor(boot, [tuple(p) for p in reg['aa_pairs']])
        best = mm['tpcx'][s]['measured_best']
        roles = {'h_119222012d4e': ['HBench #1'], 'h_3f1449e05468': ['HBench #2']}
        roles.setdefault(best, []).append('measured best')              # S0: HBench #2 IS the measured best -> one row, both roles
        for a in roles:
            pr = A.S.paired_ratio(boot, a, 'b_tpcx_logical_raw')
            bc.append({'benchmark': 'tpcx', 'scale': s, 'comparison': f'{a}/b_tpcx_logical_raw', 'role_of_a': ' = '.join(roles[a]), 'metric': 'read mean (120 reads/rep)', 'ratio_a_over_b': pr['ratio'],
                       'ci_lo': pr['ci_lo'], 'ci_hi': pr['ci_hi'], 'verdict_step7': A.S.verdict(pr, fl['noise_floor_abs_ln']),
                       'evidence': 'RECOMPUTED_8D with the original Step 4/7 functions and seed (not stored historically for TPCx)',
                       'ingest_ratio_a_over_b': float(perf[('tpcx', s, a)]['ingest_events_per_second_mean']) / float(perf[('tpcx', s, 'b_tpcx_logical_raw')]['ingest_events_per_second_mean'])})
    wcsv('Q8_PLAN_COMPARISON.csv', plans); wcsv('Q8_CONTRIBUTION.csv', contrib); wcsv('BASELINE_COMPARISON.csv', bc)
    for c in contrib:
        print(c['scale'], c['baseline'], 'share', round(c['q8_share_of_difference'], 3), 'ratio all', round(c['ratio_hbench1_over_baseline_all_12'], 3), 'excl Q8', round(c['ratio_hbench1_over_baseline_excluding_Q8'], 3))
    for b in bc:
        if b['benchmark'] == 'tpcx':
            print(b['scale'], b['comparison'], round(b['ratio_a_over_b'], 3), round(b['ci_lo'], 3), round(b['ci_hi'], 3), b['verdict_step7'], round(b['ingest_ratio_a_over_b'], 3))


if __name__ == '__main__':
    main()
