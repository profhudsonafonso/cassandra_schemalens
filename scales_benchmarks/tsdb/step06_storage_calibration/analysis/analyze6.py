"""Step 6 analysis of the measured RF3 storage (storage only; no latency, no regret, no performance Pareto).

    python analyze6.py
Outputs (analysis/): STORAGE_PER_NODE_SCALES.csv, STORAGE_PER_TABLE_SCALES.csv, STORAGE_AGGREGATE_SCALES.csv,
PEAK_DISK_USAGE.csv, PARTITION_GROWTH.csv, COMPRESSION_DIAGNOSTICS.csv, LOAD_OPERATIONAL_METRICS.csv,
STORAGE_PREDICTION_ERROR.csv, STORAGE_GROWTH.csv, STORAGE_RANK_CHANGES.csv, ANALYSIS6.json.

Primary capacity metric: aggregate ALLOCATED bytes over the three nodes (du -B1, snapshots excluded). Step 5 predictions
were made from apparent bytes (du -sb); prediction errors are reported against both, the frozen predictions are never
refitted before the error is computed.
"""
from __future__ import annotations

import csv
import glob
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP6 = HERE.parent
sys.path.insert(0, str(STEP6))
import common6 as C  # noqa: E402

ORDER = ['S0', 'S1', 'S2', 'S3']
G = C.CFG['growth_classification']
MATERIAL = 0.02                      # predeclared materiality for storage crossovers (near-identical schemas tie within noise)


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def results():
    return [C.read(p) for p in sorted(glob.glob(str(STEP6 / 'calibration/*/*/*/RESULT.json')))]


def all_runs():
    return [C.read(p) for p in sorted(glob.glob(str(STEP6 / 'calibration/*/*/*/run_*/RUN.json')))]


