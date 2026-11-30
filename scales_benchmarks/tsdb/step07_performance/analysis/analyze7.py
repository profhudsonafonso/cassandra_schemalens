"""Step 7 analysis: cross-scale RF3 performance (frozen selection robustness). Retrospective only (scientific firewall).

    python analyze7.py
Reuses the Step 4 analysis functions unchanged (paired stratified bootstrap B=2000, seed, A/A noise floor, method_eval) on
each completed (benchmark, scale) through read-only symlink views (analysis/_views/<scale>/benchmark/...). The primary
cross-scale reference is RF3_S0_STEP07_CONTROL; RF3_S0_STEP05_HISTORICAL is compared descriptively only.
Outputs (analysis/): PERFORMANCE_BY_SCALE.csv, QUERY_CLASS_RESULTS.csv, THROUGHPUT_BY_SCALE.csv, STORAGE_BY_SCALE.csv,
PRESERVATION_BY_SCALE.csv, RANK_CHANGES_BY_SCALE.csv, PARETO_BY_SCALE.csv, REGRET_BY_SCALE.csv, AA_NOISE_BY_SCALE.csv,
PARTITION_PRESSURE_RESULTS.csv, S0_CONTROL_COMPARISON.csv, CAMPAIGN_COMPLETENESS.csv, RAW_RECORDS_<bench>_<scale>.csv.gz,
METHOD_METRICS_BY_SCALE.json, ANALYSIS7.json.
DSR (Design-Space Reduction) and DStR (Decision Stability Rate) are reported separately.
"""
from __future__ import annotations

import csv
import glob
import gzip
import hashlib
import importlib.util
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STEP7 = HERE.parent
REPO = STEP7.parents[2]
S4 = REPO / 'scales_benchmarks/tsdb/step04_single_node'
S5 = REPO / 'scales_benchmarks/tsdb/step05_cluster'
S6 = REPO / 'scales_benchmarks/tsdb/step06_storage_calibration'
sys.path.insert(0, str(S4))
_s = importlib.util.spec_from_file_location('a4', S4 / 'analysis/analyze.py')
A = importlib.util.module_from_spec(_s); _s.loader.exec_module(A)
C, ME, S = A.C, A.ME, A.S
ORDER = ['S0', 'S1', 'S2', 'S3']
FZ = json.loads((STEP7 / 'manifests/PROTOCOL_FREEZE.json').read_text())
CRIT = ['top1_strict', 'top1_within_noise', 'top3', 'near_best_5pct']


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def complete_run(d):
    """Latest COMPLETE run directory name (runN) of a scenario directory, or None."""
    best = None
    for m in sorted(glob.glob(str(d / 'run*_RUN7.json'))):
        r = json.loads(Path(m).read_text())
        if r['status'] == 'COMPLETE':
            best = (Path(m).name.split('_')[0], r)
    return best


def view(scale):
    """Symlink view so that Step 4 functions find benchmark/iot/run1, benchmark/tpcx/run1, benchmark/tsbs/nested_run1."""
    root = HERE / '_views' / scale; avail = {}
    for b, sub, target in (('iot', f'benchmark/iot/{scale}', 'benchmark/iot/run1'), ('tpcx', f'benchmark/tpcx/{scale}', 'benchmark/tpcx/run1'),
                           ('tsbs', f'benchmark/tsbs/{scale}-N', 'benchmark/tsbs/nested_run1')):
        cr = complete_run(STEP7 / sub)
        if not cr:
            continue
        name, rec = cr; src = STEP7 / sub
        dst = root / target; dst.parent.mkdir(parents=True, exist_ok=True)
        links = {dst: src / name}
        for suffix in ('_HARNESS_REGISTRATION.json', '_storage', '_BOUND_INSTANCES.json', '_CONSISTENCY.json'):
            if (src / f'{name}{suffix}').exists():
                links[dst.parent / f'{dst.name}{suffix}'] = src / f'{name}{suffix}'
        for l, t in links.items():
            if l.is_symlink() or l.exists():
                l.unlink()
            l.symlink_to(t)
        avail[b] = {'run': name, 'run_id': rec['run_id'], 'attempt': rec.get('attempt', 1), 'loads': rec.get('loads', []), 'monitor': rec.get('monitor', {})}
    return root, avail


