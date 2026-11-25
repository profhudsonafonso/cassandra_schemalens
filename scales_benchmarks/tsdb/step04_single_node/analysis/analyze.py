"""Step 4 analysis (after the S0 RF1 runs). Retrospective only: never feeds back into Stage 7/8 or the HBench.

    python analyze.py
Outputs (analysis/): PERFORMANCE_SUMMARY.csv, METHOD_METRICS.json, IOT_CLASS_WEIGHTING.csv, TSBS_POPULATION_SENSITIVITY.csv,
S0_MEASURED_STORAGE.csv, SCALE_STORAGE_PROJECTION.csv, ANALYSIS.json; preflight capacity recalibrated with measured S0.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STEP = HERE.parent
sys.path.insert(0, str(STEP))
import common_s4 as C  # noqa: E402

sys.path.insert(0, str(C.PROTOCOL_DIR))
import method_eval as ME  # noqa: E402
import slstats as S  # noqa: E402

B, SEED = 2000, 20261124
SCALE = {'iot': {'S1': 10, 'S2': 100, 'S3': 1000}, 'tpcx': {'S1': 10, 'S2': 100, 'S3': 250}, 'tsbs': {'S1': 10, 'S2': 100, 'S3': 1000}}
UNITS = {'iot': 54000, 'tpcx': 3780, 'tsbs': 86400}


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def cube_from(rows, qkey, order_key):
    """cube[variant][q][rep] = latencies ordered by `order_key` (identical ordering across variants -> paired bootstrap)."""
    tmp = defaultdict(list)
    for r in rows:
        tmp[(r['variant'], r[qkey], int(r['rep']))].append((order_key(r), float(r['latency_ms'])))
    cube = defaultdict(lambda: defaultdict(dict))
    for (v, q, rep), xs in tmp.items():
        xs.sort(); cube[v][q][rep] = np.array([x for _, x in xs])
    return cube


def describe(vals):
    a = np.asarray(vals)
    return {'mean_ms': float(a.mean()), 'p50_ms': S.nearest_rank(a, 50), 'p95_ms': S.nearest_rank(a, 95), 'p99_ms': S.nearest_rank(a, 99), 'n': int(a.size)}


def tied(boot, ids, best, fl):
    return {best} | {i for i in ids if i != best and S.verdict(S.paired_ratio(boot, i, best), fl) == 'EMPATE'}


def nanfix(d):
    return {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in d.items()}


def physical(path):
    out = []
    if Path(path).exists():
        for line in Path(path).read_text().splitlines():
            out.append(json.loads(line))
    return out


# ------------------------------------------------------------------------------------------------ IoT
def iot():
    run = STEP / 'benchmark/iot/run1'
    man = C.read(run / 'manifest.json'); raw = rcsv(run / 'raw_latencies.csv')
    assert all(r['oracle_ok'] == 'True' for r in raw)
    vs = man['variants']; labels = [v['label'] for v in vs]
    classes = [f'Q{i}' for i in range(1, 13)]
    cube = cube_from(raw, 'query_id', lambda r: (int(r['round']), r['instance_id']))
    boot = S.bootstrap_mix(cube, labels, classes, B=B, seed=SEED)                 # uniform over the 12 classes
    floor = S.noise_floor(boot, [tuple(p) for p in man['aa_pairs'][:1]])
    perf, cw = [], []
    by_v = defaultdict(list); by_vc = defaultdict(list); by_vi = defaultdict(list)
    for r in raw:
        x = float(r['latency_ms']); by_v[r['variant']].append(x); by_vc[(r['variant'], r['query_id'])].append(x); by_vi[(r['variant'], r['instance_id'])].append(x)
    load = {r['keyspace']: r for r in rcsv(run / 'load.csv')}
    for v in labels:
        lo, hi = S.ci(boot['samples'][v])
        class_means = {c: float(np.mean(by_vc[(v, c)])) for c in classes}
        q1 = [x for (vv, i), xs in by_vi.items() if vv == v and i.startswith('Q1_') for x in xs]
        q1_no = [x for (vv, i), xs in by_vi.items() if vv == v and i.startswith('Q1_') and i != 'Q1_I00' for x in xs]
        d = describe(by_v[v])
        perf.append({'benchmark': 'iot', 'dataset': 'S0', 'variant': v, 'decision_metric_uniform_class_mean_ms': float(np.mean(list(class_means.values()))),
                     'bootstrap_point_ms': boot['point'][v], 'ci_lo': lo, 'ci_hi': hi, 'pooled_instance_mean_ms_diagnostic': d['mean_ms'],
                     'p50_ms': d['p50_ms'], 'p95_ms': d['p95_ms'], 'p99_ms': d['p99_ms'], 'timed_executions': d['n'], 'errors': 0, 'timeouts': 0,
                     'mean_cql_requests': float(np.mean([int(r['execute_calls']) for r in raw if r['variant'] == v])),
                     'mean_rows_iterated': float(np.mean([int(r['iterated_rows']) for r in raw if r['variant'] == v]))})
        for c in classes:
            cw.append({'variant': v, 'class': c, 'instances': len({i for (vv, i) in by_vi if vv == v and i.startswith(c + '_I')}),
                       'class_mean_ms': class_means[c], 'executions': len(by_vc[(v, c)])})
        cw.append({'variant': v, 'class': 'Q1_WITH_I00', 'instances': 20, 'class_mean_ms': float(np.mean(q1)), 'executions': len(q1)})
        cw.append({'variant': v, 'class': 'Q1_WITHOUT_I00 (diagnostic)', 'instances': 19, 'class_mean_ms': float(np.mean(q1_no)), 'executions': len(q1_no)})
    # method metrics over the V3 complete space (3 deployments)
    sto = storage_iot()
    space = {v['label']: v for v in vs if v['kind'] == 'cover'}
    tb = C.read(C.REPO / 'iot_benchmark/v3_unified/prebenchmark/11_selection_trace.json')['tiebreak']
    meas = {l: {'read': boot['point'][l], 'storage': sto[l]['live_bytes'], 'write': float(load[sto[l]['keyspace']]['load_seconds'])} for l in space}
    best = min(meas, key=lambda i: meas[i]['read']); t = tied(boot, list(meas), best, floor['noise_floor_abs_ln'])
    hb = [l for l in space if space[l]['in_hbench_v3']]
    ev = nanfix(ME.evaluate(meas, hb, {l: tb[space[l]['v3_deployment_id']] for l in space}, t))
    refs = {f'{a}/{b}': {**S.paired_ratio(boot, a, b), 'verdict': S.verdict(S.paired_ratio(boot, a, b), floor['noise_floor_abs_ln'])}
            for a in hb for b in ('BASELINE_ORIGINAL', 'BASELINE_Q8_OPTIMIZED')}
    return perf, cw, {'universe': f'{len(space)} V3 complete deployments (S0, RF1)', 'noise_floor_pct': floor['noise_floor_pct'], **ev, 'vs_references': refs}, sto


def storage_iot():
    run = STEP / 'benchmark/iot/run1'
    st = defaultdict(lambda: {'live_bytes': 0, 'total_bytes': 0, 'tables': 0, 'partitions': 0, 'sstables': 0})
    for r in rcsv(run / 'storage_tables.csv'):
        s = st[r['keyspace']]; s['live_bytes'] += int(r['space_used_live_bytes']); s['total_bytes'] += int(r['space_used_total_bytes'])
        s['tables'] += 1; s['partitions'] += int(r['number_of_partitions']); s['sstables'] += int(r['sstable_count'])
    phys = physical(run / 'physical_storage.jsonl')[0]
    out = {}
    for v in C.read(run / 'manifest.json')['variants']:
        ks = 'sl_s4_iot_' + v['ks']
        out[v['label']] = {**st[ks], 'keyspace': ks, 'physical_bytes': phys['keyspaces'].get(ks), 'commitlog_bytes': phys['commitlog_bytes']}
    return out


# ------------------------------------------------------------------------------------------------ TPCx
def tpcx():
    run = STEP / 'benchmark/tpcx/run1'
    man = C.read(run / 'manifest.json'); reg = C.read(run.parent / 'run1_HARNESS_REGISTRATION.json')
    raw = rcsv(run / 'raw_reads.csv'); assert all(r['oracle_ok'] == 'True' for r in raw)
    labels = [v['label'] for v in reg['variants']]
    cube = cube_from([{**r, 'query_id': 'Q_READ'} for r in raw], 'query_id', lambda r: int(r['query_index']))
    boot = S.bootstrap_mix(cube, labels, ['Q_READ'], B=B, seed=SEED)
    floor = S.noise_floor(boot, [tuple(p) for p in reg['aa_pairs']])
    runs = defaultdict(list)
    for r in man['runs']:
        if r['isolation_guard']['passed']:
            runs[r['variant']].append(r)
    seed = defaultdict(list)
    for x in physical(run.parent / 'run1_storage/seed_storage.jsonl'):
        for ks, b in x['keyspaces'].items():
            seed[ks].append(b)
    after = {}
    for x in physical(run.parent / 'run1_storage/physical_storage.jsonl'):
        after.update(x['keyspaces'])
    perf, sto = [], {}
    for v in labels:
        lo, hi = S.ci(boot['samples'][v]); d = describe([float(r['latency_ms']) for r in raw if r['variant'] == v]); rr = runs[v]
        perf.append({'benchmark': 'tpcx', 'dataset': 'S0', 'variant': v, 'decision_metric_read_mean_ms': boot['point'][v], 'ci_lo': lo, 'ci_hi': hi,
                     'p50_ms': d['p50_ms'], 'p95_ms': d['p95_ms'], 'p99_ms': d['p99_ms'], 'timed_reads': d['n'], 'errors': 0, 'timeouts': 0,
                     'ingest_events_per_second_mean': float(np.mean([r['events_per_second'] for r in rr])),
                     'ingest_seconds_mean': float(np.mean([r['ingest_seconds'] for r in rr])), 'seed_load_seconds_mean': float(np.mean([r['seed_load_seconds'] for r in rr])),
                     'mean_cql_requests_per_read': float(np.mean([int(r['cql_requests']) for r in raw if r['variant'] == v])),
                     'mean_rows_per_read': float(np.mean([int(r['result_rows']) for r in raw if r['variant'] == v])),
                     'physical_inserts_per_run': rr[0]['physical_inserts']})
        sto[v] = {'live_bytes_after_ingestion_mean': float(np.mean([r['storage_live_bytes'] for r in rr])),
                  'physical_bytes_after_seed_mean': float(np.mean([b for r in rr for b in seed.get(r['keyspace'], []) if b])) if any(seed.get(r['keyspace']) for r in rr) else None,
                  'physical_bytes_after_ingestion_mean': float(np.mean([after[r['keyspace']] for r in rr if after.get(r['keyspace'])])) if any(after.get(r['keyspace']) for r in rr) else None,
                  'tables': len(rr[0]['storage_tables']), 'keyspaces_in_campaign': len(rr)}
    comp = {v['label']: v for v in reg['variants'] if v['kind'] == 'cover'}
    tb = C.read(C.REPO / 'tpcx_iot/v3_unified/prebenchmark/11_selection_trace.json')['tiebreak']
    hb = C.read(C.REPO / 'tpcx_iot/v3_unified/PREREGISTRATION_V3.json')['hbench_v3_ranked']
    pm = {p['variant']: p for p in perf}
    meas = {l: {'read': boot['point'][l], 'storage': sto[l]['live_bytes_after_ingestion_mean'], 'write': pm[l]['ingest_seconds_mean']} for l in comp}
    best = min(meas, key=lambda i: meas[i]['read']); t = tied(boot, list(meas), best, floor['noise_floor_abs_ln'])
    ev = nanfix(ME.evaluate(meas, [h for h in hb if h in meas], {l: tb[l] for l in meas}, t))
    return perf, {'universe': f'{len(meas)} V3 complete deployments (S0, RF1)', 'noise_floor_pct': floor['noise_floor_pct'], **ev}, sto


# ------------------------------------------------------------------------------------------------ TSBS
def tsbs_run(name):
    run = STEP / f'benchmark/tsbs/{name}'
    reg = C.read(run.parent / f'{name}_HARNESS_REGISTRATION.json'); raw = rcsv(run / 'raw_latencies.csv')
    assert all(r['oracle_ok'] == 'True' for r in raw)
    labels = [v['label'] for v in reg['variants']]
    cube = S.index(raw)
    qN = sorted({r['query_id'] for r in raw if r['query_id'].startswith('N')}); qA = sorted({r['query_id'] for r in raw if r['query_id'].startswith('A')})
    res = {}
    for coh, Q in (('natural', qN), ('aligned', qA)):
        boot = S.bootstrap_mix(cube, labels, Q, B=B, seed=SEED)
        aa = [tuple(p) for p in reg['aa_pairs'] if all(x in labels for x in p)]
        res[coh] = (boot, S.noise_floor(boot, aa) if aa else None, Q)
    return reg, raw, labels, res


def tsbs():
    reg, raw, labels, res = tsbs_run('nested_run1')
    run = STEP / 'benchmark/tsbs/nested_run1'
    load = {r['variant']: r for r in rcsv(run / 'load.csv')}
    st = defaultdict(lambda: {'live_bytes': 0, 'total_bytes': 0, 'tables': 0, 'partitions': 0, 'sstables': 0})
    for r in rcsv(run / 'storage_tables.csv'):
        s = st[r['keyspace']]; s['live_bytes'] += int(r['space_used_live_bytes']); s['total_bytes'] += int(r['space_used_total_bytes'])
        s['tables'] += 1; s['partitions'] += int(r['number_of_partitions']); s['sstables'] += int(r['sstable_count'])
    phys = physical(run.parent / 'nested_run1_storage/physical_storage.jsonl')[0]
    perf, sto = [], {}
    for v in labels:
        row = {'benchmark': 'tsbs', 'dataset': 'S0-NESTED', 'variant': v, 'v3_deployment_id': next((x.get('v3_deployment_id') for x in reg['variants'] if x['label'] == v), None)}
        for coh, (boot, fl, Q) in res.items():
            lo, hi = S.ci(boot['samples'][v]); d = describe([float(r['latency_ms']) for r in raw if r['variant'] == v and r['query_id'] in Q])
            row.update({f'{coh}_mix_mean_ms': boot['point'][v], f'{coh}_ci_lo': lo, f'{coh}_ci_hi': hi, f'{coh}_p50_ms': d['p50_ms'],
                        f'{coh}_p95_ms': d['p95_ms'], f'{coh}_p99_ms': d['p99_ms'], f'{coh}_executions': d['n']})
        ks = load[v]['keyspace']
        row.update({'load_seconds': float(load[v]['load_seconds']), 'physical_writes': int(load[v]['physical_writes']), 'errors': 0, 'timeouts': 0,
                    'mean_cql_requests': float(np.mean([int(r['cql_requests']) for r in raw if r['variant'] == v]))})
        perf.append(row)
        sto[v] = {**st[ks], 'keyspace': ks, 'physical_bytes': phys['keyspaces'].get(ks), 'commitlog_bytes': phys['commitlog_bytes']}
    v3 = {x['label']: x for x in reg['variants'] if x['kind'] == 'cover'}
    tb = C.read(C.REPO / 'tsbs/v3_unified/prebenchmark/11_selection_trace.json')['tiebreak']
    hb = C.read(C.REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json')['hbench_v3_ranked']
    metrics = {}
    for coh, (boot, fl, Q) in res.items():
        meas = {l: {'read': boot['point'][l], 'storage': sto[l]['live_bytes'], 'write': float(load[l]['load_seconds'])} for l in v3}
        best = min(meas, key=lambda i: meas[i]['read']); t = tied(boot, list(meas), best, fl['noise_floor_abs_ln'])
        hbl = [l for l in v3 if v3[l]['v3_deployment_id'] in hb]
        ev = nanfix(ME.evaluate(meas, sorted(hbl, key=lambda l: hb.index(v3[l]['v3_deployment_id'])), {l: tb[v3[l]['v3_deployment_id']] for l in v3}, t))
        top = sorted(hbl, key=lambda l: hb.index(v3[l]['v3_deployment_id']))[0]
        pr = S.paired_ratio(boot, top, 'B_tsbs_series_bigint')
        metrics[coh] = {'universe': f'{len(meas)} V3 complete deployments (S0-NESTED, RF1)', 'noise_floor_pct': fl['noise_floor_pct'], **ev,
                        'rank1_vs_tsbs_original': {**pr, 'verdict': S.verdict(pr, fl['noise_floor_abs_ln'])}}
    return perf, metrics, sto


def tsbs_population():
    _, _, ln, rn = tsbs_run('nested_run1'); _, _, lh, rh = tsbs_run('historical_run1')
    rows = []
    for coh in ('natural', 'aligned'):
        for v in lh:
            n = rn[coh][0]['point'][v]; h = rh[coh][0]['point'][v]
            rows.append({'cohort': coh, 'variant': v, 'S0_NESTED_mean_ms': n, 'S0_HISTORICAL_mean_ms': h, 'ratio_nested_over_historical': n / h,
                         'nested_floor_pct': rn[coh][1]['noise_floor_pct'], 'historical_floor_pct': rh[coh][1]['noise_floor_pct'] if rh[coh][1] else None})
    covers = [v for v in lh if v.startswith('H_') and not v.endswith('_aa')]
    tau = {coh: ME.kendall_tau([rn[coh][0]['point'][v] for v in covers], [rh[coh][0]['point'][v] for v in covers]) for coh in ('natural', 'aligned')}
    return rows, tau


# ------------------------------------------------------------------------------------------------ storage + projections
def storage_tables(iot_s, tpcx_s, tsbs_s):
    meas, proj = [], []
    for b, sto in (('iot', iot_s), ('tpcx', tpcx_s), ('tsbs', tsbs_s)):
        for v, s in sto.items():
            live = s.get('live_bytes', s.get('live_bytes_after_ingestion_mean'))
            phys = s.get('physical_bytes', s.get('physical_bytes_after_ingestion_mean'))
            meas.append({'benchmark': b, 'deployment': v, 'measured_s0_live_bytes': live, 'measured_s0_total_bytes': s.get('total_bytes'),
                         'measured_s0_physical_bytes': phys, 'measured_s0_physical_bytes_after_seed': s.get('physical_bytes_after_seed_mean'),
                         'physical_table_count': s.get('tables'), 'partitions': s.get('partitions'), 'sstables': s.get('sstables'),
                         'commitlog_bytes': s.get('commitlog_bytes'), 'logical_s0_units': UNITS[b], 'bytes_per_unit_live': live / UNITS[b] if live else None,
                         'note': 'TPCx: per-run keyspace, mean over valid runs; seed point vs after full ingestion' if b == 'tpcx' else ''})
            base = phys or live
            for sid, k in SCALE[b].items():
                proj.append({'benchmark': b, 'deployment': v, 'scale': sid, 'factor_vs_S0': k, 'estimated_bytes_rf1': int(base * k),
                             'estimated_rf3_aggregate_bytes': int(3 * base * k), 'estimated_rf3_per_node_bytes': int(base * k),
                             'basis': 'measured S0 physical bytes (du) x logical scale factor', 'label': 'EXTRAPOLATION_NOT_MEASURED'})
    wcsv('S0_MEASURED_STORAGE.csv', meas); wcsv('SCALE_STORAGE_PROJECTION.csv', proj)
    return meas


def main():
    pi, cw, mi, si = iot(); pt, mt, st = tpcx(); ps, ms, ss = tsbs(); pop, tau = tsbs_population()
    wcsv('PERFORMANCE_SUMMARY.csv', pi + pt + ps); wcsv('IOT_CLASS_WEIGHTING.csv', cw); wcsv('TSBS_POPULATION_SENSITIVITY.csv', pop)
    C.dump(HERE / 'METHOD_METRICS.json', {'iot': mi, 'tpcx': mt, 'tsbs': ms, 'tsbs_population_kendall_tau': tau})
    meas = storage_tables(si, st, ss)
    override = {}
    for b, units, unit, s in (('iot', 54000, 'metric cell', si), ('tpcx', 3780, 'event', st), ('tsbs', 86400, 'metric cell', ss)):
        if b == 'tpcx':
            uni = {v: int((x['physical_bytes_after_ingestion_mean'] or x['live_bytes_after_ingestion_mean']) * x['keyspaces_in_campaign']) for v, x in s.items()}
        else:
            uni = {v: int(x['physical_bytes'] or x['live_bytes']) for v, x in s.items()}
        override[b] = {'source': 'Step 4C measured S0 (physical du bytes)', 'logical_units': units, 'unit': unit, 'universe': uni}
    C.PF.capacity(measured_override=override)
    C.dump(HERE / 'ANALYSIS.json', {'created_utc': C.now(), 'bootstrap_resamples': B, 'seed': SEED, 'storage_rows': len(meas),
                                    'capacity_recalibrated_with': 'STEP4_MEASURED_S0'})
    print('ANALYSIS done', {'iot_best': mi['measured_best'], 'tpcx_best': mt['measured_best'], 'tsbs_nat_best': ms['natural']['measured_best']})


if __name__ == '__main__':
    main()