def main():
    R = results(); fz = C.read(STEP6 / 'manifests/CALIBRATION_FREEZE.json')
    k = fz['config']['scale_factor_vs_S0']
    s5 = {(r['benchmark'], r['deployment']): r for r in fz['step5_predictions']['STORAGE_AGGREGATE.csv']['rows']}
    per_node, per_table, agg, peak, part, comp, ops = [], [], [], [], [], [], []
    for r in R:
        lg = r['logical']; mon = r.get('monitor', {})
        base = {'benchmark': r['benchmark'], 'scale': r['scale'], 'deployment': r['deployment'], 'kind': r['kind']}
        for m in r['measurements']:
            for n, pn in m['per_node'].items():
                ts = pn['tablestats']; st = pn['storage']
                per_node.append({**base, 'phase': m['phase'], 'node': n, 'logical_entity_count': lg['entities'], 'entity': lg['entity'],
                                 'logical_record_count': lg['records'], 'metric_cells_or_events': lg['logical_units'], 'table_count': len(ts),
                                 'live_sstable_bytes': sum(t.get('space_used_live_bytes', 0) for t in ts.values()),
                                 'total_sstable_bytes': sum(t.get('space_used_total_bytes', 0) for t in ts.values()),
                                 'allocated_physical_bytes': st['keyspace_allocated_bytes'], 'apparent_file_bytes': st['keyspace_apparent_bytes'],
                                 'snapshot_allocated_bytes': st['keyspace_snapshot_allocated_bytes'],
                                 'partition_count_estimate': sum(t.get('partitions_estimate', 0) for t in ts.values()),
                                 'max_partition_bytes': max((t.get('partition_max_bytes', 0) for t in ts.values()), default=0),
                                 'sstable_count': sum(t.get('sstable_count', 0) for t in ts.values()), 'commitlog_bytes': st['commitlog_allocated_bytes'],
                                 'pending_compactions_at_measurement': 0, 'measured_utc': pn['measured_utc'],
                                 'load_elapsed_seconds': m.get('load_elapsed_seconds'), 'observed_peak_disk_bytes': mon.get('peak_incremental_disk_bytes')})
                for t, x in ts.items():
                    h = pn['histograms'].get(t, {})
                    row = {**base, 'phase': m['phase'], 'node': n, 'table': t, **{k2: x.get(k2) for k2 in ('sstable_count', 'space_used_live_bytes', 'space_used_total_bytes',
                           'compression_ratio', 'partitions_estimate', 'partition_min_bytes', 'partition_mean_bytes', 'partition_max_bytes', 'bloom_filter_bytes')},
                           'allocated_bytes': st['tables'].get(t, {}).get('allocated_bytes'), 'apparent_bytes': st['tables'].get(t, {}).get('apparent_bytes'),
                           'sstable_data_files': st['tables'].get(t, {}).get('sstable_files'),
                           **{f'partition_p{p.rstrip("%")}_bytes': h.get(p, {}).get('partition_size_bytes') for p in ('50%', '95%', '99%')},
                           'cells_per_partition_p99': h.get('99%', {}).get('cell_count'),
                           'compression_params': json.dumps(m['compression_params'].get(t, {}), sort_keys=True)}
                    per_table.append(row)
            a = {**base, 'phase': m['phase'], 'logical_units': lg['logical_units'], 'unit': lg['unit'], 'entities': lg['entities'],
                 'aggregate_allocated_bytes': m['aggregate_allocated_bytes'], 'aggregate_apparent_bytes': m['aggregate_apparent_bytes'],
                 'aggregate_live_sstable_bytes': m['aggregate_live_sstable_bytes'], 'aggregate_total_sstable_bytes': m['aggregate_total_sstable_bytes'],
                 'per_node_allocated_min': min(pn['storage']['keyspace_allocated_bytes'] for pn in m['per_node'].values()),
                 'per_node_allocated_max': max(pn['storage']['keyspace_allocated_bytes'] for pn in m['per_node'].values()),
                 'allocated_bytes_per_logical_unit': m['aggregate_allocated_bytes'] / lg['logical_units'],
                 'snapshot_allocated_bytes': m['aggregate_snapshot_allocated_bytes']}
            agg.append(a)
        peak.append({**base, 'start_free_bytes': mon.get('start_free_bytes'), 'min_free_bytes': mon.get('min_free_bytes'),
                     'peak_incremental_disk_bytes': mon.get('peak_incremental_disk_bytes'),
                     'final_aggregate_allocated_bytes': r['measurements'][-1]['aggregate_allocated_bytes'],
                     'peak_over_final': (mon.get('peak_incremental_disk_bytes') or 0) / max(1, r['measurements'][-1]['aggregate_allocated_bytes']),
                     'projected_gate_needed_bytes': r['projection']['gate_needed_bytes'], 'note': 'peak includes commitlog growth and compaction temporaries of all nodes (shared SSD)'})
        loads = r['loads']
        ops.append({**base, 'load_seconds_total': sum(l['seconds'] for l in loads.values()),
                    'writes_total': sum(sum(l['writes_per_table'].values()) for l in loads.values()),
                    'writes_per_second': sum(sum(l['writes_per_table'].values()) for l in loads.values()) / max(1e-9, sum(l['seconds'] for l in loads.values())),
                    'retries': json.dumps({k2: sum(l['retries'].get(k2, 0) for l in loads.values()) for k2 in {k3 for l in loads.values() for k3 in l['retries']}}),
                    'flush_seconds': sum(l['stable_gate']['flush_seconds'] for l in loads.values()),
                    'compaction_wait_seconds': sum(l['stable_gate']['compaction_wait_seconds'] for l in loads.values()),
                    'client_peak_rss_bytes_max_worker': max(max(l['client_peak_rss_bytes_per_worker'] or [0]) for l in loads.values()),
                    'cassandra_peak_heap_mb_max_node': max(mon.get('heap_used_mb', {0: 0}).values()) if mon.get('heap_used_mb') else None,
                    'gc_max_pause_ms_max_node': max(mon.get('gc_max_pause_ms', {0: 0}).values()) if mon.get('gc_max_pause_ms') else None,
                    'container_peak_anon_bytes_max_node': max(mon['container_anon_bytes'].values()) if mon.get('container_anon_bytes') else None,
                    'container_peak_file_cache_bytes_max_node': max(mon['container_file_cache_bytes'].values()) if mon.get('container_file_cache_bytes') else None,
                    'container_limit_reclaim_events_max_node': max(mon['container_limit_reclaim_events'].values()) if mon.get('container_limit_reclaim_events') else None,
                    'oom_events_total': sum(mon['oom_events'].values()) if mon.get('oom_events') else None,
                    'container_peak_docker_usage_bytes_max_node (pre-amendment runs)': max(mon['container_mem_bytes'].values()) if mon.get('container_mem_bytes') else None,
                    'host_mem_available_min_bytes': mon.get('host_mem_available_min_bytes'),
                    'validation_seconds': r['validation']['final'].get('exhaustive_seconds'), 'validation_mode': r['validation']['final']['mode']})
    wcsv('STORAGE_PER_NODE_SCALES.csv', per_node); wcsv('STORAGE_PER_TABLE_SCALES.csv', per_table); wcsv('STORAGE_AGGREGATE_SCALES.csv', agg)
    wcsv('PEAK_DISK_USAGE.csv', peak); wcsv('LOAD_OPERATIONAL_METRICS.csv', ops)
    # partition growth / compression: aggregate the per-table rows over nodes (max partition bytes = max over nodes)
    pt = defaultdict(list)
    for x in per_table:
        pt[(x['benchmark'], x['deployment'], x['table'], x['phase'], x['scale'])].append(x)
    for (b, d, t, ph, s), xs in sorted(pt.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2], kv[0][3], ORDER.index(kv[0][4]))):
        part.append({'benchmark': b, 'deployment': d, 'table': t, 'phase': ph, 'scale': s,
                     'partitions_estimate_per_node_max': max(x['partitions_estimate'] or 0 for x in xs),
                     'partition_mean_bytes_max': max(x['partition_mean_bytes'] or 0 for x in xs),
                     'partition_max_bytes_max': max(x['partition_max_bytes'] or 0 for x in xs),
                     'partition_p99_bytes_max': max(x['partition_p99_bytes'] or 0 for x in xs),
                     'cells_per_partition_p99_max': max(x['cells_per_partition_p99'] or 0 for x in xs),
                     'partition_pressure': ('LARGE_PARTITION_>100MB' if max(x['partition_max_bytes'] or 0 for x in xs) > 100 * 2 ** 20 else
                                            'WARN_>10MB' if max(x['partition_max_bytes'] or 0 for x in xs) > 10 * 2 ** 20 else 'OK')})
        comp.append({'benchmark': b, 'deployment': d, 'table': t, 'phase': ph, 'scale': s,
                     'compression_ratio_mean_nodes': sum(x['compression_ratio'] or 0 for x in xs) / len(xs),
                     'compression_params': xs[0]['compression_params'],
                     'live_bytes_sum_nodes': sum(x['space_used_live_bytes'] or 0 for x in xs),
                     'allocated_bytes_sum_nodes': sum(x['allocated_bytes'] or 0 for x in xs),
                     'allocated_over_apparent': sum(x['allocated_bytes'] or 0 for x in xs) / max(1, sum(x['apparent_bytes'] or 0 for x in xs)),
                     'sstable_data_files_sum_nodes': sum(x['sstable_data_files'] or 0 for x in xs)})
    wcsv('PARTITION_GROWTH.csv', part); wcsv('COMPRESSION_DIAGNOSTICS.csv', comp)
    # prediction error (final phase; frozen Step 5 predictions; Step 5 basis = apparent bytes)
    final = {(a['benchmark'], a['deployment'], a['scale']): a for a in agg if a['phase'] in ('after_load', 'after_ingestion')}
    err = []
    for (b, d, s), a in sorted(final.items(), key=lambda kv: (kv[0][0], kv[0][1], ORDER.index(kv[0][2]))):
        p5 = s5.get((b, d))
        if not p5:
            continue
        pred = float(p5['rf3_aggregate_physical_bytes']) * k[b][s]; obs = a['aggregate_allocated_bytes']; app = a['aggregate_apparent_bytes']
        s0 = final.get((b, d, 'S0'))
        err.append({'benchmark': b, 'deployment': d, 'scale': s, 'predicted_bytes_step5': pred, 'observed_bytes_step6': obs,
                    'absolute_error_bytes': obs - pred, 'relative_error': (obs - pred) / pred,
                    'observed_apparent_bytes_step6': app, 'relative_error_apparent_basis': (app - pred) / pred,
                    'scale_ratio': k[b][s], 'observed_storage_ratio': obs / s0['aggregate_allocated_bytes'] if s0 else None,
                    'bytes_per_logical_unit': obs / a['logical_units'],
                    'prediction_basis': 'Step 5 S0 RF3 du -sb (apparent) x linear factor; frozen in manifests/CALIBRATION_FREEZE.json'})
    wcsv('STORAGE_PREDICTION_ERROR.csv', err)
    # growth classification with predeclared thresholds
    growth = []
    for (b, d) in sorted({(x[0], x[1]) for x in final}):
        sc = [s for s in ORDER if (b, d, s) in final]
        for s_prev, s in zip(sc, sc[1:]):
            a0, a1 = final[(b, d, s_prev)], final[(b, d, s)]
            rel = a1['allocated_bytes_per_logical_unit'] / a0['allocated_bytes_per_logical_unit'] - 1
            small = a0['per_node_allocated_max'] < 2 ** 20
            cls = ('INSUFFICIENT_EVIDENCE' if small else 'APPROXIMATELY_LINEAR' if abs(rel) <= G['approximately_linear_abs']
                   else 'SUBLINEAR_GROWTH' if rel < G['sublinear_below'] else 'SUPERLINEAR_GROWTH')
            growth.append({'benchmark': b, 'deployment': d, 'from': s_prev, 'to': s, 'storage_ratio': a1['aggregate_allocated_bytes'] / a0['aggregate_allocated_bytes'],
                           'logical_ratio': a1['logical_units'] / a0['logical_units'], 'bytes_per_unit_change': rel, 'classification': cls,
                           'note': 'S0 dominated by fixed per-SSTable overhead (< 1 MiB per node)' if small else ''})
    wcsv('STORAGE_GROWTH.csv', growth)
    # storage-only rank changes (never a performance ranking)
    rk = []
    for b in sorted({x[0] for x in final}):
        deps = sorted({d for (bb, d, _) in final if bb == b})
        scales = [s for s in ORDER if all((b, d, s) in final for d in deps)]
        ranks = {s: {d: i + 1 for i, d in enumerate(sorted(deps, key=lambda d: final[(b, d, s)]['aggregate_allocated_bytes']))} for s in scales}
        for d in deps:
            rs = [ranks[s][d] for s in scales]
            def gap(x, y, s):                                       # relative size difference of two deployments at scale s
                a, c = final[(b, x, s)]['aggregate_allocated_bytes'], final[(b, y, s)]['aggregate_allocated_bytes']
                return (a - c) / min(a, c)
            flips = [(e, s1, s2) for e in deps if e != d for s1 in scales for s2 in scales
                     if ORDER.index(s2) > ORDER.index(s1) and s1 != 'S0' and gap(d, e, s1) * gap(d, e, s2) < 0]
            material = [f for f in flips if abs(gap(d, f[0], f[1])) > MATERIAL and abs(gap(d, f[0], f[2])) > MATERIAL]
            cross = bool(material)
            bpu = [final[(b, d, s)]['allocated_bytes_per_logical_unit'] for s in scales if s != 'S0']
            sens = len(bpu) >= 2 and abs(bpu[-1] / bpu[0] - 1) > G['approximately_linear_abs']
            cls = 'STORAGE_CROSSOVER' if cross else ('SCALE_SENSITIVE_STORAGE' if sens else
                                                     'STABLE_STORAGE_RANK' if not flips else 'STABLE_STORAGE_RANK (immaterial near-tie flips < 2%)')
            rk.append({'benchmark': b, 'deployment': d, **{f'rank_{s}': ranks[s][d] for s in scales}, 'max_rank_change_excl_S0': max(rs[1:]) - min(rs[1:]) if len(rs) > 2 else 0,
                       'classification': cls, 'scales_compared': ','.join(scales), 'order_flips_any_size': len(flips), 'material_flips_gt_2pct': len(material),
                       'material_flip_partners': ';'.join(sorted({f[0] for f in material})),
                       'rule': 'CROSSOVER = order with another deployment flips between two scales >= S1 with a size gap > 2% at both scales; SCALE_SENSITIVE = bytes/unit changes > 10% from first to last scale >= S1; '
                               'S0 excluded from crossover because of fixed per-SSTable overhead',
                       'interpretation_limit': 'storage-only ranking; not a performance ranking; never used to modify HBench'})
    wcsv('STORAGE_RANK_CHANGES.csv', rk)
    C.dump(HERE / 'ANALYSIS6.json', {'created_utc': C.now(), 'results': len(R), 'attempts_total': len(all_runs()),
                                     'non_pass_attempts': [{k2: x.get(k2) for k2 in ('benchmark', 'scale', 'deployment', 'status', 'error')} for x in all_runs() if x['status'] != 'PASS'],
                                     'firewall': 'storage only; no latency, regret or performance Pareto; HBench unchanged'})
    print('ANALYSIS6', len(R), 'results;', len(err), 'prediction rows')


if __name__ == '__main__':
    main()