def storage_iot_for(scale, prefix_attempt):
    def f():
        run = A.STEP / 'benchmark/iot/run1'
        st = defaultdict(lambda: {'live_bytes': 0, 'total_bytes': 0, 'tables': 0, 'partitions': 0, 'sstables': 0})
        for r in A.rcsv(run / 'storage_tables.csv'):
            s = st[r['keyspace']]; s['live_bytes'] += int(r['space_used_live_bytes']); s['total_bytes'] += int(r['space_used_total_bytes'])
            s['tables'] += 1; s['partitions'] += int(r['number_of_partitions']); s['sstables'] += int(r['sstable_count'])
        phys = A.physical(run / 'physical_storage.jsonl')[0]
        out = {}
        for v in C.read(run / 'manifest.json')['variants']:
            ks = f'sl_s7_iot_{scale.lower()}_{prefix_attempt}' + v['ks']
            out[v['label']] = {**st[ks], 'keyspace': ks, 'physical_bytes': phys['keyspaces'].get(ks), 'commitlog_bytes': phys['commitlog_bytes']}
        return out
    return f


def dataset_hash(b, s):
    m = json.loads((S6 / 'correctness/DATASET_INTEGRITY.json').read_text())
    if b == 'tsbs':
        return m['tsbs'][s]['expected_sha256']
    if b == 'iot':
        return 'frozen S0 CSV (Step 4)' if s == 'S0' else hashlib.sha256((S6.parents[2] / f'scales_benchmarks_data/iot/{s}/dataset/MANIFEST.sha256').read_bytes()).hexdigest()
    return 'frozen in-memory generator events() (== Step 3 file, LOADER_EQUIVALENCE)'


def run_scale(scale):
    root, avail = view(scale)
    A.STEP = root
    res = {}
    if 'iot' in avail:
        pre = '' if avail['iot']['attempt'] == 1 else f"a{avail['iot']['attempt']}_"
        A.storage_iot = storage_iot_for(scale, pre)
        res['iot'] = A.iot()
    if 'tpcx' in avail:
        res['tpcx'] = A.tpcx()
    if 'tsbs' in avail:
        res['tsbs'] = A.tsbs()
    return res, avail


def ranks(values):
    xs = sorted(values, key=values.get)
    return {v: i + 1 for i, v in enumerate(xs)}


METRIC = {'iot': 'decision_metric_uniform_class_mean_ms', 'tpcx': 'decision_metric_read_mean_ms', 'tsbs': 'natural_mix_mean_ms'}


def main():
    allres, avail_all = {}, {}
    for s in ORDER:
        r, av = run_scale(s)
        if r:
            allres[s] = r; avail_all[s] = av
    perf, pres, regret, pareto, aa, qcls, thr, sto, comp, rk, part = [], [], [], [], [], [], [], [], [], [], []
    metrics = defaultdict(dict)
    for s, R in allres.items():
        for b, tup in R.items():
            if b == 'iot':
                p, cw, m, st = tup; mm = {'iot': m}
                for x in cw:
                    qcls.append({'benchmark': b, 'scale': s, **x})
            elif b == 'tpcx':
                p, m, st = tup; mm = {'tpcx': m}
            else:
                p, m, st = tup; mm = {'tsbs_natural': m['natural'], 'tsbs_aligned': m['aligned']}
            for x in p:
                perf.append({'scale': s, 'scale_id': 'RF3_S0_STEP07_CONTROL' if s == 'S0' else f'RF3_{s}_STEP07', 'dataset_hash': dataset_hash(b, s), **x})
            for k, v in mm.items():
                metrics[k][s] = v
                pres.append({'benchmark': k, 'scale': s, 'DSR_design_space_reduction': v.get('reduction'), 'space_size': v.get('space_size'), 'hbench_size': v.get('hbench_size'),
                             'measured_best': v.get('measured_best'), 'top1_strict': v.get('top1_strict'), 'top1_within_noise': v.get('top1_within_noise'),
                             'top3': v.get('top3'), 'near_best_5pct': v.get('near_best_5pct'), 'regret': v.get('regret'), 'pareto_retention': v.get('pareto_retention'),
                             'kendall_tau_score_vs_read': v.get('kendall_tau_score_vs_read'), 'noise_floor_pct': v.get('noise_floor_pct'),
                             'coverage': 'COMPLETE_MEASURED_UNIVERSE'})
                regret.append({'benchmark': k, 'scale': s, 'regret': v.get('regret'), 'measured_best': v.get('measured_best'), 'measured_best_ms': v.get('measured_best_read_ms'),
                               'tied_with_best': ';'.join(v.get('tied_with_best', [])), 'noise_floor_pct': v.get('noise_floor_pct')})
                pareto.append({'benchmark': k, 'scale': s, 'measured_pareto': ';'.join(v.get('measured_pareto', [])), 'pareto_retention': v.get('pareto_retention')})
                aa.append({'benchmark': k, 'scale': s, 'aa_noise_floor_pct': v.get('noise_floor_pct')})
            for v, x in st.items():
                sto.append({'benchmark': b, 'scale': s, 'deployment': v, **{k2: x2 for k2, x2 in x.items() if not isinstance(x2, (dict, list))}})
            mon = avail_all[s][b]['monitor']
            loads = avail_all[s][b]['loads']
            if b == 'tpcx':
                for x in p:
                    thr.append({'benchmark': b, 'scale': s, 'variant': x['variant'], 'ingest_events_per_second_mean': x['ingest_events_per_second_mean'],
                                'ingest_seconds_mean': x['ingest_seconds_mean'], 'seed_load_seconds_mean': x['seed_load_seconds_mean'],
                                'mean_cql_requests_per_read': x['mean_cql_requests_per_read'], 'physical_inserts_per_run': x['physical_inserts_per_run']})
            else:
                for l in loads:
                    thr.append({'benchmark': b, 'scale': s, 'variant': l['label'], 'load_seconds': l['load_seconds'], 'physical_writes': l['writes'],
                                'load_writes_per_second': l['writes'] / max(l['load_seconds'], 1e-9), 'note': 'Step 6 loader (10 processes) - operational, not a benchmark result'})
            comp.append({'benchmark': b, 'scale': s, 'status': 'COMPLETE', 'run': avail_all[s][b]['run'], 'run_id': avail_all[s][b]['run_id'],
                         'attempt': avail_all[s][b]['attempt'], 'variants': len(p),
                         'timed_records': sum(x.get('timed_executions', x.get('timed_reads', 0)) or 0 for x in p) if b != 'tsbs' else
                         sum((x['natural_executions'] + x['aligned_executions']) for x in p),
                         'monitor_swap_bytes_peak': mon.get('swap_bytes'), 'monitor_oom_delta': mon.get('oom_delta'), 'monitor_gc_max_pause_ms': mon.get('gc_max_pause_ms'),
                         'monitor_pgmajfault_delta': mon.get('pgmajfault_delta'), 'monitor_dropped_messages': mon.get('dropped_messages')})
    for b, ss in FZ['scope']['blocked'].items():
        for s, why in ss.items():
            comp.append({'benchmark': b, 'scale': s, 'status': why.split(' ')[0], 'reason': why})
    for b in ('iot', 'tpcx', 'tsbs'):
        for s in FZ['scope']['measured'][b]:
            if not any(c['benchmark'] == b and c['scale'] == s for c in comp):
                d = STEP7 / (f'benchmark/tsbs/{s}-N' if b == 'tsbs' else f'benchmark/{b}/{s}')
                ms_ = sorted(glob.glob(str(d / 'run*_RUN7.json')))
                last = json.loads(Path(ms_[-1]).read_text()) if ms_ else {'status': 'PENDING'}
                comp.append({'benchmark': b, 'scale': s, 'status': last['status'], 'reason': last.get('error', ''), 'attempts': len(ms_)})
    # rank changes / crossovers vs the S0 control (material = both gaps beyond the A/A floor of the two scales)
    pk = {(x['benchmark'], x['scale'], x['variant']): x for x in perf}
    for k, ms in metrics.items():
        b = k.split('_')[0]; met = METRIC[b] if k != 'tsbs_aligned' else 'aligned_mix_mean_ms'
        space = [v for v in {x['variant'] for x in perf if x['benchmark'] == b} if not v.lower().endswith('_aa') and not v.startswith(('BASELINE', 'b_tpcx', 'B_tsbs'))]
        scales = [s for s in ORDER if s in ms]
        R0 = {v: float(pk[(b, scales[0], v)][met]) for v in space if (b, scales[0], v) in pk}
        for s in scales:
            Rs = {v: float(pk[(b, s, v)][met]) for v in space if (b, s, v) in pk}
            r0, rs = ranks(R0), ranks(Rs)
            fl = max(ms[scales[0]].get('noise_floor_pct') or 0, ms[s].get('noise_floor_pct') or 0) / 100
            for v in Rs:
                cross = [e for e in Rs if e != v and (R0[v] - R0[e]) * (Rs[v] - Rs[e]) < 0
                         and abs(R0[v] / R0[e] - 1) > fl and abs(Rs[v] / Rs[e] - 1) > fl]
                rk.append({'benchmark': k, 'scale': s, 'deployment': v, 'mean_ms': Rs[v], 'rank': rs[v], 'rank_S0_control': r0[v], 'rank_change_vs_S0': rs[v] - r0[v],
                           'latency_ratio_vs_S0': Rs[v] / R0[v], 'material_crossovers_vs_S0': ';'.join(sorted(cross)),
                           'kendall_tau_vs_S0': ME.kendall_tau([R0[x] for x in Rs], [Rs[x] for x in Rs])})
        for s in scales[1:]:
            a, c = ms[scales[0]], ms[s]
            pres.append({'benchmark': k, 'scale': f'{scales[0]}->{s}', 'DStR_decision_stability_rate': sum(a.get(x) == c.get(x) for x in CRIT) / len(CRIT),
                         'criteria': ','.join(CRIT), 'best_identity_preserved': a.get('measured_best') == c.get('measured_best')})
    # partition-pressure deployments (TPCx): Step 6 partition metrics joined with Step 7 latency/throughput
    p6 = [r for r in csv.DictReader((S6 / 'analysis/PARTITION_GROWTH.csv').open()) if r['benchmark'] == 'tpcx' and r['phase'] == 'after_ingestion']
    for r in p6:
        x = pk.get(('tpcx', r['scale'], r['deployment']))
        if x:
            part.append({'scale': r['scale'], 'deployment': r['deployment'], 'table': r['table'], 'partition_max_bytes_step6': r['partition_max_bytes_max'],
                         'partition_pressure_step6': r['partition_pressure'], 'read_mean_ms': x['decision_metric_read_mean_ms'], 'read_p99_ms': x['p99_ms'],
                         'mean_cql_requests_per_read': x['mean_cql_requests_per_read'], 'ingest_events_per_second': x['ingest_events_per_second_mean'],
                         'errors': x['errors'], 'timeouts': x['timeouts']})
    # S0 control vs Step 5 historical (descriptive)
    s5 = {(r['benchmark'], r['variant']): r for r in csv.DictReader((S5 / 'analysis/PERFORMANCE_SUMMARY_RF3.csv').open())}
    s0c = []
    for x in [x for x in perf if x['scale'] == 'S0']:
        h = s5.get((x['benchmark'], x['variant']))
        if h:
            m = METRIC[x['benchmark']]
            s0c.append({'benchmark': x['benchmark'], 'variant': x['variant'], 'RF3_S0_STEP05_HISTORICAL_ms': float(h[m]), 'RF3_S0_STEP07_CONTROL_ms': float(x[m]),
                        'ratio_control_over_historical': float(x[m]) / float(h[m]),
                        'differences': 'swap disabled; Step 6 loader + exhaustive validation; fresh session/day; same harness, seeds, schedules',
                        'interpretation': 'descriptive only: not attributable to swap alone'})
    wcsv('PERFORMANCE_BY_SCALE.csv', perf); wcsv('QUERY_CLASS_RESULTS.csv', qcls); wcsv('THROUGHPUT_BY_SCALE.csv', thr); wcsv('STORAGE_BY_SCALE.csv', sto)
    wcsv('PRESERVATION_BY_SCALE.csv', pres); wcsv('RANK_CHANGES_BY_SCALE.csv', rk); wcsv('PARETO_BY_SCALE.csv', pareto); wcsv('REGRET_BY_SCALE.csv', regret)
    wcsv('AA_NOISE_BY_SCALE.csv', aa); wcsv('PARTITION_PRESSURE_RESULTS.csv', part); wcsv('S0_CONTROL_COMPARISON.csv', s0c); wcsv('CAMPAIGN_COMPLETENESS.csv', comp)
    C.dump(HERE / 'METHOD_METRICS_BY_SCALE.json', metrics)
    C.dump(HERE / 'ANALYSIS7.json', {'created_utc': C.now(), 'scales_analyzed': {s: sorted(R) for s, R in allres.items()}, 'bootstrap_resamples': A.B, 'seed': A.SEED,
                                     'firewall': 'retrospective only; no feedback into activation/specs/plans/Stage 7-8/HBench',
                                     'primary_reference': 'RF3_S0_STEP07_CONTROL'})
    print('ANALYSIS7', {s: sorted(R) for s, R in allres.items()})


if __name__ == '__main__':
    main()
